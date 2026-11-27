import {
  ArrowLeftOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  ExportOutlined,
  FileTextOutlined,
  MinusOutlined,
  PlusOutlined,
  ReloadOutlined,
  ScanOutlined,
  ZoomInOutlined,
} from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Alert,
  App,
  Button,
  Descriptions,
  Dropdown,
  Input,
  Modal,
  Progress,
  Result,
  Select,
  Space,
  Table,
  Tabs,
  Tag,
  Tooltip,
} from "antd";
import type { ColumnsType } from "antd/es/table";
import dayjs from "dayjs";
import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

import { downloadDocument, getErrorMessage } from "@/api/client";
import { documentApi, reviewApi, taskApi } from "@/api/endpoints";
import { DocumentViewer } from "@/components/DocumentViewer";
import { EmptyState } from "@/components/PageHeader";
import { ErrorBlock, LoadingBlock } from "@/components/Feedback";
import { StatusTag } from "@/components/StatusTag";
import { useBlobUrl } from "@/hooks/useBlobUrl";
import { useAuthStore } from "@/stores/auth";
import type {
  CandidateField,
  DocumentDetail,
  ExtractedTable,
  OCRBlock,
  Revision,
  TaskDetail,
} from "@/types";

const FIELD_LABELS: Record<string, string> = {
  patient_name: "患者姓名",
  gender: "性别",
  age: "年龄",
  exam_date: "检查日期",
  diagnosis_text: "诊断文本",
  lab_result: "检验结果候选",
};

function confidencePercent(value: number | null): string {
  return value === null ? "—" : `${(value * 100).toFixed(1)}%`;
}

