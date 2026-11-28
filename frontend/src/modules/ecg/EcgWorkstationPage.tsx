import {
  CloudUploadOutlined,
  DownloadOutlined,
  HeartOutlined,
  PlayCircleOutlined,
  ReloadOutlined,
} from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Alert,
  App,
  Button,
  Checkbox,
  Descriptions,
  Empty,
  InputNumber,
  Progress,
  Select,
  Space,
  Table,
  Tag,
  Upload,
} from "antd";
import type { ColumnsType } from "antd/es/table";
import ReactECharts from "echarts-for-react";
import dayjs from "dayjs";
import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";

import { getErrorMessage } from "@/api/client";
import { documentApi, ecgApi } from "@/api/endpoints";
import { ErrorBlock, LoadingBlock } from "@/components/Feedback";
import { PageHeader } from "@/components/PageHeader";
import { StatusTag } from "@/components/StatusTag";
import { useBlobUrl } from "@/hooks/useBlobUrl";
import { useAuthStore } from "@/stores/auth";
import type { DocumentRecord, ECGLead, ECGRecordDetail, ECGRecordSummary } from "@/types";

const ACCEPT = ".png,.jpg,.jpeg,.tif,.tiff,.bmp,.pdf";

function formatNumber(value: number | null | undefined, digits = 1): string {
  return value === null || value === undefined || Number.isNaN(value)
    ? "—"
    : value.toFixed(digits);
}

