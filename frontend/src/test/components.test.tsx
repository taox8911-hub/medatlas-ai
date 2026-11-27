import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { FeatureStatusBadge, StatusTag } from "@/components/StatusTag";
import { StatCard } from "@/components/StatCard";

describe("StatusTag", () => {
  it("renders a localized label for known statuses", () => {
    render(<StatusTag status="succeeded" />);
    expect(screen.getByText("已完成")).toBeInTheDocument();
  });

  it("falls back to the raw value for unknown statuses", () => {
    render(<StatusTag status="custom_state" />);
    expect(screen.getByText("custom_state")).toBeInTheDocument();
  });
});

describe("FeatureStatusBadge", () => {
  it("shows the honest partial status", () => {
    render(<FeatureStatusBadge status="partial" />);
    expect(screen.getByText("部分实现")).toBeInTheDocument();
  });

  it("shows interface-only features", () => {
    render(<FeatureStatusBadge status="interface_only" />);
    expect(screen.getByText("接口/契约")).toBeInTheDocument();
  });
});

describe("StatCard", () => {
  it("renders label, value and hint", () => {
    render(<StatCard label="文档总数" value={12} hint="完成 10" />);
    expect(screen.getByText("文档总数")).toBeInTheDocument();
    expect(screen.getByText("12")).toBeInTheDocument();
    expect(screen.getByText("完成 10")).toBeInTheDocument();
  });
});