export function DocumentWorkspacePage() {
  const { documentId } = useParams<{ documentId: string }>();
  const navigate = useNavigate();
  const { message } = App.useApp();
  const queryClient = useQueryClient();
  const user = useAuthStore((state) => state.user);
  const canWrite = user?.role === "admin" || user?.role === "researcher";
  const canReview = user?.role === "admin" || user?.role === "reviewer";

  const [pageNumber, setPageNumber] = useState(1);
  const [zoom, setZoom] = useState(1);
  const [selectedBlockId, setSelectedBlockId] = useState<string | null>(null);
  const [revisionText, setRevisionText] = useState("");
  const [revisionReason, setRevisionReason] = useState("");
  const [decision, setDecision] = useState<"approve" | "reject" | null>(null);
  const [decisionNote, setDecisionNote] = useState("");

  const documentQuery = useQuery({
    queryKey: ["document", documentId],
    queryFn: () => documentApi.get(documentId!),
    enabled: !!documentId,
    refetchInterval: (query) => {
      const document = query.state.data as DocumentDetail | undefined;
      return document?.status === "processing" ? 2500 : false;
    },
  });

  const taskId = documentQuery.data?.latest_task?.id;
  const taskQuery = useQuery({
    queryKey: ["task", taskId],
    queryFn: () => taskApi.get(taskId!),
    enabled: !!taskId,
    refetchInterval: (query) => {
      const task = query.state.data as TaskDetail | undefined;
      return task && (task.status === "queued" || task.status === "running") ? 1500 : false;
    },
  });

  const reviewsQuery = useQuery({
    queryKey: ["reviews", "document", documentId],
    queryFn: async () => {
      const reviews = await reviewApi.list();
      return reviews.filter((review) => review.document_id === documentId);
    },
    enabled: !!documentId,
  });
  const review = reviewsQuery.data?.[0];

  const document = documentQuery.data;
  const task = taskQuery.data;
  const pages = document?.pages ?? [];
  const page = pages.find((item) => item.page_number === pageNumber) ?? pages[0];
  const currentResult = task?.results.find((item) => item.page_number === pageNumber);
  const blocks = currentResult?.blocks ?? [];
  const selectedBlock = blocks.find((block) => block.block_id === selectedBlockId) ?? null;
  const { url: imageUrl, error: imageError } = useBlobUrl(
    document ? documentApi.pageImageUrl(document.id, page?.page_number ?? 1) : null,
  );
  const allRevisions = useMemo(() => review?.revisions ?? [], [review]);

  const selectBlock = (block: OCRBlock | null) => {
    setSelectedBlockId(block?.block_id ?? null);
    const existing = block
      ? allRevisions.find((revision) => revision.block_id === block.block_id)
      : undefined;
    setRevisionText(existing?.revised_value ?? block?.text ?? "");
    setRevisionReason("");
  };

  const goToPage = (nextPage: number) => {
    setPageNumber(nextPage);
    selectBlock(null);
  };

  useEffect(() => {
    if (task?.status === "succeeded" || task?.status === "failed") {
      void documentQuery.refetch();
      void reviewsQuery.refetch();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [task?.status]);

  const ocrMutation = useMutation({
    mutationFn: () => documentApi.startOcr(documentId!),
    onSuccess: () => {
      message.success("OCR 任务已提交");
      goToPage(1);
      void queryClient.invalidateQueries({ queryKey: ["document", documentId] });
      void queryClient.invalidateQueries({ queryKey: ["reviews"] });
    },
    onError: (error) => message.error(getErrorMessage(error)),
  });

  const revisionMutation = useMutation({
    mutationFn: (payload: {
      resultId: string;
      block: OCRBlock;
      value: string;
      reason: string;
    }) =>
      reviewApi.addRevision(review!.id, {
        result_id: payload.resultId,
        page_number: pageNumber,
        block_id: payload.block.block_id,
        field_path: "text",
        original_value: payload.block.text,
        revised_value: payload.value,
        reason: payload.reason || null,
      }),
    onSuccess: () => {
      message.success("修订已保存，原始 OCR 结果未被覆盖");
      setRevisionReason("");
      void reviewsQuery.refetch();
    },
    onError: (error) => message.error(getErrorMessage(error)),
  });

  const decisionMutation = useMutation({
    mutationFn: (kind: "approve" | "reject") =>
      reviewApi.decide(review!.id, kind, decisionNote || undefined),
    onSuccess: (updated) => {
      message.success(updated.status === "approved" ? "复核已通过" : "复核已驳回");
      setDecision(null);
      setDecisionNote("");
      void reviewsQuery.refetch();
    },
    onError: (error) => message.error(getErrorMessage(error)),
  });

  const candidateFields: CandidateField[] = useMemo(
    () =>
      (task?.results ?? []).flatMap((result) =>
        (result.result_metadata.candidate_fields ?? []).map((field) => ({
          ...field,
          source: { ...field.source, page_number: result.page_number },
        })),
      ),
    [task?.results],
  );

  const allTables = useMemo(
    () =>
      (task?.results ?? []).flatMap((result) =>
        (result.result_metadata.tables ?? []).map((table) => ({
          page: result.page_number,
          table,
        })),
      ),
    [task?.results],
  );

  const allRevisionsForBlocks = allRevisions;
  const revisionByBlock = useMemo(() => {
    const map = new Map<string, Revision>();
    for (const revision of allRevisionsForBlocks) {
      map.set(revision.block_id, revision);
    }
    return map;
  }, [allRevisionsForBlocks]);

  if (!documentId) return <Result status="404" title="缺少文档编号" />;
  if (documentQuery.isLoading) return <LoadingBlock tip="加载文档…" />;
  if (documentQuery.isError) return <ErrorBlock message={getErrorMessage(documentQuery.error)} />;
  if (!document) return <EmptyState description="文档不存在或已被删除" />;

  const filenameStem = document.original_filename.replace(/\.[^.]+$/, "");
  const warnings = (task?.results ?? []).flatMap((result) =>
    result.warnings.map((warning) => `第 ${result.page_number} 页：${warning}`),
  );

  const jumpToBlock = (targetPage: number, blockId: string) => {
    const targetResult = task?.results.find((result) => result.page_number === targetPage);
    const targetBlock = targetResult?.blocks.find((block) => block.block_id === blockId) ?? null;
    setPageNumber(targetPage);
    if (targetBlock) {
      selectBlock(targetBlock);
    } else {
      selectBlock(null);
    }
  };

  const renderBlockPanel = () => {
    if (!task) {
      return (
        <EmptyState description="尚未执行 OCR。点击页面上的「开始识别」。" />
      );
    }
    if (task.status === "queued" || task.status === "running") {
      return (
        <div style={{ padding: 16 }}>
          <Progress percent={task.progress} status="active" />
          <p className="muted" style={{ fontSize: 12 }}>
            后台识别中。页面会在任务完成后自动刷新。
          </p>
        </div>
      );
    }
    if (!currentResult) {
      return <EmptyState description="该页尚无识别结果" />;
    }
    if (blocks.length === 0) {
      return <EmptyState description="本页未检测到文字。请检查图像质量或重试。" />;
    }
    return (
      <>
        <div className="panel-title" style={{ marginBottom: 8 }}>
          <h3>
            识别块 <span className="muted">({blocks.length})</span>
          </h3>
          <span className="muted mono">{currentResult.text_source}</span>
        </div>
        <div className="block-list">
          {blocks.map((block) => {
            const revision = revisionByBlock.get(block.block_id);
            return (
              <div
                key={block.block_id}
                className={`block-row ${selectedBlockId === block.block_id ? "selected" : ""}`}
                onClick={() => selectBlock(block)}
              >
                <div className="block-text">
                  {block.text}
                  {revision ? (
                    <div style={{ color: "#0f766e", marginTop: 4 }}>
                      → {revision.revised_value}
                    </div>
                  ) : null}
                </div>
                <div className="block-meta">
                  <Tag color={block.type === "table" ? "purple" : "default"}>{block.type}</Tag>
                  <span>置信度 {confidencePercent(block.confidence)}</span>
                  <span className="mono">{block.source.region_id}</span>
                  {revision ? <Tag color="green">已修订</Tag> : null}
                </div>
              </div>
            );
          })}
        </div>

        {selectedBlock ? (
          <div style={{ borderTop: "1px solid var(--line)", paddingTop: 12, marginTop: 8 }}>
            <div className="panel-title" style={{ marginBottom: 8 }}>
              <h3>字段修订</h3>
              <span className="muted mono">{selectedBlock.source.region_id}</span>
            </div>
            {selectedBlock.type === "table" ? (
              <Alert
                type="info"
                showIcon
                message="表格区域"
                description="这是一个由版面聚类得到的表格区域。请在「表格」标签查看单元格；单元格修订将在后续版本支持。"
              />
            ) : (
              <>
                <div className="muted" style={{ fontSize: 11, marginBottom: 4 }}>
                  原始 OCR 文本（只读，不会被覆盖）
                </div>
                <Input.TextArea value={selectedBlock.text} readOnly autoSize={{ minRows: 2 }} />
                <div className="muted" style={{ fontSize: 11, margin: "10px 0 4px" }}>
                  修订值
                </div>
                <Input.TextArea
                  value={revisionText}
                  onChange={(event) => setRevisionText(event.target.value)}
                  autoSize={{ minRows: 2 }}
                  placeholder="输入复核后的文本"
                  disabled={!canReview || review?.status === "approved" || review?.status === "rejected"}
                />
                <Input
                  value={revisionReason}
                  onChange={(event) => setRevisionReason(event.target.value)}
                  placeholder="修订原因（可选，建议填写）"
                  style={{ marginTop: 8 }}
                  disabled={!canReview}
                />
                <Button
                  type="primary"
                  size="small"
                  style={{ marginTop: 8 }}
                  loading={revisionMutation.isPending}
                  disabled={
                    !canReview ||
                    !review ||
                    !revisionText.trim() ||
                    revisionText === selectedBlock.text ||
                    review.status === "approved" ||
                    review.status === "rejected"
                  }
                  onClick={() =>
                    revisionMutation.mutate({
                      resultId: currentResult.id,
                      block: selectedBlock,
                      value: revisionText.trim(),
                      reason: revisionReason.trim(),
                    })
                  }
                >
                  保存修订
                </Button>
                {!canReview ? (
                  <span className="muted" style={{ fontSize: 11, marginLeft: 8 }}>
                    仅复核员/管理员可修订
                  </span>
                ) : null}
                {!review ? (
                  <span className="muted" style={{ fontSize: 11, marginLeft: 8 }}>
                    复核任务尚未创建
                  </span>
                ) : null}
              </>
            )}
            <div style={{ marginTop: 12 }}>
              <div className="muted" style={{ fontSize: 11, marginBottom: 4 }}>
                该块修订记录
              </div>
              {allRevisions.filter((item) => item.block_id === selectedBlock.block_id).length ? (
                allRevisions
                  .filter((item) => item.block_id === selectedBlock.block_id)
                  .map((item) => (
                    <div key={item.id} className="review-note" style={{ marginBottom: 6 }}>
                      <div>{item.revised_value}</div>
                      <div className="mono" style={{ marginTop: 4 }}>
                        {dayjs(item.created_at).format("YYYY-MM-DD HH:mm")} · {item.reason || "未填原因"}
                      </div>
                    </div>
                  ))
              ) : (
                <span className="muted" style={{ fontSize: 12 }}>
                  暂无人工修订
                </span>
              )}
            </div>
          </div>
        ) : (
          <p className="muted" style={{ fontSize: 12, marginTop: 10 }}>
            点击图像上的识别框或列表项进行查看与修订。
          </p>
        )}
      </>
    );
  };

  const candidateColumns: ColumnsType<CandidateField> = [
    { title: "页", dataIndex: "source", width: 55, render: (source: CandidateField["source"]) => source.page_number },
    {
      title: "字段",
      dataIndex: "field",
      width: 130,
      render: (value: string) => FIELD_LABELS[value] ?? value,
    },
    { title: "候选值", dataIndex: "value", render: (value: string) => <strong>{value}</strong> },
    {
      title: "置信度",
      dataIndex: "confidence",
      width: 90,
      render: (value: number) => `${(value * 100).toFixed(0)}%`,
    },
    { title: "方法", dataIndex: "method", width: 90 },
    {
      title: "来源块",
      width: 150,
      render: (_, record) => (
        <Button
          size="small"
          type="link"
          onClick={() => jumpToBlock(record.source.page_number, record.source.block_id)}
        >
          {record.source.region_id}
        </Button>
      ),
    },
    {
      title: "状态",
      width: 90,
      render: () => <Tag color="gold">需复核</Tag>,
    },
  ];

  const revisionColumns: ColumnsType<Revision> = [
    { title: "页", dataIndex: "page_number", width: 55 },
    { title: "原文", dataIndex: "original_value", ellipsis: true },
    { title: "修订值", dataIndex: "revised_value", ellipsis: true },
    { title: "原因", dataIndex: "reason", width: 180, ellipsis: true },
    {
      title: "时间",
      dataIndex: "created_at",
      width: 150,
      render: (value: string) => <span className="mono">{dayjs(value).format("MM-DD HH:mm")}</span>,
    },
  ];

  const renderTable = ({ table, page }: { table: ExtractedTable; page: number }) => {
    const rows = Array.from({ length: table.rows }, (_, rowIndex) =>
      Array.from({ length: table.cols }, (_, colIndex) => {
        return table.cells.find((cell) => cell.row === rowIndex && cell.col === colIndex);
      }),
    );
    return (
      <div key={`${page}-${table.table_id}`} className="panel" style={{ marginBottom: 12 }}>
        <div className="panel-title">
          <h3>
            第 {page} 页 · {table.rows} 行 × {table.cols} 列
          </h3>
          <Space>
            <Tag color="purple">排版启发式</Tag>
            <span className="muted mono">置信度 {(table.confidence * 100).toFixed(0)}%</span>
          </Space>
        </div>
        <div className="table-wrap">
          <table style={{ borderCollapse: "collapse", width: "100%", fontSize: 12 }}>
            <tbody>
              {rows.map((row, rowIndex) => (
                <tr key={rowIndex}>
                  {row.map((cell, colIndex) => (
                    <td
                      key={colIndex}
                      style={{
                        border: "1px solid var(--line)",
                        padding: "6px 9px",
                        minWidth: 90,
                        background: rowIndex === 0 ? "#f8fafc" : undefined,
                      }}
                    >
                      {cell?.text ?? ""}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="muted" style={{ fontSize: 11, marginBottom: 0, marginTop: 8 }}>
          合并单元格、无边框表格与跨页表格尚未覆盖，请结合原图人工复核。
        </p>
      </div>
    );
  };

  const tabItems = [
    {
      key: "result",
      label: "识别结果",
      children: (
        <div className="workstation">
          <div className="viewer-panel">
            <div className="viewer-toolbar">
              <Space size={6}>
                <Select
                  size="small"
                  value={page?.page_number ?? 1}
                  onChange={(value) => goToPage(value)}
                  style={{ width: 108 }}
                  options={pages.map((item) => ({
                    value: item.page_number,
                    label: `第 ${item.page_number} / ${pages.length} 页`,
                  }))}
                />
                <Button
                  size="small"
                  icon={<ArrowLeftOutlined />}
                  disabled={(page?.page_number ?? 1) <= 1}
                  onClick={() => goToPage(Math.max(1, (page?.page_number ?? 1) - 1))}
                />
                <Button
                  size="small"
                  disabled={(page?.page_number ?? 1) >= pages.length}
                  onClick={() => goToPage(Math.min(pages.length, (page?.page_number ?? 1) + 1))}
                >
                  下一页
                </Button>
              </Space>
              <Space size={4}>
                <Tooltip title="缩小">
                  <Button
                    size="small"
                    icon={<MinusOutlined />}
                    onClick={() => setZoom((value) => Math.max(0.5, value - 0.15))}
                  />
                </Tooltip>
                <span className="mono">{Math.round(zoom * 100)}%</span>
                <Tooltip title="放大">
                  <Button
                    size="small"
                    icon={<PlusOutlined />}
                    onClick={() => setZoom((value) => Math.min(3, value + 0.15))}
                  />
                </Tooltip>
                <Tooltip title="适应宽度">
                  <Button size="small" icon={<ZoomInOutlined />} onClick={() => setZoom(1)} />
                </Tooltip>
              </Space>
            </div>
            {imageError ? (
              <div className="viewer-empty">{imageError}</div>
            ) : (
              <DocumentViewer
                imageUrl={imageUrl}
                naturalWidth={page?.width ?? 0}
                naturalHeight={page?.height ?? 0}
                blocks={blocks}
                selectedBlockId={selectedBlockId}
                onSelectBlock={(block) => selectBlock(block)}
                zoom={zoom}
              />
            )}
            <div className="viewer-toolbar" style={{ borderTop: "1px solid #1e293b" }}>
              <Space size={12}>
                <span>
                  <span className="status-dot" style={{ background: "#2dd4bf" }} /> 文本
                </span>
                <span>
                  <span className="status-dot" style={{ background: "#a78bfa" }} /> 表格
                </span>
                <span>
                  <span className="status-dot" style={{ background: "#fb923c" }} /> 选中
                </span>
              </Space>
              <span className="mono">
                {page ? `${page.width}×${page.height} px` : ""}
              </span>
            </div>
          </div>
          <div className="panel" style={{ padding: 14 }}>
            {renderBlockPanel()}
          </div>
        </div>
      ),
    },
    {
      key: "fields",
      label: `候选字段 (${candidateFields.length})`,
      children: candidateFields.length ? (
        <>
          <Alert
            type="warning"
            showIcon
            style={{ marginBottom: 12 }}
            message="候选字段由正则规则提取，不代表临床确认。"
            description="所有字段均需人工复核；诊断文本候选不是诊断结论。"
          />
          <Table<CandidateField>
            rowKey={(record) => `${record.field}-${record.source.block_id}-${record.value}`}
            size="small"
            columns={candidateColumns}
            dataSource={candidateFields}
            pagination={{ pageSize: 20 }}
            scroll={{ x: 800 }}
          />
        </>
      ) : (
        <EmptyState description="未提取到候选字段" />
      ),
    },
    {
      key: "tables",
      label: `表格 (${allTables.length})`,
      children: allTables.length ? (
        allTables.map(renderTable)
      ) : (
        <EmptyState description="未检测到规整的行列表格" />
      ),
    },
    {
      key: "review",
      label: "复核记录",
      children: (
        <div className="grid-2">
          <div>
            <div className="panel" style={{ marginBottom: 12 }}>
              <div className="panel-title">
                <h3>复核状态</h3>
                {review ? <StatusTag status={review.status} /> : <Tag>未创建</Tag>}
              </div>
              {review ? (
                <>
                  <Descriptions size="small" column={1}>
                    <Descriptions.Item label="复核任务">
                      <span className="mono">{review.id}</span>
                    </Descriptions.Item>
                    <Descriptions.Item label="创建时间">
                      {dayjs(review.created_at).format("YYYY-MM-DD HH:mm")}
                    </Descriptions.Item>
                    <Descriptions.Item label="决定时间">
                      {review.decided_at
                        ? dayjs(review.decided_at).format("YYYY-MM-DD HH:mm")
                        : "—"}
                    </Descriptions.Item>
                    <Descriptions.Item label="备注">{review.note ?? "—"}</Descriptions.Item>
                  </Descriptions>
                  {canReview ? (
                    <Space style={{ marginTop: 12 }}>
                      <Button
                        type="primary"
                        icon={<CheckCircleOutlined />}
                        disabled={review.status === "approved" || review.status === "rejected"}
                        onClick={() => setDecision("approve")}
                      >
                        审核通过
                      </Button>
                      <Button
                        danger
                        icon={<CloseCircleOutlined />}
                        disabled={review.status === "approved" || review.status === "rejected"}
                        onClick={() => setDecision("reject")}
                      >
                        驳回
                      </Button>
                    </Space>
                  ) : (
                    <p className="muted" style={{ fontSize: 12 }}>
                      仅复核员/管理员可执行审核决定。
                    </p>
                  )}
                </>
              ) : (
                <p className="muted" style={{ fontSize: 12 }}>
                  OCR 成功后自动创建复核任务。当前文档尚无复核任务。
                </p>
              )}
            </div>
            <Alert
              type="info"
              showIcon
              message="原始识别结果永不覆盖"
              description="修订以追加记录的方式保存，包含原文、修订值、修订人、原因和时间；导出时同时包含 text 与 reviewed_text。"
            />
          </div>
          <div className="panel">
            <div className="panel-title">
              <h3>修订历史 ({allRevisions.length})</h3>
            </div>
            <Table<Revision>
              rowKey="id"
              size="small"
              columns={revisionColumns}
              dataSource={allRevisions}
              pagination={false}
              locale={{ emptyText: "暂无修订" }}
            />
          </div>
        </div>
      ),
    },
    {
      key: "raw",
      label: "原始文本",
      children: currentResult ? (
        <pre
          style={{
            background: "#0f172a",
            color: "#e2e8f0",
            padding: 16,
            borderRadius: 8,
            fontSize: 12,
            lineHeight: 1.7,
            maxHeight: "60vh",
            overflow: "auto",
            whiteSpace: "pre-wrap",
          }}
        >
          {currentResult.raw_text || "（本页无文本）"}
        </pre>
      ) : (
        <EmptyState description="该页尚无识别文本" />
      ),
    },
  ];

  return (
    <>
      <div style={{ marginBottom: 12 }}>
        <Button
          type="text"
          size="small"
          icon={<ArrowLeftOutlined />}
          onClick={() => navigate("/documents")}
        >
          返回文档列表
        </Button>
      </div>
      <header className="page-header">
        <div>
          <h1 style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
            <FileTextOutlined style={{ color: "var(--brand)" }} />
            {document.original_filename}
            <StatusTag status={document.status} />
            {review ? <StatusTag status={review.status} /> : null}
          </h1>
          <p>
            {document.page_count} 页 · {document.document_type} · SHA-256{" "}
            <span className="mono">{document.sha256.slice(0, 16)}…</span>
            {task ? (
              <>
                {" "}
                · 引擎 {task.engine} · 状态 {task.status}
              </>
            ) : null}
          </p>
        </div>
        <div className="page-actions">
          {canWrite ? (
            <Button
              type="primary"
              icon={<ScanOutlined />}
              loading={ocrMutation.isPending}
              disabled={document.status === "processing"}
              onClick={() => ocrMutation.mutate()}
            >
              {task ? "重新识别" : "开始识别"}
            </Button>
          ) : null}
          <Button
            icon={<ReloadOutlined />}
            onClick={() => {
              void documentQuery.refetch();
              void taskQuery.refetch();
              void reviewsQuery.refetch();
            }}
          >
            刷新
          </Button>
          <Dropdown
            menu={{
              items: [
                {
                  key: "json",
                  label: "导出 JSON",
                  icon: <ExportOutlined />,
                  disabled: task?.status !== "succeeded",
                  onClick: () => {
                    void downloadDocument(document.id, "json", filenameStem).then(() =>
                      message.success("已导出 JSON"),
                    );
                  },
                },
                {
                  key: "csv",
                  label: "导出 CSV",
                  disabled: task?.status !== "succeeded",
                  onClick: () => {
                    void downloadDocument(document.id, "csv", filenameStem).then(() =>
                      message.success("已导出 CSV"),
                    );
                  },
                },
              ],
            }}
          >
            <Button icon={<ExportOutlined />}>导出</Button>
          </Dropdown>
        </div>
      </header>

      {task?.status === "failed" ? (
        <Alert
          type="error"
          showIcon
          style={{ marginBottom: 12 }}
          message="OCR 任务失败"
          description={task.error_message ?? "未知错误"}
        />
      ) : null}
      {document.error_message && document.status === "failed" ? (
        <Alert
          type="error"
          showIcon
          style={{ marginBottom: 12 }}
          message="文档处理失败"
          description={document.error_message}
        />
      ) : null}
      {task?.status === "succeeded" ? (
        <Alert
          type="success"
          showIcon
          style={{ marginBottom: 12 }}
          message={`识别完成：${task.results.length} 页，引擎 ${task.engine}`}
          description={warnings.length ? warnings.join("；") : "所有页面均返回识别结果。"}
        />
      ) : null}
      {task?.status === "queued" || task?.status === "running" ? (
        <div className="panel" style={{ marginBottom: 12 }}>
          <Progress percent={task.progress} status="active" />
          <span className="muted" style={{ fontSize: 12 }}>
            任务 {task.status}，引擎 {task.engine}。请保持页面打开，进度会自动更新。
          </span>
        </div>
      ) : null}

      {task?.status === "succeeded" ? (
        <div className="panel">
          <Tabs items={tabItems} />
        </div>
      ) : (
        <div className="workstation">
          <div className="viewer-panel">
            <div className="viewer-toolbar">
              <Select
                size="small"
                value={page?.page_number ?? 1}
                onChange={(value) => goToPage(value)}
                style={{ width: 108 }}
                options={pages.map((item) => ({
                  value: item.page_number,
                  label: `第 ${item.page_number} / ${pages.length} 页`,
                }))}
              />
              <span className="mono">{page ? `${page.width}×${page.height} px` : ""}</span>
            </div>
            <DocumentViewer
              imageUrl={imageUrl}
              naturalWidth={page?.width ?? 0}
              naturalHeight={page?.height ?? 0}
              blocks={[]}
            />
          </div>
          <div className="panel">
            <div className="panel-title">
              <h3>识别状态</h3>
            </div>
            {task ? (
              <>
                <Descriptions size="small" column={1}>
                  <Descriptions.Item label="任务">{task.id}</Descriptions.Item>
                  <Descriptions.Item label="状态">
                    <StatusTag status={task.status} />
                  </Descriptions.Item>
                  <Descriptions.Item label="引擎">{task.engine}</Descriptions.Item>
                  <Descriptions.Item label="进度">{task.progress}%</Descriptions.Item>
                </Descriptions>
                <Progress percent={task.progress} status="active" />
              </>
            ) : (
              <>
                <p className="muted" style={{ fontSize: 13 }}>
                  尚未执行 OCR。系统会根据 PDF 是否含文本层，选择数字文本提取或图像 OCR。
                </p>
                {canWrite ? (
                  <Button
                    type="primary"
                    icon={<ScanOutlined />}
                    loading={ocrMutation.isPending}
                    onClick={() => ocrMutation.mutate()}
                  >
                    开始识别
                  </Button>
                ) : (
                  <Alert type="info" message="当前角色无提交识别任务权限" />
                )}
              </>
            )}
          </div>
        </div>
      )}

      <div style={{ marginTop: 14, color: "var(--muted)", fontSize: 11, lineHeight: 1.7 }}>
        本页面展示的 AI 识别结果与测量值均为辅助研究输出，必须人工复核；不得作为临床诊断依据。
        上传时间：{dayjs(document.created_at).format("YYYY-MM-DD HH:mm")}。
      </div>

      <Modal
        open={decision !== null}
        title={decision === "approve" ? "审核通过复核任务" : "驳回复核任务"}
        okText={decision === "approve" ? "确认通过" : "确认驳回"}
        okButtonProps={{ danger: decision === "reject" }}
        cancelText="取消"
        confirmLoading={decisionMutation.isPending}
        onCancel={() => setDecision(null)}
        onOk={() => decision && decisionMutation.mutate(decision)}
      >
        <p className="muted" style={{ fontSize: 12 }}>
          复核决定会写入审计日志，并与当前 OCR 任务绑定。
        </p>
        <Input.TextArea
          value={decisionNote}
          onChange={(event) => setDecisionNote(event.target.value)}
          placeholder="复核备注（可选）"
          autoSize={{ minRows: 3 }}
        />
      </Modal>
    </>
  );
}
