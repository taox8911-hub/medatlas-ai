export type Role = "admin" | "researcher" | "reviewer" | "viewer";

export interface User {
  id: string;
  username: string;
  email: string | null;
  full_name: string;
  role: Role;
  is_active: boolean;
  last_login_at: string | null;
  created_at: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface Patient {
  id: string;
  patient_code: string;
  name: string | null;
  gender: string | null;
  birth_date: string | null;
  note: string | null;
  created_at: string;
}

export interface DocumentPage {
  page_number: number;
  width: number;
  height: number;
  has_text_layer: boolean;
  render_dpi: number;
}

export interface TaskSummary {
  id: string;
  document_id: string;
  status: "queued" | "running" | "succeeded" | "failed" | "cancelled";
  engine: string;
  progress: number;
  error_message: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}

export interface ReviewSummary {
  id: string;
  document_id: string;
  ocr_task_id: string;
  status: "pending" | "in_review" | "approved" | "rejected";
  priority: number;
  assigned_to: string | null;
  decided_by: string | null;
  decided_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentRecord {
  id: string;
  patient_id: string | null;
  encounter_id: string | null;
  original_filename: string;
  content_type: string;
  size_bytes: number;
  sha256: string;
  page_count: number;
  document_type: string;
  status: "uploaded" | "processing" | "completed" | "failed";
  error_message: string | null;
  created_by: string | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentDetail extends DocumentRecord {
  pages: DocumentPage[];
  latest_task: TaskSummary | null;
  review_task: ReviewSummary | null;
}

export interface BlockSource {
  page_number: number;
  region_id: string;
  extraction_method: string;
}

export interface OCRBlock {
  block_id: string;
  type: string;
  text: string;
  normalized_text: string;
  bbox: [number, number, number, number];
  confidence: number | null;
  source: BlockSource;
  metadata: Record<string, unknown>;
  reviewed_text?: string;
}

export interface CandidateField {
  field: string;
  value: string;
  normalized_value: string;
  confidence: number;
  source: {
    block_id: string;
    page_number: number;
    region_id: string;
    bbox: number[];
  };
  method: string;
  review_required: boolean;
}

export interface TableCell {
  row: number;
  col: number;
  text: string;
  bbox: number[];
  block_ids: string[];
  rowspan: number;
  colspan: number;
}

export interface ExtractedTable {
  table_id: string;
  bbox: number[];
  rows: number;
  cols: number;
  cells: TableCell[];
  method: string;
  confidence: number;
}

export interface OCRResult {
  id: string;
  task_id: string;
  document_id: string;
  page_number: number;
  blocks: OCRBlock[];
  raw_text: string;
  engine: string;
  engine_version: string | null;
  text_source: "ocr" | "pdf_text_layer";
  processing_ms: number;
  warnings: string[];
  result_metadata: {
    algorithm_version?: string;
    tables?: ExtractedTable[];
    candidate_fields?: CandidateField[];
    block_count?: number;
    text_block_count?: number;
  };
  created_at: string;
}

export interface TaskDetail extends TaskSummary {
  options: Record<string, unknown>;
  celery_task_id: string | null;
  results: OCRResult[];
}

export interface Revision {
  id: string;
  review_task_id: string;
  result_id: string;
  page_number: number;
  block_id: string;
  field_path: string;
  original_value: string | null;
  revised_value: string | null;
  reason: string | null;
  revised_by: string | null;
  created_at: string;
}

export interface Review {
  id: string;
  document_id: string;
  ocr_task_id: string;
  status: "pending" | "in_review" | "approved" | "rejected";
  priority: number;
  assigned_to: string | null;
  decided_by: string | null;
  decided_at: string | null;
  note: string | null;
  created_at: string;
  updated_at: string;
  document: DocumentRecord | null;
  revisions: Revision[];
}

export interface GpuStatus {
  gpus: Array<{
    name: string;
    driver_version: string;
    memory_total_mb: number | null;
    compute_capability: string;
  }>;
  nvidia_driver_version: string | null;
  cuda_version_reported_by_driver: string | null;
  nvidia_smi_available: boolean;
  onnxruntime: {
    installed: boolean;
    version: string | null;
    available_providers: string[];
  };
  torch: {
    installed: boolean;
    version: string | null;
    cuda_available: boolean;
  };
  cuda_execution_provider_available: boolean;
  ocr_engine: string | null;
  ocr_engine_available: boolean | null;
  ocr_engine_device: string | null;
  actual_inference_devices: Record<string, string>;
  notes: string[];
}

export interface DashboardStats {
  documents_total: number;
  documents_by_status: Record<string, number>;
  ocr_tasks_total: number;
  ocr_tasks_by_status: Record<string, number>;
  review_pending: number;
  review_approved: number;
  review_rejected: number;
  patients_total: number;
  gpu: GpuStatus;
  services: Record<string, { ok: boolean; [key: string]: unknown }>;
  generated_at: string;
}

export type FeatureStatusValue =
  | "implemented_tested"
  | "implemented_untested"
  | "partial"
  | "interface_only"
  | "not_implemented"
  | "blocked";

export interface FeatureStatus {
  key: string;
  name: string;
  status: FeatureStatusValue;
  detail: string;
  endpoints: string[];
}

export interface SystemInfo {
  app_name: string;
  version: string;
  environment: string;
  python_version: string;
  platform: string;
  database: string;
  storage_backend: string;
  task_dispatcher: string;
  gpu: GpuStatus;
  ocr: {
    available: boolean;
    engine: string;
    version: string | null;
    device: string;
    details: Record<string, unknown>;
  };
  features: FeatureStatus[];
  generated_at: string;
}

export interface Paginated<T> {
  items: T[];
  total: number;
}
