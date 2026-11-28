import { apiClient } from "@/api/client";
import type {
  DashboardStats,
  DocumentDetail,
  DocumentRecord,
  ECGRecordDetail,
  ECGRecordSummary,
  FeatureStatus,
  LoginResponse,
  Patient,
  Review,
  Revision,
  SystemInfo,
  TaskDetail,
  TaskSummary,
  TemperatureRecordDetail,
  TemperatureRecordSummary,
  ImagingStudy,
  ImagingStudyDetail,
  ImagingInstance,
  ImagingUploadResult,
  OrthancStatus,
  ImagingModel,
  InferenceTask,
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

export const ecgApi = {
  start: async (
    documentId: string,
    payload: {
      page_number: number;
      paper_speed_mm_s?: number;
      gain_mm_mv?: number;
      small_grid_px?: number;
      allow_uncorrected?: boolean;
    },
  ) => {
    const { data } = await apiClient.post<ECGRecordSummary>(
      `/documents/${documentId}/ecg`,
      payload,
    );
    return data;
  },
  get: async (recordId: string) => {
    const { data } = await apiClient.get<ECGRecordDetail>(`/ecg/${recordId}`);
    return data;
  },
  listForDocument: async (documentId: string) => {
    const { data } = await apiClient.get<ECGRecordSummary[]>(`/documents/${documentId}/ecg`);
    return data;
  },
  download: async (recordId: string, format: "json" | "csv" | "npz") => {
    const response = await apiClient.get(`/ecg/${recordId}/export`, {
      params: { format },
      responseType: "blob",
    });
    const url = URL.createObjectURL(response.data as Blob);
    const anchor = window.document.createElement("a");
    anchor.href = url;
    anchor.download = `ecg-${recordId.slice(0, 8)}.${format}`;
    window.document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  },
};

export const temperatureApi = {
  start: async (
    documentId: string,
    payload: {
      page_number: number;
      temperature_min_c?: number;
      temperature_max_c?: number;
      pulse_min_bpm?: number;
      pulse_max_bpm?: number;
      respiration_min?: number;
      respiration_max?: number;
      pain_min?: number;
      pain_max?: number;
      measurement_type_override?: string;
    },
  ) => {
    const { data } = await apiClient.post<TemperatureRecordSummary>(
      `/documents/${documentId}/temperature`,
      payload,
    );
    return data;
  },
  get: async (recordId: string) => {
    const { data } = await apiClient.get<TemperatureRecordDetail>(
      `/temperature/${recordId}`,
    );
    return data;
  },
  listForDocument: async (documentId: string) => {
    const { data } = await apiClient.get<TemperatureRecordSummary[]>(
      `/documents/${documentId}/temperature`,
    );
    return data;
  },
  addCorrection: async (
    recordId: string,
    payload: {
      series: string;
      point_index: number;
      revised_value: number;
      reason?: string | null;
    },
  ) => {
    const { data } = await apiClient.post(`/temperature/${recordId}/corrections`, payload);
    return data;
  },
  merge: async (recordIds: string[]) => {
    const { data } = await apiClient.post<TemperatureRecordDetail>("/temperature/merge", {
      record_ids: recordIds,
    });
    return data;
  },
  download: async (recordId: string, format: "json" | "csv") => {
    const response = await apiClient.get(`/temperature/${recordId}/export`, {
      params: { format },
      responseType: "blob",
    });
    const url = URL.createObjectURL(response.data as Blob);
    const anchor = window.document.createElement("a");
    anchor.href = url;
    anchor.download = `temperature-${recordId.slice(0, 8)}.${format}`;
    window.document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  },
};

export const imagingApi = {
  upload: async (file: File, patientId?: string) => {
    const form = new FormData();
    form.append("file", file);
    if (patientId) form.append("patient_id", patientId);
    const { data } = await apiClient.post<ImagingUploadResult>("/imaging/dicom", form, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return data;
  },
  studies: async () => {
    const { data } = await apiClient.get<ImagingStudy[]>("/imaging/studies");
    return data;
  },
  study: async (studyId: string) => {
    const { data } = await apiClient.get<ImagingStudyDetail>(`/imaging/studies/${studyId}`);
    return data;
  },
  instances: async (seriesId: string) => {
    const { data } = await apiClient.get<ImagingInstance[]>(
      `/imaging/series/${seriesId}/instances`,
    );
    return data;
  },
  previewPath: (instanceId: string) => `/imaging/instances/${instanceId}/preview`,
  downloadDicom: async (instanceId: string) => {
    const response = await apiClient.get(`/imaging/instances/${instanceId}/file`, {
      responseType: "blob",
    });
    const url = URL.createObjectURL(response.data as Blob);
    const anchor = window.document.createElement("a");
    anchor.href = url;
    anchor.download = `${instanceId}.dcm`;
    window.document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  },
  orthancStatus: async () => {
    const { data } = await apiClient.get<OrthancStatus>("/imaging/orthanc/status");
    return data;
  },
  models: async () => {
    const { data } = await apiClient.get<ImagingModel[]>("/imaging/models");
    return data;
  },
  registerModel: async (payload: Record<string, unknown>) => {
    const { data } = await apiClient.post<ImagingModel>("/imaging/models", payload);
    return data;
  },
  modelRuntime: async (modelId: string) => {
    const { data } = await apiClient.get<Record<string, unknown>>(
      `/imaging/models/${modelId}/runtime`,
    );
    return data;
  },
  inference: async (payload: { series_id: string; model_id: string; options?: Record<string, unknown> }) => {
    const { data } = await apiClient.post<InferenceTask>("/imaging/inference", {
      ...payload,
      options: payload.options ?? {},
    });
    return data;
  },
  inferenceTasks: async () => {
    const { data } = await apiClient.get<InferenceTask[]>("/imaging/inference");
    return data;
  },
  inferenceOverlayPath: (taskId: string) => `/imaging/inference/${taskId}/overlay`,
  downloadInferenceMask: async (taskId: string) => {
    const response = await apiClient.get(`/imaging/inference/${taskId}/mask`, {
      responseType: "blob",
    });
    const url = URL.createObjectURL(response.data as Blob);
    const anchor = window.document.createElement("a");
    anchor.href = url;
    anchor.download = `mask-${taskId}.npz`;
    window.document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  },
};