export function EcgWorkstationPage() {
  const { message } = App.useApp();
  const queryClient = useQueryClient();
  const user = useAuthStore((state) => state.user);
  const canWrite = user?.role === "admin" || user?.role === "researcher";

  const [searchParams, setSearchParams] = useSearchParams();
  const [documentId, setDocumentId] = useState<string | null>(() => searchParams.get("document"));
  const [pageNumber, setPageNumber] = useState(1);
  const [paperSpeed, setPaperSpeed] = useState<number | null>(25);
  const [gain, setGain] = useState<number | null>(10);
  const [smallGrid, setSmallGrid] = useState<number | null>(null);
  const [recordId, setRecordId] = useState<string | null>(() => searchParams.get("record"));
  const [selectedLeadName, setSelectedLeadName] = useState("II");
  const [showRaw, setShowRaw] = useState(false);
  const [uploading, setUploading] = useState(false);

  const openRecord = (id: string | null) => {
    setRecordId(id);
    const next = new URLSearchParams(searchParams);
    if (id) next.set("record", id);
    else next.delete("record");
    setSearchParams(next, { replace: true });
  };

  const chooseDocument = (id: string | null) => {
    setDocumentId(id);
    setPageNumber(1);
    openRecord(null);
    const next = new URLSearchParams(searchParams);
    if (id) next.set("document", id);
    else next.delete("document");
    next.delete("record");
    setSearchParams(next, { replace: true });
  };

  const documentsQuery = useQuery({
    queryKey: ["documents", "ecg"],
    queryFn: () => documentApi.list({ limit: 200 }),
  });
  const selectedDocument = (documentsQuery.data ?? []).find(
    (document) => document.id === documentId,
  );

  const recordsQuery = useQuery({
    queryKey: ["ecg-records", documentId],
    queryFn: () => ecgApi.listForDocument(documentId!),
    enabled: !!documentId,
    refetchInterval: (query) => {
      const records = query.state.data as ECGRecordSummary[] | undefined;
      return records?.some((record) => ["queued", "running"].includes(record.status))
        ? 3000
        : false;
    },
  });

  const recordQuery = useQuery({
    queryKey: ["ecg-record", recordId],
    queryFn: () => ecgApi.get(recordId!),
    enabled: !!recordId,
    refetchInterval: (query) => {
      const record = query.state.data as ECGRecordDetail | undefined;
      return record && ["queued", "running"].includes(record.status) ? 1500 : false;
    },
  });
  const record = recordQuery.data;
  const report = record?.report ?? null;

  const { url: imageUrl, error: imageError } = useBlobUrl(
    selectedDocument ? documentApi.pageImageUrl(selectedDocument.id, pageNumber) : null,
  );

  const startMutation = useMutation({
    mutationFn: () =>
      ecgApi.start(documentId!, {
        page_number: pageNumber,
        paper_speed_mm_s: paperSpeed ?? undefined,
        gain_mm_mv: gain ?? undefined,
        small_grid_px: smallGrid ?? undefined,
      }),
    onSuccess: (created) => {
      message.success("ECG 数字化任务已提交");
      openRecord(created.id);
      void queryClient.invalidateQueries({ queryKey: ["ecg-records", documentId] });
    },
    onError: (error) => message.error(getErrorMessage(error)),
  });

  const upload = async (file: File) => {
    if (file.size > 50 * 1024 * 1024) {
      message.error("文件超过 50 MB 上传限制");
      return;
    }
    setUploading(true);
    try {
      const document = await documentApi.upload(file);
      message.success(`已上传「${document.original_filename}」`);
      chooseDocument(document.id);
      setPageNumber(1);
      openRecord(null);
      void queryClient.invalidateQueries({ queryKey: ["documents"] });
    } catch (error) {
      message.error(getErrorMessage(error));
    } finally {
      setUploading(false);
    }
  };

  const selectedLead: ECGLead | null = report
    ? report.leads.find((lead) => lead.lead === selectedLeadName) ?? report.leads[0] ?? null
    : null;

  const chartOption = useMemo(() => {
    if (!selectedLead || !report) return {};
    const rate = selectedLead.sampling_rate || 1;
    const processed = selectedLead.samples.map((value, index) => [
      Number((index / rate).toFixed(5)),
      value,
    ]);
    const rawRate = Number(selectedLead.processing?.resampled_from_hz || rate) || rate;
    const raw =
      showRaw && selectedLead.raw_samples?.length
        ? selectedLead.raw_samples.map((value, index) => [
            Number((index / rawRate).toFixed(5)),
            value,
          ])
        : [];
    const peaks =
      report.measurements.lead_name === selectedLead.lead
        ? report.measurements.r_peaks_s.map((time) => {
            const index = Math.min(
              selectedLead.samples.length - 1,
              Math.max(0, Math.round(time * rate)),
            );
            return [time, selectedLead.samples[index] ?? 0];
          })
        : [];
    return {
      animation: false,
      grid: { left: 58, right: 22, top: 34, bottom: 54 },
      tooltip: { trigger: "axis", valueFormatter: (value: number) => `${value?.toFixed?.(3) ?? value} mV` },
      legend: { top: 0, data: showRaw ? ["滤波后", "原始"] : ["滤波后"] },
      xAxis: {
        type: "value",
        name: "时间 (s)",
        nameLocation: "middle",
        nameGap: 32,
        min: 0,
        max: processed.length ? processed[processed.length - 1][0] : undefined,
        splitLine: { lineStyle: { color: "#e2e8f0" } },
      },
      yAxis: {
        type: "value",
        name: "电压 (mV)",
        nameGap: 18,
        scale: true,
        splitLine: { lineStyle: { color: "#e2e8f0" } },
      },
      dataZoom: [{ type: "inside" }, { type: "slider", height: 18, bottom: 8 }],
      series: [
        {
          name: "滤波后",
          type: "line",
          showSymbol: false,
          data: processed,
          lineStyle: { width: 1.8, color: "#0d9488" },
          itemStyle: { color: "#0d9488" },
        },
        ...(raw.length
          ? [
              {
                name: "原始",
                type: "line",
                showSymbol: false,
                data: raw,
                lineStyle: { width: 1, color: "#94a3b8", type: "dashed" },
                itemStyle: { color: "#94a3b8" },
              },
            ]
          : []),
        ...(peaks.length
          ? [
              {
                name: "R 波",
                type: "scatter",
                symbolSize: 8,
                data: peaks,
                itemStyle: { color: "#dc2626" },
              },
            ]
          : []),
      ],
    };
  }, [selectedLead, report, showRaw]);

  const recordColumns: ColumnsType<ECGRecordSummary> = [
    { title: "页", dataIndex: "page_number", width: 60 },
    {
      title: "状态",
      dataIndex: "status",
      width: 100,
      render: (value: string) => <StatusTag status={value} />,
    },
    { title: "导联", dataIndex: "leads_count", width: 70 },
    {
      title: "心率",
      dataIndex: "heart_rate_bpm",
      width: 90,
      render: (value: number | null) => (value ? `${formatNumber(value)} bpm` : "—"),
    },
    {
      title: "时间",
      dataIndex: "created_at",
      width: 150,
      render: (value: string) => (
        <span className="mono muted">{dayjs(value).format("MM-DD HH:mm")}</span>
      ),
    },
    {
      title: "",
      key: "open",
      width: 80,
      render: (_, row) => (
        <Button size="small" type="link" onClick={() => openRecord(row.id)}>
          查看
        </Button>
      ),
    },
  ];

  const leadColumns: ColumnsType<ECGLead> = [
    {
      title: "导联",
      dataIndex: "lead",
      width: 70,
      render: (value: string) => <strong>{value}</strong>,
    },
    {
      title: "覆盖率",
      key: "coverage",
      width: 90,
      render: (_, lead) => `${Math.round(Number(lead.quality?.coverage ?? 0) * 100)}%`,
    },
    {
      title: "质量分",
      key: "score",
      width: 90,
      render: (_, lead) => formatNumber(Number(lead.quality?.score ?? 0), 2),
    },
    {
      title: "标签",
      key: "label",
      width: 120,
      render: (_, lead) =>
        lead.quality?.label_inferred ? (
          <Tag color="gold">布局推断</Tag>
        ) : (
          <Tag color="green">OCR</Tag>
        ),
    },
    {
      title: "采样率",
      dataIndex: "sampling_rate",
      width: 90,
      render: (value: number) => `${Math.round(value)} Hz`,
    },
  ];

  return (
    <>
      <PageHeader
        title="ECG 心电图数字化工作站"
        description="从心电图纸质图像或 PDF 中提取 12 导联波形，转换为带物理单位的时间/电压信号。标定、网格与导联识别结果全部记录来源和置信度。"
        actions={<Tag color="purple">Phase 3 · 图像流水线</Tag>}
      />

      <div className="panel" style={{ marginBottom: 16 }}>
        <div className="panel-title">
          <h3>1. 选择或上传 ECG</h3>
          <span className="muted" style={{ fontSize: 12 }}>
            支持 PNG / JPG / TIFF / BMP / PDF
          </span>
        </div>
        <div className="grid-2">
          <div>
            <Space direction="vertical" style={{ width: "100%" }} size={10}>
              <Select
                showSearch
                allowClear
                style={{ width: "100%" }}
                placeholder="选择已上传的文档"
                value={documentId ?? undefined}
                onChange={(value) => {
                  chooseDocument(value ?? null);
                  setPageNumber(1);
                  openRecord(null);
                }}
                optionFilterProp="label"
                options={(documentsQuery.data ?? []).map((document: DocumentRecord) => ({
                  value: document.id,
                  label: `${document.original_filename} · ${document.page_count} 页 · ${document.status}`,
                }))}
              />
              <Space wrap>
                <span className="muted">页</span>
                <InputNumber
                  min={1}
                  max={selectedDocument?.page_count ?? 1}
                  value={pageNumber}
                  onChange={(value) => setPageNumber(Number(value) || 1)}
                />
                <span className="muted">纸速 (mm/s)</span>
                <InputNumber
                  min={1}
                  max={100}
                  value={paperSpeed}
                  onChange={setPaperSpeed}
                  placeholder="25"
                />
                <span className="muted">增益 (mm/mV)</span>
                <InputNumber min={1} max={100} value={gain} onChange={setGain} placeholder="10" />
                <span className="muted">小格像素 (可选)</span>
                <InputNumber
                  min={1}
                  max={50}
                  value={smallGrid}
                  onChange={setSmallGrid}
                  placeholder="自动检测"
                />
              </Space>
              <Space>
                <Button
                  type="primary"
                  icon={<PlayCircleOutlined />}
                  disabled={!canWrite || !documentId || !paperSpeed || !gain}
                  loading={startMutation.isPending}
                  onClick={() => startMutation.mutate()}
                >
                  开始数字化
                </Button>
                <Button
                  icon={<ReloadOutlined />}
                  onClick={() => {
                    void documentsQuery.refetch();
                    void recordsQuery.refetch();
                    void recordQuery.refetch();
                  }}
                >
                  刷新
                </Button>
                {!canWrite ? <Tag>仅研究员/管理员可提交</Tag> : null}
              </Space>
              <p className="upload-note">
                纸速和增益必须由用户确认，或从图像印刷文字中识别；系统不会仅凭图像尺寸猜测。
                无法确认时会明确失败。
              </p>
            </Space>
          </div>
          <div>
            <Upload.Dragger
              accept={ACCEPT}
              multiple={false}
              showUploadList={false}
              disabled={uploading || !canWrite}
              beforeUpload={(file) => {
                void upload(file as File);
                return Upload.LIST_IGNORE;
              }}
            >
              <p style={{ margin: 0 }}>
                <CloudUploadOutlined style={{ fontSize: 24, color: "var(--brand)" }} /> 上传新的
                ECG 文档
              </p>
              <p className="upload-note" style={{ marginBottom: 0 }}>
                上传后会复用文档渲染和存储流程；ECG 分析由独立任务执行。
              </p>
            </Upload.Dragger>
          </div>
        </div>
      </div>

      {recordQuery.isLoading ? <LoadingBlock tip="加载 ECG 记录…" /> : null}
      {recordQuery.isError ? (
        <ErrorBlock message={getErrorMessage(recordQuery.error)} />
      ) : null}
      {record?.status === "failed" ? (
        <Alert
          type="error"
          showIcon
          style={{ marginBottom: 16 }}
          message="ECG 数字化失败"
          description={record.error_message ?? "未知错误"}
        />
      ) : null}
      {record && ["queued", "running"].includes(record.status) ? (
        <div className="panel" style={{ marginBottom: 16 }}>
          <div className="panel-title">
            <h3>分析进行中</h3>
            <StatusTag status={record.status} />
          </div>
          <Progress percent={record.status === "running" ? 60 : 15} status="active" />
          <p className="muted" style={{ fontSize: 12 }}>
            正在执行图像质量评估、网格检测、导联识别、波形提取与信号分析。完成后自动刷新。
          </p>
        </div>
      ) : null}

      {report ? (
        <>
          <div className="stat-grid" style={{ marginBottom: 16 }}>
            <div className="stat-card">
              <div className="stat-label">平均心率（算法）</div>
              <div className="stat-value">
                {report.measurements.heart_rate_bpm
                  ? formatNumber(report.measurements.heart_rate_bpm, 0)
                  : "—"}
              </div>
              <div className="stat-hint">
                bpm · 导联 {report.measurements.lead_name ?? "—"}
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-label">R 波数量</div>
              <div className="stat-value">{report.measurements.r_peaks_s.length}</div>
              <div className="stat-hint">
                RR 间期 {report.measurements.rr_intervals_s.length} 个
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-label">导联</div>
              <div className="stat-value">{report.leads.length}</div>
              <div className="stat-hint">共 12 个标准导联</div>
            </div>
            <div className="stat-card">
              <div className="stat-label">图像质量</div>
              <div className="stat-value">{formatNumber(report.image_quality.score, 2)}</div>
              <div className="stat-hint">0–1 · 需结合人工复核</div>
            </div>
            <div className="stat-card">
              <div className="stat-label">OCR 报告心率</div>
              <div className="stat-value">
                {report.processing_metadata.ocr_heart_rate_bpm
                  ? formatNumber(report.processing_metadata.ocr_heart_rate_bpm, 0)
                  : "—"}
              </div>
              <div className="stat-hint">如识别到，与算法心率分开存储</div>
            </div>
          </div>

          {report.processing_metadata.warnings.length ? (
            <Alert
              type="warning"
              showIcon
              style={{ marginBottom: 16 }}
              message="质量与识别提示"
              description={report.processing_metadata.warnings.join("；")}
            />
          ) : null}

          <div className="grid-2" style={{ marginBottom: 16 }}>
            <div className="panel">
              <div className="panel-title">
                <h3>原始 ECG 图像</h3>
                <span className="mono">{report.calibration.small_grid_px.toFixed(2)} px/小格</span>
              </div>
              {imageError ? (
                <Empty description={imageError} />
              ) : imageUrl ? (
                <img
                  src={imageUrl}
                  alt="ECG 原始页面"
                  style={{ width: "100%", borderRadius: 8, border: "1px solid var(--line)" }}
                />
              ) : (
                <Empty description="页面图像加载中…" />
              )}
              <div className="review-note" style={{ marginTop: 10 }}>
                标定：{formatNumber(report.calibration.paper_speed_mm_s, 0)} mm/s ·
                {formatNumber(report.calibration.gain_mm_mv, 0)} mm/mV · 置信度{" "}
                {formatNumber(report.calibration.confidence, 2)}。检测到的小格间距{" "}
                {formatNumber(report.calibration.small_grid_px, 2)} px。
              </div>
            </div>
            <div className="panel">
              <div className="panel-title">
                <h3>数字化波形</h3>
                <Space>
                  <Checkbox
                    checked={showRaw}
                    onChange={(event) => setShowRaw(event.target.checked)}
                    disabled={!selectedLead?.raw_samples?.length}
                  >
                    显示原始
                  </Checkbox>
                  <Select
                    value={selectedLead?.lead}
                    style={{ width: 110 }}
                    onChange={setSelectedLeadName}
                    options={report.leads.map((lead) => ({
                      value: lead.lead,
                      label: `导联 ${lead.lead}`,
                    }))}
                  />
                </Space>
              </div>
              <ReactECharts option={chartOption} style={{ height: 360 }} notMerge />
              <div className="muted mono" style={{ fontSize: 11 }}>
                {selectedLead
                  ? `${selectedLead.lead} · ${Math.round(selectedLead.sampling_rate)} Hz · ${formatNumber(
                      selectedLead.samples.length / selectedLead.sampling_rate,
                      2,
                    )} s · ${selectedLead.amplitude_unit}`
                  : "无波形"}
              </div>
            </div>
          </div>

          <div className="grid-2">
            <div className="panel">
              <div className="panel-title">
                <h3>标定与测量</h3>
                <StatusTag status={record?.status ?? "succeeded"} />
              </div>
              <Descriptions size="small" column={1}>
                <Descriptions.Item label="小格 / 大格">
                  {formatNumber(report.calibration.small_grid_px, 2)} px /{" "}
                  {formatNumber(report.calibration.large_grid_px, 1)} px
                </Descriptions.Item>
                <Descriptions.Item label="时间 / 电压比例">
                  {report.calibration.seconds_per_pixel.toFixed(5)} s/px ·{" "}
                  {report.calibration.mv_per_pixel.toFixed(5)} mV/px
                </Descriptions.Item>
                <Descriptions.Item label="标定方法 / 置信度">
                  {report.calibration.method} · {formatNumber(report.calibration.confidence, 2)}
                </Descriptions.Item>
                <Descriptions.Item label="RR 间期（中位）">
                  {report.measurements.rr_intervals_s.length
                    ? `${formatNumber(
                        [...report.measurements.rr_intervals_s].sort((a, b) => a - b)[
                          Math.floor(report.measurements.rr_intervals_s.length / 2)
                        ],
                        3,
                      )} s`
                    : "—"}
                </Descriptions.Item>
                <Descriptions.Item label="心率变异性 (SDNN)">
                  {report.measurements.heart_rate_variability_sdnn_ms
                    ? `${formatNumber(report.measurements.heart_rate_variability_sdnn_ms, 1)} ms`
                    : "—"}
                </Descriptions.Item>
                <Descriptions.Item label="算法">
                  {report.measurements.algorithm} · {report.processing_metadata.algorithm}
                </Descriptions.Item>
                <Descriptions.Item label="图像质量提示">
                  {report.image_quality.issues.length
                    ? report.image_quality.issues.join("；")
                    : "无明显问题"}
                </Descriptions.Item>
              </Descriptions>
              <Space style={{ marginTop: 12 }} wrap>
                <Button
                  icon={<DownloadOutlined />}
                  onClick={() =>
                    void ecgApi
                      .download(record!.id, "json")
                      .then(() => message.success("已导出 JSON"))
                      .catch((error) => message.error(getErrorMessage(error)))
                  }
                >
                  JSON
                </Button>
                <Button
                  onClick={() =>
                    void ecgApi
                      .download(record!.id, "csv")
                      .then(() => message.success("已导出 CSV"))
                      .catch((error) => message.error(getErrorMessage(error)))
                  }
                >
                  CSV
                </Button>
                <Button
                  onClick={() =>
                    void ecgApi
                      .download(record!.id, "npz")
                      .then(() => message.success("已导出 NPZ"))
                      .catch((error) => message.error(getErrorMessage(error)))
                  }
                >
                  NPZ
                </Button>
              </Space>
            </div>
            <div className="panel">
              <div className="panel-title">
                <h3>导联质量</h3>
                <span className="muted" style={{ fontSize: 11 }}>
                  标签推断需人工确认
                </span>
              </div>
              <Table<ECGLead>
                rowKey="lead"
                size="small"
                pagination={false}
                columns={leadColumns}
                dataSource={report.leads}
                scroll={{ x: 480 }}
              />
            </div>
          </div>

          <Alert
            style={{ marginTop: 16 }}
            type="warning"
            showIcon
            message="研究用途输出"
            description={report.processing_metadata.disclaimer}
          />
        </>
      ) : null}

      {!report && !record && documentId ? (
        <div className="panel">
          <div className="panel-title">
            <h3>历史 ECG 记录</h3>
          </div>
          {recordsQuery.isLoading ? (
            <LoadingBlock />
          ) : (
            <Table<ECGRecordSummary>
              rowKey="id"
              size="small"
              columns={recordColumns}
              dataSource={recordsQuery.data ?? []}
              pagination={false}
              locale={{ emptyText: "尚无 ECG 记录。设置标定参数后开始数字化。" }}
            />
          )}
          <div style={{ marginTop: 16 }}>
            <Alert
              type="info"
              showIcon
              message="当前版本的能力边界"
              description="支持合成/清晰扫描的 12 导联 ECG、彩色网格与标准 3×4 布局。手机拍摄的严重透视、无颜色网格、非标准布局需要人工参数或后续增强；无把握时会失败而不是编造波形。"
            />
          </div>
        </div>
      ) : null}

      {!documentId ? (
        <div className="panel">
          <div className="panel-title">
            <h3>
              <HeartOutlined /> 开始 ECG 数字化
            </h3>
          </div>
          <Empty description="请选择或上传一份 ECG 文档。" />
        </div>
      ) : null}

      <div style={{ marginTop: 14, color: "var(--muted)", fontSize: 11, lineHeight: 1.7 }}>
        ECG 波形、R 波和心率均为图像数字化与算法估计结果，必须由专业人员复核；不构成临床诊断。
      </div>
    </>
  );
}
