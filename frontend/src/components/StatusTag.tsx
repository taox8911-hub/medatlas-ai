import { Tag } from "antd";

import type { FeatureStatusValue } from "@/types";

const STATUS_MAP: Record<string, { color: string; label: string }> = {
  uploaded: { color: "default", label: "已上传" },
  queued: { color: "gold", label: "排队中" },
  running: { color: "processing", label: "识别中" },
  processing: { color: "processing", label: "处理中" },
  succeeded: { color: "success", label: "已完成" },
  completed: { color: "success", label: "已完成" },
  failed: { color: "error", label: "失败" },
  cancelled: { color: "default", label: "已取消" },
  pending: { color: "gold", label: "待复核" },
  in_review: { color: "blue", label: "复核中" },
  approved: { color: "success", label: "已通过" },
  rejected: { color: "error", label: "已驳回" },
  admin: { color: "geekblue", label: "管理员" },
  researcher: { color: "cyan", label: "研究员" },
  reviewer: { color: "purple", label: "复核员" },
  viewer: { color: "default", label: "查看者" },
};

export function StatusTag({ status }: { status: string }) {
  const meta = STATUS_MAP[status] ?? { color: "default", label: status };
  return <Tag color={meta.color}>{meta.label}</Tag>;
}

const FEATURE_STATUS_MAP: Record<
  FeatureStatusValue,
  { color: string; background: string; label: string }
> = {
  implemented_tested: { color: "#059669", background: "#ecfdf5", label: "已实现并通过测试" },
  implemented_untested: { color: "#0369a1", background: "#e0f2fe", label: "已实现未验证" },
  partial: { color: "#b45309", background: "#fffbeb", label: "部分实现" },
  interface_only: { color: "#7c3aed", background: "#f5f3ff", label: "接口/契约" },
  not_implemented: { color: "#64748b", background: "#f1f5f9", label: "尚未实现" },
  blocked: { color: "#b91c1c", background: "#fef2f2", label: "受阻" },
};

export function FeatureStatusBadge({ status }: { status: FeatureStatusValue }) {
  const meta = FEATURE_STATUS_MAP[status];
  return (
    <span
      className="feature-status"
      style={{ color: meta.color, background: meta.background }}
    >
      <span className="status-dot" style={{ background: meta.color }} />
      {meta.label}
    </span>
  );
}
