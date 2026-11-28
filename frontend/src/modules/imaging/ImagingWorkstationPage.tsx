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
  InferenceTask,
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
  const [overlayTaskId, setOverlayTaskId] = useState<string | null>(null);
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
    refetchInterval: (query) =>
      (query.state.data ?? []).some((task) => task.status === "queued" || task.status === "running")
        ? 3000
        : false,
  });
  const { url: previewUrl, error: previewError } = useBlobUrl(
    instanceId ? imagingApi.previewPath(instanceId) : null,
  );
  const { url: overlayUrl, error: overlayError } = useBlobUrl(
    overlayTaskId ? imagingApi.inferenceOverlayPath(overlayTaskId) : null,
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
    {
      title: "适配器",
      key: "adapter",
      render: (_, row) => String(row.model_metadata.adapter ?? "未声明"),
    },
    { title: "权重", key: "weights", render: (_, row) => String(row.model_metadata.weight_path ?? "未配置") },
    { title: "状态", dataIndex: "status", render: (value: string) => <Tag>{value}</Tag> },
  ];

  const inferenceColumns: ColumnsType<InferenceTask> = [
    {
      title: "状态",
      dataIndex: "status",
      width: 100,
      render: (value: string) => (
        <Tag color={value === "succeeded" ? "green" : value === "failed" ? "red" : "blue"}>
          {value}
        </Tag>
      ),
    },
    {
      title: "模型",
      key: "model",
      render: (_, row) => modelsQuery.data?.find((item) => item.id === row.model_id)?.name ?? row.model_id,
    },
    {
      title: "结果",
      key: "result",
      render: (_, row) => {
        if (row.error_message) {
          return <Tooltip title={row.error_message}><span style={{ color: "#b91c1c" }}>失败</span></Tooltip>;
        }
        if (!row.result) return "—";
        const slices = row.result.slices;
        const positive = row.result.positive_fraction;
        return `${String(slices ?? "?")} 层 · 阳性 ${typeof positive === "number" ? (positive * 100).toFixed(3) : "?"}%`;
      },
    },
    { title: "创建时间", dataIndex: "created_at", width: 180 },
    {
      title: "操作",
      key: "actions",
      width: 210,
      render: (_, row) =>
        row.status === "succeeded" && row.result ? (
          <Space>
            <Button size="small" icon={<EyeOutlined />} onClick={() => setOverlayTaskId(row.id)}>
              叠加图
            </Button>
            <Button
              size="small"
              onClick={() =>
                void imagingApi
                  .downloadInferenceMask(row.id)
                  .then(() => message.success("已下载掩膜 NPZ"))
                  .catch((error) => message.error(getErrorMessage(error)))
              }
            >
              掩膜
            </Button>
          </Space>
        ) : (
          "—"
        ),
    },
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
              影像推理使用 TorchScript 分割模型：权重必须由你放置到服务器路径，适配器与输入尺寸在模型
              元数据中声明。系统不会自动下载权重，也不会在缺少权重时生成空白掩膜。输出仅用于研究，
              不是诊断结论。
            </p>
            <Button icon={<ExperimentOutlined />} href="#imaging-inference-panel">
              查看推理任务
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
        {inferenceQuery.data ? (
          <div id="imaging-inference-panel" style={{ marginTop: 16 }}>
            <div className="panel-title">
              <h3>推理任务</h3>
              <Button size="small" icon={<ReloadOutlined />} onClick={() => void inferenceQuery.refetch()}>
                刷新
              </Button>
            </div>
            <Table<InferenceTask>
              rowKey="id"
              size="small"
              columns={inferenceColumns}
              dataSource={inferenceQuery.data}
              pagination={{ pageSize: 5 }}
              locale={{ emptyText: "没有推理任务" }}
            />
          </div>
        ) : null}
      </div>

      {overlayTaskId ? (
        <div className="panel" style={{ marginTop: 16 }}>
          <div className="panel-title">
            <h3>分割叠加图</h3>
            <Button size="small" onClick={() => setOverlayTaskId(null)}>
              关闭
            </Button>
          </div>
          {overlayError ? (
            <Alert type="error" showIcon message={overlayError} />
          ) : overlayUrl ? (
            <img
              src={overlayUrl}
              alt="Segmentation overlay"
              style={{ width: "100%", maxHeight: 480, objectFit: "contain", background: "#0f172a" }}
            />
          ) : (
            <LoadingBlock />
          )}
          <Alert
            style={{ marginTop: 10 }}
            type="info"
            showIcon
            message="这是模型在单层中间切片上的红色叠加，不是临床诊断。完整掩膜请下载 NPZ。"
          />
        </div>
      ) : null}

      <Alert
        style={{ marginTop: 16 }}
        type="warning"
        showIcon
        message="研究用途与限制"
        description="DICOM 脱敏不是经过验证的 PS3.15 全量配置；OHIF 由 Orthanc 提供并共享登录；仓库不附带临床模型权重。页面上的推理只使用你自行提供的 TorchScript 权重，输出未经临床验证。"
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
          onFinish={(values) => {
            const size = String(values.input_size_text ?? "256,256")
              .split(",")
              .map((part) => Number(part.trim()));
            if (size.length !== 2 || size.some((value) => !Number.isFinite(value) || value <= 0)) {
              message.error("输入尺寸必须是两个正整数，例如 256,256");
              return;
            }
            registerModelMutation.mutate({
              ...values,
              input_size_text: undefined,
              metadata: {
                ...(values.metadata ?? {}),
                input_size: size,
                threshold: Number(values.metadata?.threshold ?? 0.5),
              },
            });
          }}
        >
          <Form.Item name="name" label="模型名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="task_type" label="任务类型" initialValue="segmentation">
            <Input />
          </Form.Item>
          <Form.Item name="framework" label="框架" initialValue="torchscript">
            <Input />
          </Form.Item>
          <Form.Item name="version" label="版本">
            <Input />
          </Form.Item>
          <Form.Item
            name={["metadata", "adapter"]}
            label="适配器"
            initialValue="torchscript_2d"
            rules={[{ required: true }]}
          >
            <Input placeholder="torchscript_2d" />
          </Form.Item>
          <Form.Item name="input_size_text" label="输入尺寸（宽,高）" initialValue="256,256">
            <Input placeholder="256,256" />
          </Form.Item>
          <Form.Item name={["metadata", "threshold"]} label="阈值" initialValue={0.5}>
            <Input type="number" step={0.05} min={0.01} max={0.99} />
          </Form.Item>
          <Form.Item
            name={["metadata", "apply_sigmoid"]}
            label="输出处理"
            initialValue
            tooltip="模型输出 logits 时保持开启；模型已输出概率时关闭，避免重复 sigmoid。"
          >
            <Select
              options={[
                { value: true, label: "对输出应用 sigmoid（logits）" },
                { value: false, label: "输出已是概率（不转换）" },
              ]}
            />
          </Form.Item>
          <Form.Item
            name="weight_path"
            label="权重路径（绝对路径；Docker 中为 /app/models/weights/...）"
          >
            <Input placeholder="/app/models/weights/model.pt" />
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
