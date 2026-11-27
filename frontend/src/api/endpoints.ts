import { apiClient } from "@/api/client";
import type {
  DashboardStats,
  DocumentDetail,
  DocumentRecord,
  FeatureStatus,
  LoginResponse,
  Patient,
  Review,
  Revision,
  SystemInfo,
  TaskDetail,
  TaskSummary,
} from "@/types";

export const authApi = {
  login: async (username: string, password: string) => {
    const { data } = await apiClient.post<LoginResponse>("/auth/login", { username, password });
    return data;
  },
  logout: async () => {
    await apiClient.post("/auth/logout");
  },
  me: async () => {
    const { data } = await apiClient.get<LoginResponse["user"]>("/auth/me");
    return data;
  },
};

export const documentApi = {
  list: async (params?: { status?: string; offset?: number; limit?: number }) => {
    const { data } = await apiClient.get<DocumentRecord[]>("/documents", { params });
    return data;
  },
  get: async (id: string) => {
    const { data } = await apiClient.get<DocumentDetail>(`/documents/${id}`);
    return data;
  },
  upload: async (file: File, extra?: { patient_id?: string; encounter_id?: string }) => {
    const form = new FormData();
    form.append("file", file);
    if (extra?.patient_id) form.append("patient_id", extra.patient_id);
    if (extra?.encounter_id) form.append("encounter_id", extra.encounter_id);
    const { data } = await apiClient.post<DocumentRecord>("/documents", form, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return data;
  },
  startOcr: async (id: string, options?: { engine?: string; min_text_chars?: number }) => {
    const { data } = await apiClient.post<TaskSummary>(`/documents/${id}/ocr`, {
      engine: options?.engine ?? "auto",
      ...(options?.min_text_chars !== undefined
        ? { min_text_chars: options.min_text_chars }
        : {}),
    });
    return data;
  },
  remove: async (id: string) => {
    await apiClient.delete(`/documents/${id}`);
  },
  pageImageUrl: (id: string, page: number) => `/documents/${id}/pages/${page}/image`,
};

export const taskApi = {
  get: async (id: string) => {
    const { data } = await apiClient.get<TaskDetail>(`/tasks/${id}`);
    return data;
  },
  list: async (params?: { status?: string; document_id?: string }) => {
    const { data } = await apiClient.get<TaskSummary[]>("/tasks", { params });
    return data;
  },
};

export const reviewApi = {
  list: async (params?: { status?: string }) => {
    const { data } = await apiClient.get<Review[]>("/reviews", { params });
    return data;
  },
  get: async (id: string) => {
    const { data } = await apiClient.get<Review>(`/reviews/${id}`);
    return data;
  },
  addRevision: async (
    reviewId: string,
    payload: {
      result_id: string;
      page_number: number;
      block_id: string;
      field_path?: string;
      original_value?: string | null;
      revised_value: string;
      reason?: string | null;
    },
  ) => {
    const { data } = await apiClient.post<Revision>(`/reviews/${reviewId}/revisions`, payload);
    return data;
  },
  decide: async (reviewId: string, decision: "approve" | "reject", note?: string) => {
    const { data } = await apiClient.post<Review>(`/reviews/${reviewId}/${decision}`, { note });
    return data;
  },
};

export const patientApi = {
  list: async () => {
    const { data } = await apiClient.get<Patient[]>("/patients");
    return data;
  },
  create: async (payload: {
    patient_code: string;
    name?: string;
    gender?: string;
    birth_date?: string | null;
    note?: string;
  }) => {
    const { data } = await apiClient.post<Patient>("/patients", payload);
    return data;
  },
};

export const dashboardApi = {
  stats: async () => {
    const { data } = await apiClient.get<DashboardStats>("/dashboard/stats");
    return data;
  },
};

export const systemApi = {
  info: async () => {
    const { data } = await apiClient.get<SystemInfo>("/system/info");
    return data;
  },
  features: async () => {
    const { data } = await apiClient.get<FeatureStatus[]>("/system/features");
    return data;
  },
};
