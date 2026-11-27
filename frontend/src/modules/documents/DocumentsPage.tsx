import {
  CloudUploadOutlined,
  DeleteOutlined,
  ExportOutlined,
  FileTextOutlined,
  PlayCircleOutlined,
  ReloadOutlined,
} from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  App,
  Button,
  Checkbox,
  Popconfirm,
  Select,
  Space,
  Table,
  Tag,
  Tooltip,
  Upload,
} from "antd";
import type { ColumnsType } from "antd/es/table";
import dayjs from "dayjs";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { downloadDocument, getErrorMessage } from "@/api/client";
import { documentApi } from "@/api/endpoints";
import { ErrorBlock, LoadingBlock } from "@/components/Feedback";
import { PageHeader } from "@/components/PageHeader";
import { StatusTag } from "@/components/StatusTag";
import { useAuthStore } from "@/stores/auth";
import type { DocumentRecord } from "@/types";

const ACCEPT = ".png,.jpg,.jpeg,.tif,.tiff,.bmp,.pdf";

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(2)} MB`;
}

export function DocumentsPage() {
  const { message } = App.useApp();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const user = useAuthStore((state) => state.user);
  const canWrite = user?.role === "admin" || user?.role === "researcher";
  const isAdmin = user?.role === "admin";
  const [statusFilter, setStatusFilter] = useState<string | undefined>();
  const [autoOcr, setAutoOcr] = useState(true);
  const [uploading, setUploading] = useState(false);

  const documentsQuery = useQuery({
    queryKey: ["documents", statusFilter],
    queryFn: () => documentApi.list({ status: statusFilter, limit: 100 }),
    refetchInterval: (query) => {
      const rows = query.state.data as DocumentRecord[] | undefined;
      return rows?.some((row) => row.status === "processing") ? 4000 : false;
    },
  });

  const ocrMutation = useMutation({
    mutationFn: (id: string) => documentApi.startOcr(id),
    onSuccess: () => {
      message.success("OCR 任务已提交，正在后台识别");
      void queryClient.invalidateQueries({ queryKey: ["documents"] });
    },
    onError: (error) => message.error(getErrorMessage(error)),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => documentApi.remove(id),
    onSuccess: () => {
      message.success("文档已删除");
      void queryClient.invalidateQueries({ queryKey: ["documents"] });
    },
    onError: (error) => message.error(getErrorMessage(error)),
  });

  const handleUpload = async (file: File) => {
    if (file.size > 50 * 1024 * 1024) {
      message.error("文件超过 50 MB 上传限制");
      return;
    }
    setUploading(true);
    try {
      const document = await documentApi.upload(file);
      message.success(`已上传「${document.original_filename}」，共 ${document.page_count} 页`);
      void queryClient.invalidateQueries({ queryKey: ["documents"] });
      if (autoOcr) {
        try {
          await documentApi.startOcr(document.id);
          message.info("已自动提交 OCR 识别任务");
          navigate(`/documents/${document.id}`);
        } catch (error) {
          message.warning(`文档已上传，但 OCR 未能提交：${getErrorMessage(error)}`);
        }
      }
    } catch (error) {
      message.error(getErrorMessage(error));
    } finally {
      setUploading(false);
    }
  };

  const columns: ColumnsType<DocumentRecord> = [
    {
      title: "文件",
      dataIndex: "original_filename",
      key: "filename",
      render: (value: string, record) => (
        <Space>
          <FileTextOutlined style={{ color: "#0d9488" }} />
          <Link to={`/documents/${record.id}`} style={{ fontWeight: 550 }}>
            {value}
          </Link>
        </Space>
      ),
    },
    {
      title: "类型",
      dataIndex: "document_type",
      width: 110,
      render: (value: string) => <Tag>{value}</Tag>,
    },
    {
      title: "页数",
      dataIndex: "page_count",
      width: 70,
      align: "center",
    },
    {
      title: "大小",
      dataIndex: "size_bytes",
      width: 95,
      render: (value: number) => <span className="muted">{formatBytes(value)}</span>,
    },
    {
      title: "状态",
      dataIndex: "status",
      width: 100,
      render: (value: string, record) => (
        <Tooltip title={record.error_message ?? undefined}>
          <span>
            <StatusTag status={value} />
          </span>
        </Tooltip>
      ),
    },
    {
      title: "上传时间",
      dataIndex: "created_at",
      width: 165,
      render: (value: string) => (
        <span className="muted mono">{dayjs(value).format("YYYY-MM-DD HH:mm")}</span>
      ),
    },
    {
      title: "操作",
      key: "actions",
      width: 260,
      render: (_, record) => (
        <Space size={4} wrap>
          <Button size="small" onClick={() => navigate(`/documents/${record.id}`)}>
            打开
          </Button>
          {canWrite && record.status !== "processing" ? (
            <Button
              size="small"
              icon={<PlayCircleOutlined />}
              loading={ocrMutation.isPending && ocrMutation.variables === record.id}
              onClick={() => ocrMutation.mutate(record.id)}
            >
              {record.status === "completed" ? "重新识别" : "识别"}
            </Button>
          ) : null}
          {record.status === "completed" ? (
            <>
              <Button
                size="small"
                icon={<ExportOutlined />}
                onClick={() =>
                  void downloadDocument(record.id, "json", record.original_filename.split(".")[0])
                }
              >
                JSON
              </Button>
              <Button
                size="small"
                onClick={() =>
                  void downloadDocument(record.id, "csv", record.original_filename.split(".")[0])
                }
              >
                CSV
              </Button>
            </>
          ) : null}
          {isAdmin ? (
            <Popconfirm
              title="删除文档？"
              description="将同时删除页面图像、OCR 结果与复核记录，且不可恢复。"
              okText="删除"
              okButtonProps={{ danger: true }}
              cancelText="取消"
              onConfirm={() => deleteMutation.mutate(record.id)}
            >
              <Button size="small" danger icon={<DeleteOutlined />} />
            </Popconfirm>
          ) : null}
        </Space>
      ),
    },
  ];

  return (
    <>
      <PageHeader
        title="文档工作站"
        description="上传 PDF、扫描件或图片，执行真实 OCR，逐页查看识别框与置信度，并进入人工复核。"
        actions={
          <Space>
            <Select
              allowClear
              placeholder="全部状态"
              style={{ width: 130 }}
              value={statusFilter}
              onChange={setStatusFilter}
              options={[
                { value: "uploaded", label: "已上传" },
                { value: "processing", label: "处理中" },
                { value: "completed", label: "已完成" },
                { value: "failed", label: "失败" },
              ]}
            />
            <Button
              icon={<ReloadOutlined />}
              onClick={() => void documentsQuery.refetch()}
              loading={documentsQuery.isFetching}
            >
              刷新
            </Button>
          </Space>
        }
      />

      {canWrite ? (
        <div className="panel" style={{ marginBottom: 16 }}>
          <div className="panel-title">
            <h3>上传医疗文档</h3>
            <Checkbox checked={autoOcr} onChange={(event) => setAutoOcr(event.target.checked)}>
              上传后自动开始识别
            </Checkbox>
          </div>
          <Upload.Dragger
            accept={ACCEPT}
            multiple={false}
            showUploadList={false}
            disabled={uploading}
            beforeUpload={(file) => {
              void handleUpload(file as File);
              return Upload.LIST_IGNORE;
            }}
          >
            <p style={{ margin: "8px 0 4px" }}>
              <CloudUploadOutlined style={{ fontSize: 30, color: "var(--brand)" }} />
            </p>
            <p style={{ margin: "4px 0" }}>点击或拖拽文件到此区域</p>
            <p className="upload-note">
              PDF（支持多页与文本层）、PNG/JPG/JPEG/TIFF/BMP，单文件最大 50 MB。
              文件会校验真实内容类型与 SHA-256。
            </p>
          </Upload.Dragger>
        </div>
      ) : null}

      <div className="panel">
        {documentsQuery.isLoading ? (
          <LoadingBlock />
        ) : documentsQuery.isError ? (
          <ErrorBlock message={getErrorMessage(documentsQuery.error)} />
        ) : (
          <Table<DocumentRecord>
            rowKey="id"
            size="middle"
            columns={columns}
            dataSource={documentsQuery.data ?? []}
            pagination={{ pageSize: 15, showSizeChanger: false }}
            locale={{ emptyText: "暂无文档。上传一份文件开始识别。" }}
            scroll={{ x: 960 }}
          />
        )}
      </div>
    </>
  );
}
