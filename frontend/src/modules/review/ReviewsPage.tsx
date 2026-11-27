import { CheckCircleOutlined, CloseCircleOutlined, FileSearchOutlined } from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { App, Button, Input, Modal, Select, Space, Table, Tag } from "antd";
import type { ColumnsType } from "antd/es/table";
import dayjs from "dayjs";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { getErrorMessage } from "@/api/client";
import { reviewApi } from "@/api/endpoints";
import { ErrorBlock, LoadingBlock } from "@/components/Feedback";
import { PageHeader } from "@/components/PageHeader";
import { StatusTag } from "@/components/StatusTag";
import { useAuthStore } from "@/stores/auth";
import type { Review } from "@/types";

export function ReviewsPage() {
  const { message } = App.useApp();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const user = useAuthStore((state) => state.user);
  const canReview = user?.role === "admin" || user?.role === "reviewer";
  const [statusFilter, setStatusFilter] = useState<string | undefined>();
  const [decisionState, setDecisionState] = useState<{ review: Review; kind: "approve" | "reject" } | null>(
    null,
  );
  const [note, setNote] = useState("");

  const reviewsQuery = useQuery({
    queryKey: ["reviews", statusFilter],
    queryFn: () => reviewApi.list({ status: statusFilter }),
    refetchInterval: 20_000,
  });

  const decideMutation = useMutation({
    mutationFn: (payload: { review: Review; kind: "approve" | "reject"; note: string }) =>
      reviewApi.decide(payload.review.id, payload.kind, payload.note || undefined),
    onSuccess: (updated) => {
      message.success(updated.status === "approved" ? "复核已通过" : "复核已驳回");
      setDecisionState(null);
      setNote("");
      void queryClient.invalidateQueries({ queryKey: ["reviews"] });
    },
    onError: (error) => message.error(getErrorMessage(error)),
  });

  const columns: ColumnsType<Review> = [
    {
      title: "文档",
      key: "document",
      render: (_, record) => (
        <Space>
          <FileSearchOutlined style={{ color: "#0d9488" }} />
          <Link to={`/documents/${record.document_id}`}>
            {record.document?.original_filename ?? record.document_id}
          </Link>
        </Space>
      ),
    },
    {
      title: "页数",
      key: "pages",
      width: 70,
      render: (_, record) => record.document?.page_count ?? "—",
    },
    {
      title: "状态",
      dataIndex: "status",
      width: 100,
      render: (value: string) => <StatusTag status={value} />,
    },
    {
      title: "修订数",
      key: "revisions",
      width: 80,
      render: (_, record) => <Tag>{record.revisions.length}</Tag>,
    },
    {
      title: "创建时间",
      dataIndex: "created_at",
      width: 165,
      render: (value: string) => (
        <span className="mono muted">{dayjs(value).format("YYYY-MM-DD HH:mm")}</span>
      ),
    },
    {
      title: "操作",
      key: "actions",
      width: 250,
      render: (_, record) => (
        <Space wrap>
          <Button size="small" onClick={() => navigate(`/documents/${record.document_id}`)}>
            打开复核
          </Button>
          {canReview && (record.status === "pending" || record.status === "in_review") ? (
            <>
              <Button
                size="small"
                type="primary"
                ghost
                icon={<CheckCircleOutlined />}
                onClick={() => {
                  setDecisionState({ review: record, kind: "approve" });
                  setNote("");
                }}
              >
                通过
              </Button>
              <Button
                size="small"
                danger
                icon={<CloseCircleOutlined />}
                onClick={() => {
                  setDecisionState({ review: record, kind: "reject" });
                  setNote("");
                }}
              >
                驳回
              </Button>
            </>
          ) : null}
        </Space>
      ),
    },
  ];

  return (
    <>
      <PageHeader
        title="复核工作站"
        description="OCR 成功后自动创建复核任务。修订只追加记录，不覆盖原始识别结果；审核决定写入审计日志。"
        actions={
          <Space>
            <Select
              allowClear
              placeholder="全部状态"
              style={{ width: 140 }}
              value={statusFilter}
              onChange={setStatusFilter}
              options={[
                { value: "pending", label: "待复核" },
                { value: "in_review", label: "复核中" },
                { value: "approved", label: "已通过" },
                { value: "rejected", label: "已驳回" },
              ]}
            />
            <Button onClick={() => void reviewsQuery.refetch()} loading={reviewsQuery.isFetching}>
              刷新
            </Button>
          </Space>
        }
      />
      <div className="panel">
        {reviewsQuery.isLoading ? (
          <LoadingBlock />
        ) : reviewsQuery.isError ? (
          <ErrorBlock message={getErrorMessage(reviewsQuery.error)} />
        ) : (
          <Table<Review>
            rowKey="id"
            size="middle"
            columns={columns}
            dataSource={reviewsQuery.data ?? []}
            pagination={{ pageSize: 15, showSizeChanger: false }}
            locale={{ emptyText: "暂无复核任务。上传文档并完成 OCR 后会自动创建。" }}
            scroll={{ x: 900 }}
          />
        )}
      </div>

      <Modal
        open={decisionState !== null}
        title={decisionState?.kind === "approve" ? "通过复核" : "驳回复核"}
        okText={decisionState?.kind === "approve" ? "确认通过" : "确认驳回"}
        okButtonProps={{ danger: decisionState?.kind === "reject" }}
        confirmLoading={decideMutation.isPending}
        onCancel={() => setDecisionState(null)}
        onOk={() => {
          if (decisionState) {
            decideMutation.mutate({
              review: decisionState.review,
              kind: decisionState.kind,
              note: note.trim(),
            });
          }
        }}
      >
        <p className="muted" style={{ fontSize: 12 }}>
          文档：{decisionState?.review.document?.original_filename ?? decisionState?.review.document_id}
        </p>
        <Input.TextArea
          value={note}
          onChange={(event) => setNote(event.target.value)}
          placeholder="复核备注（可选）"
          autoSize={{ minRows: 3 }}
        />
      </Modal>
    </>
  );
}
