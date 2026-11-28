import {
  CloudUploadOutlined,
  DownloadOutlined,
  EditOutlined,
  MergeCellsOutlined,
  ReloadOutlined,
} from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Alert,
  App,
  Button,
  Descriptions,
  Empty,
  Input,
  InputNumber,
  Modal,
  Progress,
  Select,
  Space,
  Table,
  Tabs,
  Tag,
  Upload,
} from "antd";
import type { ColumnsType } from "antd/es/table";
import ReactECharts from "echarts-for-react";
import dayjs from "dayjs";
import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";

import { getErrorMessage } from "@/api/client";
import { documentApi, temperatureApi } from "@/api/endpoints";
import { LoadingBlock } from "@/components/Feedback";
import { PageHeader } from "@/components/PageHeader";
import { StatusTag } from "@/components/StatusTag";
import { useBlobUrl } from "@/hooks/useBlobUrl";
import { useAuthStore } from "@/stores/auth";
import type {
  DocumentRecord,
  TemperatureLegendEntry,
  TemperaturePoint,
  TemperatureRecordDetail,
  TemperatureRecordSummary,
} from "@/types";

const SERIES_LABELS: Record<string, string> = {
  temperature: "体温",
  pulse: "脉搏 / 心率",
  respiration: "呼吸",
  pain: "疼痛评分",
  blood_pressure: "血压",
};

const MEASUREMENT_LABELS: Record<string, string> = {
  axillary: "腋温",
  oral: "口温",
  rectal: "肛温",
  tympanic: "耳温",
  unknown: "未知",
};

function formatTime(value: string | null | undefined): string {
  if (!value) return "—";
  const parsed = dayjs(value);
  return parsed.isValid() ? parsed.format("MM-DD HH:mm") : value;
}

