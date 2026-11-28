import { ReloadOutlined } from "@ant-design/icons";
import { useQuery } from "@tanstack/react-query";
import { Alert, Button, Col, Row, Space, Tag } from "antd";
import ReactECharts from "echarts-for-react";
import { Link } from "react-router-dom";

import { dashboardApi, systemApi } from "@/api/endpoints";
import { getErrorMessage } from "@/api/client";
import { ErrorBlock, LoadingBlock } from "@/components/Feedback";
import { PageHeader } from "@/components/PageHeader";
import { StatCard } from "@/components/StatCard";
import { FeatureStatusBadge } from "@/components/StatusTag";

const TASK_LABELS: Record<string, string> = {
  queued: "排队中",
  running: "识别中",
  succeeded: "成功",
  failed: "失败",
  cancelled: "已取消",
};

export function DashboardPage() {
  const statsQuery = useQuery({
    queryKey: ["dashboard-stats"],
    queryFn: dashboardApi.stats,
    refetchInterval: 30_000,
  });
  const featuresQuery = useQuery({
    queryKey: ["system-features"],
    queryFn: systemApi.features,
  });

  if (statsQuery.isLoading) return <LoadingBlock tip="加载工作台统计…" />;
  if (statsQuery.isError) {
    return (
      <ErrorBlock
        message={getErrorMessage(statsQuery.error)}
      />
    );
  }
  const stats = statsQuery.data!;
  const gpu = stats.gpu;

  const taskData = Object.entries(stats.ocr_tasks_by_status).map(([key, value]) => ({
    name: TASK_LABELS[key] ?? key,
    value,
  }));

  return (
    <>
      <PageHeader
        title="工作台"
        description="统计来自实时 API。GPU 与 OCR 设备为真实检测结果；不可用时不会显示为成功。"
        actions={
          <Space>
            <Button
              icon={<ReloadOutlined />}
              onClick={() => {
                void statsQuery.refetch();
                void featuresQuery.refetch();
              }}
              loading={statsQuery.isFetching}
            >
              刷新
            </Button>
            <Button type="primary" href="/documents">
              打开文档工作站
            </Button>
          </Space>
        }
      />

      <div className="stat-grid">
        <StatCard
          label="文档总数"
          value={stats.documents_total}
          hint={`完成 ${stats.documents_by_status.completed ?? 0} · 失败 ${stats.documents_by_status.failed ?? 0}`}
        />
        <StatCard
          label="OCR 任务"
          value={stats.ocr_tasks_total}
          hint={`成功 ${stats.ocr_tasks_by_status.succeeded ?? 0} · 进行中 ${(stats.ocr_tasks_by_status.running ?? 0) + (stats.ocr_tasks_by_status.queued ?? 0)}`}
        />
        <StatCard
          label="待复核"
          value={stats.review_pending}
          hint={`已通过 ${stats.review_approved} · 已驳回 ${stats.review_rejected}`}
        />
        <StatCard
          label="ECG 记录"
          value={stats.ecg_records_total}
          hint={`成功 ${stats.ecg_records_by_status?.succeeded ?? 0} · 失败 ${stats.ecg_records_by_status?.failed ?? 0}`}
        />
        <StatCard
          label="体温单记录"
          value={stats.temperature_records_total}
          hint={`成功 ${stats.temperature_records_by_status?.succeeded ?? 0} · 失败 ${stats.temperature_records_by_status?.failed ?? 0}`}
        />
        <StatCard label="患者档案" value={stats.patients_total} hint="伪匿名患者编号" />
      </div>

      <Row gutter={[16, 16]}>
        <Col xs={24} lg={14}>
          <div className="panel">
            <div className="panel-title">
              <h3>任务状态分布</h3>
              <span className="muted mono">实时 API</span>
            </div>
            {taskData.length ? (
              <ReactECharts
                style={{ height: 280 }}
                option={{
                  tooltip: { trigger: "item" },
                  legend: { bottom: 0, icon: "circle" },
                  color: ["#0d9488", "#2dd4bf", "#f59e0b", "#ef4444", "#94a3b8"],
                  series: [
                    {
                      type: "pie",
                      radius: ["48%", "72%"],
                      center: ["50%", "44%"],
                      avoidLabelOverlap: true,
                      itemStyle: { borderRadius: 5, borderColor: "#fff", borderWidth: 2 },
                      label: { formatter: "{b}\n{c}", fontSize: 12 },
                      data: taskData,
                    },
                  ],
                }}
              />
            ) : (
              <div style={{ height: 280, display: "grid", placeItems: "center" }}>
                <span className="muted">尚无 OCR 任务。上传文档后开始识别。</span>
              </div>
            )}
          </div>
        </Col>
        <Col xs={24} lg={10}>
          <div className="panel" style={{ marginBottom: 16 }}>
            <div className="panel-title">
              <h3>GPU 与推理设备</h3>
              <Tag color={gpu.gpus.length ? "green" : "default"}>
                {gpu.gpus.length ? "检测到 NVIDIA GPU" : "CPU 模式"}
              </Tag>
            </div>
            <dl className="kv-list">
              <dt>GPU</dt>
              <dd>
                {gpu.gpus.length
                  ? gpu.gpus.map((item) => `${item.name} (${item.memory_total_mb ?? "?"} MB)`).join("; ")
                  : "未检测到"}
              </dd>
              <dt>驱动版本</dt>
              <dd>{gpu.nvidia_driver_version ?? "—"}</dd>
              <dt>驱动 CUDA 版本</dt>
              <dd>{gpu.cuda_version_reported_by_driver ?? "—"}</dd>
              <dt>OCR 引擎</dt>
              <dd>
                {gpu.ocr_engine ?? "—"} / 实际设备：<strong>{gpu.ocr_engine_device ?? "—"}</strong>
              </dd>
              <dt>CUDA Provider</dt>
              <dd>
                {gpu.cuda_execution_provider_available ? "可用" : "不可用（未安装 onnxruntime-gpu）"}
              </dd>
              <dt>PyTorch CUDA</dt>
              <dd>{gpu.torch.cuda_available ? "可用" : "未安装或不可用"}</dd>
            </dl>
            <div className="review-note" style={{ marginTop: 12 }}>
              检测到 GPU ≠ GPU 推理。当前 OCR 实际使用{" "}
              <strong>{gpu.ocr_engine_device ?? "未知设备"}</strong>；医学影像推理需在 torch-worker
              中单独启用。
            </div>
          </div>
          <div className="panel">
            <div className="panel-title">
              <h3>服务健康</h3>
              <Link to="/system" className="muted" style={{ fontSize: 12 }}>
                详细信息
              </Link>
            </div>
            {Object.entries(stats.services).map(([name, status]) => {
              const optional = status.configured === false;
              const localMode =
                typeof status.detail === "string" && status.detail.includes("not required");
              const label = optional ? "未配置" : localMode ? "本地模式" : status.ok ? "正常" : "异常";
              const color = optional
                ? "#94a3b8"
                : localMode
                  ? "#0d9488"
                  : status.ok
                    ? "#10b981"
                    : "#ef4444";
              return (
                <div
                  key={name}
                  style={{ display: "flex", justifyContent: "space-between", padding: "6px 0" }}
                >
                  <span style={{ textTransform: "capitalize" }}>{name}</span>
                  <span>
                    <span className="status-dot" style={{ background: color }} />
                    {label}
                  </span>
                </div>
              );
            })}
          </div>
        </Col>
      </Row>

      <div className="panel" style={{ marginTop: 16 }}>
        <div className="panel-title">
          <h3>平台能力状态</h3>
          <Link to="/system" className="muted" style={{ fontSize: 12 }}>
            查看完整清单
          </Link>
        </div>
        {featuresQuery.isLoading ? (
          <span className="muted">加载能力清单…</span>
        ) : featuresQuery.isError ? (
          <Alert type="warning" showIcon message={getErrorMessage(featuresQuery.error)} />
        ) : (
          <Row gutter={[12, 12]}>
            {(featuresQuery.data ?? []).slice(0, 8).map((feature) => (
              <Col xs={24} md={12} xl={6} key={feature.key}>
                <div
                  style={{
                    border: "1px solid var(--line)",
                    borderRadius: 8,
                    padding: "10px 12px",
                    height: "100%",
                  }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                    <strong style={{ fontSize: 12 }}>{feature.name}</strong>
                    <FeatureStatusBadge status={feature.status} />
                  </div>
                  <p className="muted" style={{ fontSize: 11, lineHeight: 1.6, margin: "6px 0 0" }}>
                    {feature.detail}
                  </p>
                </div>
              </Col>
            ))}
          </Row>
        )}
      </div>
    </>
  );
}
