import { ExperimentOutlined } from "@ant-design/icons";
import { Alert, Button, Card, Col, Row, Steps, Table, Tag } from "antd";
import type { ColumnsType } from "antd/es/table";
import { Link } from "react-router-dom";

import { PageHeader } from "@/components/PageHeader";

export interface ModuleCapability {
  key: string;
  name: string;
  status: "已实现并测试" | "部分实现" | "接口契约" | "尚未实现";
  detail: string;
}

interface PlannedModulePageProps {
  title: string;
  description: string;
  statusLabel: string;
  implemented: ModuleCapability[];
  pending: ModuleCapability[];
  plannedSteps: Array<{ title: string; description: string }>;
  note: string;
  documentSearchHint?: string;
}

const statusColor: Record<ModuleCapability["status"], string> = {
  "已实现并测试": "green",
  "部分实现": "orange",
  "接口契约": "purple",
  尚未实现: "default",
};

export function PlannedModulePage({
  title,
  description,
  statusLabel,
  implemented,
  pending,
  plannedSteps,
  note,
  documentSearchHint,
}: PlannedModulePageProps) {
  const columns: ColumnsType<ModuleCapability> = [
    { title: "能力", dataIndex: "name", width: 240 },
    {
      title: "状态",
      dataIndex: "status",
      width: 130,
      render: (value: ModuleCapability["status"]) => <Tag color={statusColor[value]}>{value}</Tag>,
    },
    { title: "说明", dataIndex: "detail" },
  ];

  return (
    <>
      <PageHeader
        title={title}
        description={description}
        actions={<Tag color="purple">{statusLabel}</Tag>}
      />

      <Alert
        type="warning"
        showIcon
        style={{ marginBottom: 16 }}
        message="本模块的端到端图像分析尚未完成"
        description={note}
      />

      <Row gutter={[16, 16]}>
        <Col xs={24} xl={10}>
          <Card size="small" title="已建立的算法 / 接口能力">
            <Table<ModuleCapability>
              rowKey="key"
              size="small"
              pagination={false}
              columns={columns}
              dataSource={implemented}
            />
          </Card>
        </Col>
        <Col xs={24} xl={14}>
          <Card size="small" title="尚未实现的能力">
            <Table<ModuleCapability>
              rowKey="key"
              size="small"
              pagination={false}
              columns={columns}
              dataSource={pending}
            />
          </Card>
        </Col>
      </Row>

      <Card size="small" title="计划中的处理流程" style={{ marginTop: 16 }}>
        <Steps
          direction="vertical"
          size="small"
          current={-1}
          items={plannedSteps.map((step) => ({
            title: step.title,
            description: step.description,
          }))}
        />
      </Card>

      <Card size="small" title="当前可以做什么" style={{ marginTop: 16 }}>
        <p className="muted" style={{ fontSize: 13, lineHeight: 1.8 }}>
          {documentSearchHint ??
            "该模块的原始图像仍可作为普通文档上传并执行 OCR；但这不等于完成了该模块的专业分析。"}
        </p>
        <Button type="primary" icon={<ExperimentOutlined />} href="/documents">
          前往文档工作站
        </Button>
        <Link to="/system" style={{ marginLeft: 12, fontSize: 13 }}>
          查看模块完成度清单
        </Link>
      </Card>
    </>
  );
}