export function TemperatureWorkstationPage() {
  const { message } = App.useApp();
  const queryClient = useQueryClient();
  const user = useAuthStore((state) => state.user);
  const canWrite = user?.role === "admin" || user?.role === "researcher";
  const canReview = user?.role === "admin" || user?.role === "reviewer";

  const [searchParams, setSearchParams] = useSearchParams();
  const [documentId, setDocumentId] = useState<string | null>(() => searchParams.get("document"));
  const [pageNumber, setPageNumber] = useState(1);
  const [recordId, setRecordId] = useState<string | null>(() => searchParams.get("record"));
  const [uploading, setUploading] = useState(false);
  const [selectedSeries, setSelectedSeries] = useState("temperature");
  const [tempMin, setTempMin] = useState<number | null>(35);
  const [tempMax, setTempMax] = useState<number | null>(42);
  const [pulseMin, setPulseMin] = useState<number | null>(40);
  const [pulseMax, setPulseMax] = useState<number | null>(140);
  const [measurementType, setMeasurementType] = useState<string | undefined>();
  const [mergeIds, setMergeIds] = useState<string[]>([]);
  const [editPoint, setEditPoint] = useState<{
    series: string;
    index: number;
    point: TemperaturePoint;
  } | null>(null);
  const [revisedValue, setRevisedValue] = useState<number | null>(null);
  const [revisionReason, setRevisionReason] = useState("");

  const setUrlRecord = (id: string | null, document: string | null = documentId) => {
    setRecordId(id);
    const next = new URLSearchParams(searchParams);
    if (document) next.set("document", document);
    else next.delete("document");
    if (id) next.set("record", id);
    else next.delete("record");
    setSearchParams(next, { replace: true });
  };

  const documentsQuery = useQuery({
    queryKey: ["documents", "temperature"],
    queryFn: () => documentApi.list({ limit: 200 }),
  });
  const recordsQuery = useQuery({
    queryKey: ["temperature-records", documentId],
    queryFn: () => temperatureApi.listForDocument(documentId!),
    enabled: !!documentId,
    refetchInterval: (query) => {
      const records = query.state.data as TemperatureRecordSummary[] | undefined;
      return records?.some((item) => ["queued", "running"].includes(item.status))
        ? 3000
        : false;
    },
  });
  const recordQuery = useQuery({
    queryKey: ["temperature-record", recordId],
    queryFn: () => temperatureApi.get(recordId!),
    enabled: !!recordId,
    refetchInterval: (query) => {
      const record = query.state.data as TemperatureRecordDetail | undefined;
      return record && ["queued", "running"].includes(record.status) ? 1500 : false;
    },
  });
  const record = recordQuery.data;
  const report = record?.report ?? null;
  const selectedDocument = (documentsQuery.data ?? []).find(
    (item) => item.id === documentId,
  );
  const { url: imageUrl } = useBlobUrl(
    selectedDocument ? documentApi.pageImageUrl(selectedDocument.id, pageNumber) : null,
  );

  const startMutation = useMutation({
    mutationFn: () =>
      temperatureApi.start(documentId!, {
        page_number: pageNumber,
        temperature_min_c: tempMin ?? undefined,
        temperature_max_c: tempMax ?? undefined,
        pulse_min_bpm: pulseMin ?? undefined,
        pulse_max_bpm: pulseMax ?? undefined,
        measurement_type_override: measurementType,
      }),
    onSuccess: (created) => {
      message.success("体温单识别任务已提交");
      setUrlRecord(created.id);
      void queryClient.invalidateQueries({ queryKey: ["temperature-records", documentId] });
    },
    onError: (error) => message.error(getErrorMessage(error)),
  });

  const correctionMutation = useMutation({
    mutationFn: () =>
      temperatureApi.addCorrection(record!.id, {
        series: editPoint!.series,
        point_index: editPoint!.index,
        revised_value: revisedValue!,
        reason: revisionReason || null,
      }),
    onSuccess: () => {
      message.success("修订已保存，原始识别值未被覆盖");
      setEditPoint(null);
      setRevisedValue(null);
      setRevisionReason("");
      void recordQuery.refetch();
    },
    onError: (error) => message.error(getErrorMessage(error)),
  });

  const mergeMutation = useMutation({
    mutationFn: () => temperatureApi.merge(mergeIds),
    onSuccess: (merged) => {
      message.success("跨页记录已合并");
      setUrlRecord(merged.id);
      setMergeIds([]);
      void queryClient.invalidateQueries({ queryKey: ["temperature-records", documentId] });
    },
    onError: (error) => message.error(getErrorMessage(error)),
  });

  const upload = async (file: File) => {
    setUploading(true);
    try {
      const document = await documentApi.upload(file);
      setDocumentId(document.id);
      setPageNumber(1);
      setUrlRecord(null, document.id);
      void queryClient.invalidateQueries({ queryKey: ["documents"] });
    } catch (error) {
      message.error(getErrorMessage(error));
    } finally {
      setUploading(false);
    }
  };

  const chartSeries = useMemo(
    () => report?.series[selectedSeries] ?? [],
    [report, selectedSeries],
  );
  const legendEntry = report?.legend.find((item) => item.series === selectedSeries);
  const chartColor = legendEntry
    ? `rgb(${legendEntry.color_rgb[0]}, ${legendEntry.color_rgb[1]}, ${legendEntry.color_rgb[2]})`
    : "#0d9488";

  const chartOption = useMemo(() => {
    if (!report || !chartSeries.length) return {};
    const timeLabels = report.timestamps.map((value) => formatTime(value));
    return {
      animation: false,
      grid: { left: 60, right: 28, top: 30, bottom: 64 },
      tooltip: { trigger: "axis" },
      xAxis: {
        type: "category",
        data: timeLabels,
        axisLabel: { rotate: 35, fontSize: 10 },
        name: "日期 / 时间",
        nameLocation: "middle",
        nameGap: 50,
      },
      yAxis: {
        type: "value",
        name: SERIES_LABELS[selectedSeries] ?? selectedSeries,
        scale: true,
      },
      dataZoom: [{ type: "inside" }, { type: "slider", height: 16, bottom: 8 }],
      series: [
        {
          type: "line",
          name: SERIES_LABELS[selectedSeries] ?? selectedSeries,
          data: chartSeries.map((point) => [point.timestamp ? formatTime(point.timestamp) : point.column_index, point.value]),
          symbolSize: 7,
          lineStyle: { width: 2, color: chartColor },
          itemStyle: { color: chartColor },
        },
      ],
    };
  }, [report, chartSeries, selectedSeries, chartColor]);

  const pointColumns: ColumnsType<TemperaturePoint> = [
    {
      title: "时间",
      key: "time",
      width: 150,
      render: (_, point) => (
        <span>
          {formatTime(point.timestamp)}
          {point.timestamp_inferred ? <Tag color="gold">推断</Tag> : null}
        </span>
      ),
    },
    {
      title: "识别值",
      dataIndex: "value",
      width: 110,
      render: (value: number) => <strong>{value.toFixed(2)}</strong>,
    },
    {
      title: "单位",
      dataIndex: "unit",
      width: 80,
    },
    {
      title: "人工修订",
      key: "correction",
      render: (_, _point, index) => {
        const correction = record?.corrections.find(
          (item) => item.series === selectedSeries && item.point_index === index,
        );
        if (correction) {
          return (
            <span>
              <Tag color="green">{correction.revised_value.toFixed(2)}</Tag>
              {correction.reason ? (
                <span className="muted" style={{ fontSize: 11 }}>
                  {correction.reason}
                </span>
              ) : null}
            </span>
          );
        }
        return <span className="muted">未修订</span>;
      },
    },
    {
      title: "",
      key: "edit",
      width: 86,
      render: (_, point, index) => (
        <Button
          size="small"
          icon={<EditOutlined />}
          disabled={!canReview}
          onClick={() => {
            setEditPoint({ series: selectedSeries, index, point });
            setRevisedValue(point.value);
            setRevisionReason("");
          }}
        >
          修订
        </Button>
      ),
    },
  ];

  const recordColumns: ColumnsType<TemperatureRecordSummary> = [
    { title: "页", dataIndex: "page_number", width: 60 },
    {
      title: "状态",
      dataIndex: "status",
      width: 100,
      render: (value: string) => <StatusTag status={value} />,
    },
    {
      title: "测量类型",
      dataIndex: "measurement_type",
      width: 110,
      render: (value: string | null) => MEASUREMENT_LABELS[value ?? "unknown"] ?? value ?? "—",
    },
    { title: "曲线", dataIndex: "series_count", width: 70 },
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
        <Button size="small" type="link" onClick={() => setUrlRecord(row.id)}>
          查看
        </Button>
      ),
    },
  ];

  return (
    <>
      <PageHeader
        title="体温单识别工作站"
        description="识别目标医院体温单版式（7 天 × 6 时段、三纵轴、底部符号图例、血压行），以及结构化体温单；支持人工修订、测量类型确认和同文档跨页合并。"
        actions={<Tag color="purple">Phase 4.1 · 目标医院版式</Tag>}
      />

      <div className="panel" style={{ marginBottom: 16 }}>
        <div className="panel-title">
          <h3>1. 选择文档与标定范围</h3>
          <span className="muted" style={{ fontSize: 12 }}>
            无法确认的测量类型会标记为 unknown
          </span>
        </div>
        <div className="grid-2">
          <Space direction="vertical" style={{ width: "100%" }} size={10}>
            <Select
              showSearch
              allowClear
              style={{ width: "100%" }}
              placeholder="选择已上传的体温单文档"
              optionFilterProp="label"
              value={documentId ?? undefined}
              onChange={(value) => {
                setDocumentId(value ?? null);
                setPageNumber(1);
                setUrlRecord(null, value ?? null);
                setRecordId(null);
              }}
              options={(documentsQuery.data ?? []).map((document: DocumentRecord) => ({
                value: document.id,
                label: `${document.original_filename} · ${document.page_count} 页`,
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
              <span className="muted">体温范围</span>
              <InputNumber min={25} max={45} value={tempMin} onChange={setTempMin} />
              <InputNumber min={30} max={50} value={tempMax} onChange={setTempMax} />
              <span className="muted">脉搏范围</span>
              <InputNumber min={0} max={250} value={pulseMin} onChange={setPulseMin} />
              <InputNumber min={20} max={300} value={pulseMax} onChange={setPulseMax} />
              <span className="muted">体温类型</span>
              <Select
                allowClear
                placeholder="自动识别"
                style={{ width: 120 }}
                value={measurementType}
                onChange={setMeasurementType}
                options={[
                  { value: "axillary", label: "腋温" },
                  { value: "oral", label: "口温" },
                  { value: "rectal", label: "肛温" },
                  { value: "tympanic", label: "耳温" },
                ]}
              />
            </Space>
            <Space>
              <Button
                type="primary"
                disabled={!canWrite || !documentId}
                loading={startMutation.isPending}
                onClick={() => startMutation.mutate()}
              >
                开始识别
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
              轴范围用于数值换算；系统仍会尝试读取左侧体温刻度。识别失败时不会生成曲线。
            </p>
          </Space>
          <Upload.Dragger
            accept=".png,.jpg,.jpeg,.tif,.tiff,.bmp,.pdf"
            showUploadList={false}
            disabled={uploading || !canWrite}
            beforeUpload={(file) => {
              void upload(file as File);
              return Upload.LIST_IGNORE;
            }}
          >
            <p style={{ margin: 0 }}>
              <CloudUploadOutlined style={{ fontSize: 24, color: "var(--brand)" }} /> 上传体温单
            </p>
            <p className="upload-note" style={{ marginBottom: 0 }}>
              支持 PNG/JPG/TIFF/BMP/PDF。
            </p>
          </Upload.Dragger>
        </div>
      </div>

      {recordQuery.isLoading ? <LoadingBlock /> : null}
      {recordQuery.isError && recordId ? (
        <Alert
          type="error"
          showIcon
          style={{ marginBottom: 16 }}
          message="无法加载该体温单记录"
          description={`${getErrorMessage(recordQuery.error)} 该记录可能已被删除，或链接中的记录编号不属于当前文档。`}
          action={
            <Button
              size="small"
              onClick={() => {
                setUrlRecord(null);
                setRecordId(null);
              }}
            >
              清除失效记录
            </Button>
          }
        />
      ) : null}
      {record?.status === "failed" ? (
        <Alert
          type="error"
          showIcon
          style={{ marginBottom: 16 }}
          message="体温单识别失败"
          description={record.error_message}
        />
      ) : null}
      {record && ["queued", "running"].includes(record.status) ? (
        <div className="panel" style={{ marginBottom: 16 }}>
          <Progress percent={record.status === "running" ? 60 : 15} status="active" />
          <span className="muted">识别中，完成后自动刷新。</span>
        </div>
      ) : null}

      {report ? (
        <>
          <div className="stat-grid" style={{ marginBottom: 16 }}>
            <div className="stat-card">
              <div className="stat-label">测量类型</div>
              <div className="stat-value" style={{ fontSize: 24 }}>
                {MEASUREMENT_LABELS[report.measurement_type] ?? report.measurement_type}
              </div>
              <div className="stat-hint">来自图例，不默认填充</div>
            </div>
            <div className="stat-card">
              <div className="stat-label">曲线数量</div>
              <div className="stat-value">{Object.keys(report.series).length}</div>
              <div className="stat-hint">{Object.keys(report.series).map((key) => SERIES_LABELS[key] ?? key).join(" / ")}</div>
            </div>
            <div className="stat-card">
              <div className="stat-label">时间列</div>
              <div className="stat-value">{report.timestamps.length}</div>
              <div className="stat-hint">
                推断时间 {report.series[selectedSeries]?.filter((point) => point.timestamp_inferred).length ?? 0} 个
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-label">网格质量</div>
              <div className="stat-value">{report.image_quality.score.toFixed(2)}</div>
              <div className="stat-hint">列 {report.image_quality.columns ?? "—"} · 行 {report.image_quality.rows ?? "—"}</div>
            </div>
            <div className="stat-card">
              <div className="stat-label">血压记录</div>
              <div className="stat-value">{report.blood_pressure.length}</div>
              <div className="stat-hint">文本识别，mmHg</div>
            </div>
          </div>

          {report.warnings.length ? (
            <Alert
              type="warning"
              showIcon
              style={{ marginBottom: 16 }}
              message="识别提示"
              description={report.warnings.join("；")}
            />
          ) : null}

          <div className="grid-2" style={{ marginBottom: 16 }}>
            <div className="panel">
              <div className="panel-title">
                <h3>原始图表</h3>
                <span className="mono">
                  {report.timestamps.length} 列 · {report.image_quality.columns ?? "?"} 网格列
                </span>
              </div>
              {imageUrl ? (
                <img
                  src={imageUrl}
                  alt="体温单原始页面"
                  style={{ width: "100%", borderRadius: 8, border: "1px solid var(--line)" }}
                />
              ) : (
                <Empty description="页面图像不可用" />
              )}
              <div style={{ marginTop: 10 }}>
                {report.legend.map((entry: TemperatureLegendEntry) => (
                  <Tag
                    key={entry.series}
                    color={`rgb(${entry.color_rgb[0]},${entry.color_rgb[1]},${entry.color_rgb[2]})`}
                  >
                    {entry.label} · {SERIES_LABELS[entry.series] ?? entry.series}
                  </Tag>
                ))}
              </div>
            </div>
            <div className="panel">
              <div className="panel-title">
                <h3>数字化曲线</h3>
                <Select
                  style={{ width: 150 }}
                  value={selectedSeries}
                  onChange={setSelectedSeries}
                  options={Object.keys(report.series).map((name) => ({
                    value: name,
                    label: SERIES_LABELS[name] ?? name,
                  }))}
                />
              </div>
              <ReactECharts option={chartOption} style={{ height: 390 }} notMerge />
            </div>
          </div>

          <Tabs
            items={[
              {
                key: "points",
                label: `数据点 (${chartSeries.length})`,
                children: (
                  <Table<TemperaturePoint>
                    rowKey={(point) => `${selectedSeries}-${point.column_index}`}
                    size="small"
                    columns={pointColumns}
                    dataSource={chartSeries}
                    pagination={false}
                    scroll={{ x: 640 }}
                  />
                ),
              },
              {
                key: "corrections",
                label: `修订历史 (${record?.corrections.length ?? 0})`,
                children: (
                  <Table
                    rowKey="id"
                    size="small"
                    pagination={false}
                    dataSource={record?.corrections ?? []}
                    columns={[
                      { title: "曲线", dataIndex: "series", render: (value: string) => SERIES_LABELS[value] ?? value },
                      { title: "时间", dataIndex: "timestamp", render: (value: string | null) => formatTime(value) },
                      { title: "原值", dataIndex: "original_value" },
                      { title: "修订值", dataIndex: "revised_value" },
                      { title: "原因", dataIndex: "reason" },
                    ]}
                  />
                ),
              },
              {
                key: "bp",
                label: `血压 (${report.blood_pressure.length})`,
                children: (
                  <Table
                    rowKey={(point) => `${point.timestamp}-${point.systolic}`}
                    size="small"
                    pagination={false}
                    dataSource={report.blood_pressure}
                    columns={[
                      { title: "时间", dataIndex: "timestamp", render: (value: string | null) => formatTime(value) },
                      { title: "收缩压", dataIndex: "systolic", render: (value: number) => `${value} mmHg` },
                      { title: "舒张压", dataIndex: "diastolic", render: (value: number) => `${value} mmHg` },
                      { title: "原文", dataIndex: "source_text" },
                    ]}
                  />
                ),
              },
            ]}
          />

          <div className="grid-2" style={{ marginTop: 16 }}>
            <div className="panel">
              <div className="panel-title">
                <h3>标定与坐标</h3>
              </div>
              <Descriptions size="small" column={1}>
                <Descriptions.Item label="体温轴方法">
                  {String((report.axis.temperature as Record<string, unknown>)?.method ?? "—")}
                </Descriptions.Item>
                <Descriptions.Item label="网格">
                  列 {report.image_quality.columns ?? "—"} · 行 {report.image_quality.rows ?? "—"} · 置信度{" "}
                  {report.image_quality.grid_confidence ?? "—"}
                </Descriptions.Item>
                <Descriptions.Item label="算法">
                  {String(report.provenance.algorithm ?? "—")}
                </Descriptions.Item>
                <Descriptions.Item label="缺失时间">
                  {report.image_quality.missing_timestamps ?? 0}
                </Descriptions.Item>
              </Descriptions>
              <Space style={{ marginTop: 12 }}>
                <Button
                  icon={<DownloadOutlined />}
                  onClick={() =>
                    void temperatureApi
                      .download(record!.id, "json")
                      .then(() => message.success("已导出 JSON"))
                      .catch((error) => message.error(getErrorMessage(error)))
                  }
                >
                  JSON
                </Button>
                <Button
                  onClick={() =>
                    void temperatureApi
                      .download(record!.id, "csv")
                      .then(() => message.success("已导出 CSV"))
                      .catch((error) => message.error(getErrorMessage(error)))
                  }
                >
                  CSV
                </Button>
              </Space>
            </div>
            <div className="panel">
              <div className="panel-title">
                <h3>
                  <MergeCellsOutlined /> 跨页合并
                </h3>
              </div>
              <Select
                mode="multiple"
                style={{ width: "100%" }}
                placeholder="选择同文档的多个识别记录"
                value={mergeIds}
                onChange={setMergeIds}
                options={(recordsQuery.data ?? [])
                  .filter((item) => item.status === "succeeded")
                  .map((item) => ({
                    value: item.id,
                    label: `第 ${item.page_number} 页 · ${formatTime(item.created_at)}`,
                  }))}
              />
              <Button
                type="primary"
                style={{ marginTop: 10 }}
                disabled={mergeIds.length < 2 || !canWrite}
                loading={mergeMutation.isPending}
                onClick={() => mergeMutation.mutate()}
              >
                合并记录
              </Button>
              <p className="upload-note">
                仅合并同一文档的成功记录，按时间戳排序；重复时间保留首条并写入警告。原始记录保持不变。
              </p>
            </div>
          </div>

          <Alert
            style={{ marginTop: 16 }}
            type="warning"
            showIcon
            message="研究用途输出"
            description="体温单曲线和数值为图像识别结果，必须人工复核；未知测量类型不会被默认填充。"
          />
        </>
      ) : null}

      {!report && !record && documentId ? (
        <div className="panel">
          <div className="panel-title">
            <h3>历史体温单记录</h3>
          </div>
          {recordsQuery.isLoading ? (
            <LoadingBlock />
          ) : (
            <Table<TemperatureRecordSummary>
              rowKey="id"
              size="small"
              columns={recordColumns}
              dataSource={recordsQuery.data ?? []}
              pagination={false}
              locale={{ emptyText: "尚无体温单记录。" }}
            />
          )}
        </div>
      ) : null}

      {!documentId ? (
        <div className="panel">
          <Empty description="请选择或上传一份体温单。" />
        </div>
      ) : null}

      <Modal
        open={editPoint !== null}
        title={`修订 ${SERIES_LABELS[editPoint?.series ?? ""] ?? editPoint?.series ?? ""}`}
        okText="保存修订"
        cancelText="取消"
        confirmLoading={correctionMutation.isPending}
        onCancel={() => setEditPoint(null)}
        onOk={() => {
          if (revisedValue === null) {
            message.warning("请输入修订值");
            return;
          }
          correctionMutation.mutate();
        }}
      >
        <p className="muted" style={{ fontSize: 12 }}>
          时间：{formatTime(editPoint?.point.timestamp)} · 原值：
          {editPoint?.point.value.toFixed(3)} {editPoint?.point.unit}
        </p>
        <InputNumber
          style={{ width: "100%" }}
          value={revisedValue}
          onChange={setRevisedValue}
          step={0.1}
        />
        <Input.TextArea
          style={{ marginTop: 10 }}
          value={revisionReason}
          onChange={(event) => setRevisionReason(event.target.value)}
          placeholder="修订原因"
          autoSize={{ minRows: 2 }}
        />
      </Modal>

      <div style={{ marginTop: 14, color: "var(--muted)", fontSize: 11, lineHeight: 1.7 }}>
        体温单结果仅供研究使用，必须由专业人员复核；不构成临床诊断。
      </div>
    </>
  );
}
