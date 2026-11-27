import { beforeEach, describe, expect, it } from "vitest";

import { useAuthStore } from "@/stores/auth";

const user = {
  id: "u1",
  username: "reviewer",
  email: null,
  full_name: "Reviewer",
  role: "reviewer" as const,
  is_active: true,
  last_login_at: null,
  created_at: "2026-01-01T00:00:00Z",
};

describe("auth store", () => {
  beforeEach(() => {
    useAuthStore.getState().clear();
  });

  it("stores a session and evaluates roles", () => {
    useAuthStore.getState().setSession("token-1", user);
    expect(useAuthStore.getState().token).toBe("token-1");
    expect(useAuthStore.getState().hasRole("reviewer", "admin")).toBe(true);
    expect(useAuthStore.getState().hasRole("admin")).toBe(false);
  });

  it("clears the session", () => {
    useAuthStore.getState().setSession("token-1", user);
    useAuthStore.getState().clear();
    expect(useAuthStore.getState().token).toBeNull();
    expect(useAuthStore.getState().user).toBeNull();
  });
});
