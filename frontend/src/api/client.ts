import axios from "axios";

import { useAuthStore } from "@/stores/auth";

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "/api/v1",
  timeout: 120_000,
  headers: { "Content-Type": "application/json" },
});

apiClient.interceptors.request.use((config) => {
  const token = useAuthStore.getState().token;
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      useAuthStore.getState().clear();
      if (!window.location.pathname.startsWith("/login")) {
        window.location.assign("/login");
      }
    }
    return Promise.reject(error);
  },
);

export function getErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail;
    if (typeof detail === "string") return detail;
    if (detail && typeof detail === "object") {
      if (typeof detail.message === "string") return detail.message;
      return JSON.stringify(detail);
    }
    if (error.message) return error.message;
  }
  if (error instanceof Error) return error.message;
  return "请求失败，请稍后重试。";
}

export async function fetchBlob(url: string): Promise<Blob> {
  const response = await apiClient.get(url, { responseType: "blob" });
  return response.data as Blob;
}

export async function downloadDocument(
  documentId: string,
  format: "json" | "csv",
  filenameStem: string,
): Promise<void> {
  const response = await apiClient.get(`/documents/${documentId}/export`, {
    params: { format },
    responseType: "blob",
  });
  const url = URL.createObjectURL(response.data as Blob);
  const anchor = window.document.createElement("a");
  anchor.href = url;
  anchor.download = `${filenameStem}-ocr.${format}`;
  window.document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}
