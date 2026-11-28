import {
  CloudUploadOutlined,
  ExperimentOutlined,
  EyeOutlined,
  LinkOutlined,
  ReloadOutlined,
} from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Alert,
  App,
  Button,
  Descriptions,
  Empty,
  Form,
  Input,
  Modal,
  Select,
  Space,
  Table,
  Tag,
  Tooltip,
  Upload,
} from "antd";
import type { ColumnsType } from "antd/es/table";
import { useState } from "react";

import { getErrorMessage } from "@/api/client";
import { imagingApi } from "@/api/endpoints";
import { ErrorBlock, LoadingBlock } from "@/components/Feedback";
import { PageHeader } from "@/components/PageHeader";
import { useBlobUrl } from "@/hooks/useBlobUrl";
import { useAuthStore } from "@/stores/auth";
import type {
  ImagingInstance,
  ImagingModel,
  ImagingSeries,
  ImagingStudy,
  ImagingStudyDetail,
} from "@/types";

export function ImagingWorkstationPage() {
  const { message } = App.useApp();
  const queryClient = useQueryClient();
  const user = useAuthStore((state) => state.user);
  const canWrite = user?.role === "admin" || user?.role === "researcher";
  const isAdmin = user?.role === "admin";
  const [studyId, setStudyId] = useState<string | null>(null);
  const [seriesId, setSeriesId] = useState<string | null>(null);
  const [instanceId, setInstanceId] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [modelOpen, setModelOpen] = useState(false);
  const [selectedModel, setSelectedModel] = useState<string | undefined>();
  const [form] = Form.useForm();

  const studiesQuery = useQuery({ queryKey: ["imaging-studies"], queryFn: imagingApi.studies });
  const studyQuery = useQuery({
    queryKey: ["imaging-study", studyId],
    queryFn: () => imagingApi.study(studyId!),
    enabled: !!studyId,
  });
  const instancesQuery = useQuery({
    queryKey: ["imaging-instances", seriesId],
    queryFn: () => imagingApi.instances(seriesId!),
    enabled: !!seriesId,
  });
  const orthancQuery = useQuery({
    queryKey: ["orthanc-status"],
    queryFn: imagingApi.orthancStatus,
  });
  const modelsQuery = useQuery({ queryKey: ["imaging-models"], queryFn: imagingApi.models });
  const inferenceQuery = useQuery({
    queryKey: ["imaging-inference"],
    queryFn: imagingApi.inferenceTasks,
  });
  const { url: previewUrl, error: previewError } = useBlobUrl(
    instanceId ? imagingApi.previewPath(instanceId) : null,
  );
  const study: ImagingStudyDetail | undefined = studyQuery.data;
  const series = study?.series.find((item) => item.id === seriesId) ?? null;
  const selectedInstance =
    instancesQuery.data?.find((item) => item.id === instanceId) ?? null;

  const uploadMutation = useMutation({
    mutationFn: (file: File) => imagingApi.upload(file),
    onSuccess: (result) => {
      message.success(
        result.created
          ? `DICOM 已匿名化入库：Study ${result.study.study_instance_uid.slice(0, 18)}…`
          : "该 SOP Instance 已存在，返回已有记录",
      );
      setStudyId(result.study.id);
      setSeriesId(result.series.id);
      setInstanceId(result.instance.id);
      void queryClient.invalidateQueries({ queryKey: ["imaging-studies"] });
    },
    onError: (error) => message.error(getErrorMessage(error)),
  });

  const registerModelMutation = useMutation({
    mutationFn: (values: Record<string, unknown>) => imagingApi.registerModel(values),
    onSuccess: () => {
      message.success("模型元数据已登记；权重仍不会被自动下载");
      setModelOpen(false);
      form.resetFields();
      void queryClient.invalidateQueries({ queryKey: ["imaging-models"] });
    },
    onError: (error) => message.error(getErrorMessage(error)),
  });

  const inferenceMutation = useMutation({
    mutationFn: () =>
      imagingApi.inference({
        series_id: seriesId!,
        model_id: selectedModel!,
      }),
    onSuccess: (task) => {
      message.success(`推理任务已创建：${task.status}`);
      void queryClient.invalidateQueries({ queryKey: ["imaging-inference"] });
    },
    onError: (error) => message.error(getErrorMessage(error)),
  });

  const studyColumns: ColumnsType<ImagingStudy> = [
    {
      title: "Study UID",
      dataIndex: "study_instance_uid",
      ellipsis: true,
      render: (value: string) => <span className="mono">{value}</span>,
    },
    { title: "日期", dataIndex: "study_date", width: 100 },
    { title: "模态", dataIndex: "modality", width: 70 },
    {
      title: "描述",
      dataIndex: "description",
      ellipsis: true,
      render: (value: string | null) => value ?? "—",
    },
  ];

  const seriesColumns: ColumnsType<ImagingSeries> = [
    { title: "#", dataIndex: "series_number", width: 50 },
    { title: "模态", dataIndex: "modality", width: 70 },
    { title: "部位", dataIndex: "body_part", width: 100 },
    { title: "描述", dataIndex: "description", ellipsis: true },
    {
      title: "实例",
      dataIndex: "instance_count",
      width: 70,
      render: (value: number) => <Tag>{value}</Tag>,
    },
  ];

  const instanceColumns: ColumnsType<ImagingInstance> = [
    {
      title: "Instance",
      dataIndex: "sop_instance_uid",
      ellipsis: true,
      render: (value: string) => <span className="mono">{value}</span>,
    },
    { title: "#", dataIndex: "instance_number", width: 50 },
    { title: "尺寸", key: "size", width: 100, render: (_, row) => `${row.rows ?? "?"}×${row.columns ?? "?"}` },
    {
      title: "",
      key: "preview",
      width: 90,
      render: (_, row) => (
        <Button size="small" icon={<EyeOutlined />} onClick={() => setInstanceId(row.id)}>
          预览
        </Button>
      ),
    },
  ];

  const modelColumns: ColumnsType<ImagingModel> = [
    { title: "模型", dataIndex: "name" },
    { title: "任务", dataIndex: "task_type" },
    { title: "框架", dataIndex: "framework" },
    { title: "版本", dataIndex: "version" },
    { title: "权重", key: "weights", render: (_, row) => String(row.model_metadata.weight_path ?? "未配置") },
    { title: "状态", dataIndex: "status", render: (value: string) => <Tag>{value}</Tag> },
  ];

  return (
    <>
      <PageHeader
        title="医学影像工作站"
        description="真实 DICOM 匿名化入库、Study/Series/Instance 管理、像素预览与可选 Orthanc/OHIF 入口。推理仅在有真实模型权重和适配器时可用。"
        actions={<Tag color="purple">Phase 5 MVP</Tag>}
      />

      <div className="panel" style={{ marginBottom: 16 }}>
        <div className="grid-2">
          <div>
            <div className="panel-title">
              <h3>上传 DICOM</h3>
              <Space>
                {orthancQuery.data?.configured ? (
                  <Tag color={orthancQuery.data.available ? "green" : "red"}>
                    Orthanc {orthancQuery.data.available ? "可用" : "不可用"}
                  </Tag>
                ) : (
                  <Tag>Orthanc 未配置</Tag>
                )}
                {study?.viewer_url ? (
                  <Tooltip title="OHIF 由 Orthanc 提供，可能需要 Orthanc 登录（本地默认 orthanc/orthanc）">
                    <Button
                      size="small"
                      icon={<LinkOutlined />}
                      href={study.viewer_url}
                      target="_blank"
                    >
                      OHIF 打开
                    </Button>
                  </Tooltip>
                ) : (
                  <Tag>OHIF 未配置</Tag>
                )}
              </Space>
            </div>
            <Upload.Dragger
              accept=".dcm,.dicom,application/dicom"
              multiple={false}
              showUploadList={false}
              disabled={!canWrite || uploading}
              beforeUpload={(file) => {
                setUploading(true);
                uploadMutation.mutate(file as File, {
                  onSettled: () => setUploading(false),
                });
                return Upload.LIST_IGNORE;
              }}
            >
              <p style={{ margin: 0 }}>
                <CloudUploadOutlined style={{ fontSize: 26, color: "var(--brand)" }} /> 选择 DICOM
                文件
              </p>
              <p className="upload-note" style={{ marginBottom: 0 }}>
                入库前替换患者/机构标识，保留 Study/Series/Instance UID；原文件不会写入磁盘明文。
              </p>
            </Upload.Dragger>
          </div>
          <div>
            <div className="panel-title">
              <h3>推理运行时</h3>
            </div>
            <p className="upload-note">
              影像推理需要模型权重与 torch-worker 适配器。系统不会在没有权重时生成分割结果；
              当前没有可用的真实分割模型。
            </p>
            <Button
              icon={<ExperimentOutlined />}
              disabled
              title="未注册可用模型权重与 torch-worker 适配器"
            >
              新建推理（当前不可用）
            </Button>
          </div>
        </div>
      </div>

      <div className="grid-2" style={{ marginBottom: 16 }}>
        <div className="panel">
          <div className="panel-title">
            <h3>Study 列表</h3>
            <Button
              size="small"
              icon={<ReloadOutlined />}
              onClick={() => void studiesQuery.refetch()}
            >
              刷新
            </Button>
          </div>
          {studiesQuery.isLoading ? (
            <LoadingBlock />
          ) : studiesQuery.isError ? (
            <ErrorBlock message={getErrorMessage(studiesQuery.error)} />
          ) : (
            <Table<ImagingStudy>
              rowKey="id"
              size="small"
              columns={studyColumns}
              dataSource={studiesQuery.data ?? []}
              pagination={{ pageSize: 8 }}
              locale={{ emptyText: "尚未上传 DICOM" }}
              onRow={(row) => ({
                onClick: () => {
                  setStudyId(row.id);
                  setSeriesId(null);
                  setInstanceId(null);
                },
                style: { cursor: "pointer", background: row.id === studyId ? "#f0fdfa" : undefined },
              })}
            />
          )}
        </div>
        <div className="panel">
          <div className="panel-title">
            <h3>Study 详情</h3>
            {study ? <Tag>{study.series.length} 个序列</Tag> : null}
          </div>
          {!studyId ? (
            <Empty description="选择左侧 Study 查看序列" />
          ) : studyQuery.isLoading ? (
            <LoadingBlock />
          ) : studyQuery.isError ? (
            <ErrorBlock message={getErrorMessage(studyQuery.error)} />
          ) : study ? (
            <>
              <Descriptions size="small" column={1}>
                <Descriptions.Item label="Study UID">
                  <span className="mono">{study.study_instance_uid}</span>
                </Descriptions.Item>
                <Descriptions.Item label="患者哈希">
                  <span className="mono">{study.patient_hash}</span>
                </Descriptions.Item>
                <Descriptions.Item label="描述">{study.description ?? "—"}</Descriptions.Item>
                <Descriptions.Item label="日期">{study.study_date ?? "—"}</Descriptions.Item>
              </Descriptions>
              <Table<ImagingSeries>
                rowKey="id"
                size="small"
                style={{ marginTop: 10 }}
                columns={seriesColumns}
                dataSource={study.series}
                pagination={false}
                onRow={(row) => ({
                  onClick: () => {
                    setSeriesId(row.id);
                    setInstanceId(null);
                  },
                  style: { cursor: "pointer", background: row.id === seriesId ? "#f0fdfa" : undefined },
                })}
              />
            </>
          ) : null}
        </div>
      </div>

      <div className="grid-2" style={{ marginBottom: 16 }}>
        <div className="panel">
          <div className="panel-title">
            <h3>序列实例</h3>
            {series ? <span className="mono">{series.series_instance_uid.slice(0, 28)}…</span> : null}
          </div>
          {!seriesId ? (
            <Empty description="请选择序列" />
          ) : instancesQuery.isLoading ? (
            <LoadingBlock />
          ) : instancesQuery.isError ? (
            <ErrorBlock message={getErrorMessage(instancesQuery.error)} />
          ) : (
            <Table<ImagingInstance>
              rowKey="id"
              size="small"
              columns={instanceColumns}
              dataSource={instancesQuery.data ?? []}
              pagination={{ pageSize: 8 }}
              onRow={(row) => ({ onClick: () => setInstanceId(row.id), style: { cursor: "pointer" } })}
            />
          )}
        </div>
        <div className="panel">
          <div className="panel-title">
            <h3>像素预览</h3>
            {selectedInstance ? (
              <Button
                size="small"
                onClick={() =>
                  void imagingApi
                    .downloadDicom(selectedInstance.id)
                    .then(() => message.success("已下载匿名化 DICOM"))
                    .catch((error) => message.error(getErrorMessage(error)))
                }
              >
                下载 DICOM
              </Button>
            ) : null}
          </div>
          {previewError ? (
            <Alert type="error" showIcon message={previewError} />
          ) : previewUrl ? (
            <img
              src={previewUrl}
              alt="DICOM preview"
              style={{ width: "100%", maxHeight: 420, objectFit: "contain", background: "#0f172a" }}
            />
          ) : (
            <Empty description="选择实例查看像素预览" />
          )}
          {selectedInstance ? (
            <Descriptions size="small" column={2} style={{ marginTop: 10 }}>
              <Descriptions.Item label="Rows">{selectedInstance.rows ?? "—"}</Descriptions.Item>
              <Descriptions.Item label="Columns">{selectedInstance.columns ?? "—"}</Descriptions.Item>
              <Descriptions.Item label="Photometric">
                {selectedInstance.photometric_interpretation ?? "—"}
              </Descriptions.Item>
              <Descriptions.Item label="匿名化">
                {selectedInstance.anonymized ? "是" : "否"}
              </Descriptions.Item>
            </Descriptions>
          ) : null}
        </div>
      </div>

      <div className="panel">
        <div className="panel-title">
          <h3>模型注册表</h3>
          <Space>
            {canWrite && seriesId ? (
              <>
                <Select
                  placeholder="选择已注册模型"
                  style={{ width: 220 }}
                  value={selectedModel}
                  onChange={setSelectedModel}
                  options={(modelsQuery.data ?? []).map((model) => ({
                    value: model.id,
                    label: `${model.name} · ${model.task_type}`,
                  }))}
                />
                <Button
                  type="primary"
                  icon={<ExperimentOutlined />}
                  disabled={!selectedModel}
                  loading={inferenceMutation.isPending}
                  onClick={() => inferenceMutation.mutate()}
                >
                  提交推理
                </Button>
              </>
            ) : null}
            {isAdmin ? (
              <Button onClick={() => setModelOpen(true)}>登记模型元数据</Button>
            ) : null}
          </Space>
        </div>
        <Table<ImagingModel>
          rowKey="id"
          size="small"
          columns={modelColumns}
          dataSource={modelsQuery.data ?? []}
          pagination={false}
          locale={{ emptyText: "没有注册模型。权重不会自动下载。" }}
        />
        {inferenceQuery.data?.length ? (
          <Alert
            style={{ marginTop: 12 }}
            type="warning"
            showIcon
            message={`推理任务 ${inferenceQuery.data.length} 个`}
            description="未实现通用 MONAI 适配器时任务会明确失败或被拒绝，不会生成空白掩膜。"
          />
        ) : null}
      </div>

      <Alert
        style={{ marginTop: 16 }}
        type="warning"
        showIcon
        message="研究用途与限制"
        description="DICOM 脱敏不是经过验证的 PS3.15 全量配置；OHIF 仅提供可配置启动链接，未在本环境部署验证；MONAI 推理无权重、无适配器，页面不会展示伪造分割结果。"
      />

      <Modal
        open={modelOpen}
        title="登记模型元数据"
        okText="登记"
        cancelText="取消"
        confirmLoading={registerModelMutation.isPending}
        onCancel={() => setModelOpen(false)}
        onOk={() => form.submit()}
      >
        <Form
          form={form}
          layout="vertical"
          onFinish={(values) => registerModelMutation.mutate(values)}
        >
          <Form.Item name="name" label="模型名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="task_type" label="任务类型" initialValue="segmentation">
            <Input />
          </Form.Item>
          <Form.Item name="framework" label="框架" initialValue="monai">
            <Input />
          </Form.Item>
          <Form.Item name="version" label="版本">
            <Input />
          </Form.Item>
          <Form.Item name="weight_path" label="权重路径（必须由用户放置）">
            <Input placeholder="models/weights/..." />
          </Form.Item>
          <Form.Item name="license" label="许可证">
            <Input />
          </Form.Item>
          <Form.Item name="description" label="说明">
            <Input.TextArea autoSize={{ minRows: 2 }} />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}
