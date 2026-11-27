import { ReloadOutlined } from "@ant-design/icons";
import { useQuery } from "@tanstack/react-query";
import {
  Alert,
  Button,
  Card,
  Col,
  Collapse,
  Descriptions,
  Row,
  Space,
  Table,
  Tag,
} from "antd";
import type { ColumnsType } from "antd/es/table";
import { useEffect, useState } from "react";

import { getErrorMessage } from "@/api/client";
import { systemApi } from "@/api/endpoints";
import { ErrorBlock, LoadingBlock } from "@/components/Feedback";
import { PageHeader } from "@/components/PageHeader";
import { FeatureStatusBadge } from "@/components/StatusTag";
import type { FeatureStatus } from "@/types";

export function SystemPage() {
  const [readiness, setReadiness] = useState<Record<string, unknown> | null>(null);
  const infoQuery = useQuery({ queryKey: ["system-info"], queryFn: systemApi.info });

  useEffect(() => {
    let cancelled = false;
    fetch("/health/ready")
      .then((response) => response.json())
      .then((data) => {
        if (!cancelled) setReadiness(data);
      })
      .catch(() => {
        if (!cancelled) setReadiness({ ready: false, error: "无法访问健康检查接口" });
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (infoQuery.isLoading) return <LoadingBlock tip="读取系统状态…" />;
  if (infoQuery.isError) return <ErrorBlock message={getErrorMessage(infoQuery.error)} />;
  const info = infoQuery.data!;
  const gpu = info.gpu;

  const featureColumns: ColumnsType<FeatureStatus> = [
    { title: "能力", dataIndex: "name", width: 220 },
    {
      title: "状态",
      dataIndex: "status",
      width: 150,
      render: (value: FeatureStatus["status"]) => <FeatureStatusBadge status={value} />,
    },
    { title: "说明", dataIndex: "detail" },
    {
      title: "API",
      dataIndex: "endpoints",
      width: 260,
      render: (endpoints: string[]) =>
        endpoints.length ? (
          <Space direction="vertical" size={0}>
            {endpoints.map((endpoint) => (
              <span className="mono" key={endpoint}>
                {endpoint}
              </span>
            ))}
          </Space>
        ) : (
          <span className="muted">—</span>
        ),
    },
  ];

  return (
    <>
      <PageHeader
        title="系统状态"
        description="运行时版本、推理设备与模块完成度。状态由后端真实检测生成，不使用硬编码成功值。"
        actions={
          <Button
            icon={<ReloadOutlined />}
            onClick={() => void infoQuery.refetch()}
            loading={infoQuery.isFetching}
          >
            刷新
          </Button>
        }
      />

      <Row gutter={[16, 16]}>
        <Col xs={24} lg={12}>
          <Card size="small" title="运行时">
            <Descriptions size="small" column={1}>
              <Descriptions.Item label="应用版本">
                {info.app_name} v{info.version}
              </Descriptions.Item>
              <Descriptions.Item label="环境">{info.environment}</Descriptions.Item>
              <Descriptions.Item label="Python">{info.python_version}</Descriptions.Item>
              <Descriptions.Item label="平台">{info.platform}</Descriptions.Item>
              <Descriptions.Item label="数据库">{info.database}</Descriptions.Item>
              <Descriptions.Item label="文件存储">{info.storage_backend}</Descriptions.Item>
              <Descriptions.Item label="任务调度">{info.task_dispatcher}</Descriptions.Item>
              <Descriptions.Item label="健康检查">
                {readiness ? (
                  readiness.ready ? (
                    <Tag color="success">就绪</Tag>
                  ) : (
                    <Tag color="error">未就绪</Tag>
                  )
                ) : (
                  "检查中…"
                )}
              </Descriptions.Item>
            </Descriptions>
          </Card>
        </Col>
        <Col xs={24} lg={12}>
          <Card size="small" title="OCR 引擎">
            <Descriptions size="small" column={1}>
              <Descriptions.Item label="引擎">
                {info.ocr.engine} {info.ocr.version ?? ""}
              </Descriptions.Item>
              <Descriptions.Item label="可用">
                {info.ocr.available ? <Tag color="success">是</Tag> : <Tag color="error">否</Tag>}
              </Descriptions.Item>
              <Descriptions.Item label="实际设备">
                <strong>{info.ocr.device}</strong>
              </Descriptions.Item>
              <Descriptions.Item label="详情">
                <pre className="mono" style={{ margin: 0, whiteSpace: "pre-wrap" }}>
                  {JSON.stringify(info.ocr.details, null, 2)}
                </pre>
              </Descriptions.Item>
            </Descriptions>
            <Alert
              style={{ marginTop: 10 }}
              type={info.ocr.available ? "success" : "error"}
              showIcon
              message={
                info.ocr.available
                  ? "OCR 引擎已加载，可使用真实识别。"
                  : "OCR 引擎不可用，识别任务会明确失败而不是返回空结果。"
              }
            />
          </Card>
        </Col>
      </Row>

      <Card size="small" title="GPU 检测" style={{ marginTop: 16 }}>
        <Descriptions size="small" column={2}>
          <Descriptions.Item label="GPU">
            {gpu.gpus.length
              ? gpu.gpus
                  .map((item) => `${item.name} / ${item.memory_total_mb ?? "?"} MB / CC ${item.compute_capability}`)
                  .join("; ")
              : "未检测到 NVIDIA GPU"}
          </Descriptions.Item>
          <Descriptions.Item label="NVIDIA 驱动">{gpu.nvidia_driver_version ?? "—"}</Descriptions.Item>
          <Descriptions.Item label="驱动报告的 CUDA">
            {gpu.cuda_version_reported_by_driver ?? "—"}
          </Descriptions.Item>
          <Descriptions.Item label="onnxruntime">
            {gpu.onnxruntime.version ?? "未安装"} / {gpu.onnxruntime.available_providers.join(", ") || "—"}
          </Descriptions.Item>
          <Descriptions.Item label="CUDA Provider">
            {gpu.cuda_execution_provider_available ? "可用" : "不可用"}
          </Descriptions.Item>
          <Descriptions.Item label="PyTorch">
            {gpu.torch.installed
              ? `${gpu.torch.version} / CUDA ${gpu.torch.cuda_available ? "可用" : "不可用"}`
              : "未安装"}
          </Descriptions.Item>
          <Descriptions.Item label="OCR 推理设备">
            <strong>{gpu.ocr_engine_device ?? "—"}</strong>
          </Descriptions.Item>
          <Descriptions.Item label="影像推理设备">
            {gpu.actual_inference_devices.medical_imaging ?? "不可用"}
          </Descriptions.Item>
        </Descriptions>
        <ul className="muted" style={{ fontSize: 12, marginBottom: 0 }}>
          {gpu.notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      </Card>

      <Card size="small" title="模块完成度清单" style={{ marginTop: 16 }}>
        <Table<FeatureStatus>
          rowKey="key"
          size="small"
          pagination={false}
          columns={featureColumns}
          dataSource={info.features}
          scroll={{ x: 900 }}
        />
      </Card>

      <Collapse
        style={{ marginTop: 16 }}
        items={[
          {
            key: "raw",
            label: "系统信息原始 JSON（用于问题诊断）",
            children: (
              <pre style={{ fontSize: 11, maxHeight: 420, overflow: "auto" }}>
                {JSON.stringify(info, null, 2)}
              </pre>
            ),
          },
        ]}
      />
    </>
  );
}
