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
  ecg_records_total: number;
  ecg_records_by_status: Record<string, number>;
  temperature_records_total: number;
  temperature_records_by_status: Record<string, number>;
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

export interface ECGLead {
  lead: string;
  samples: number[];
  raw_samples?: number[];
  sampling_rate: number;
  amplitude_unit: "mV";
  time_unit: "s";
  time_start_s: number;
  source_region: {
    bbox: number[];
    page_number: number;
    label: Record<string, unknown>;
  };
  quality: Record<string, unknown> & {
    coverage?: number;
    score?: number;
    label_confidence?: number;
    label_inferred?: boolean;
    reasons?: string[];
  };
  processing: {
    filter?: Record<string, unknown> | null;
    sampling_rate_hz?: number;
    resampled_from_hz?: number;
  };
}

export interface ECGMeasurements {
  rr_intervals_s: number[];
  heart_rate_bpm: number | null;
  r_peaks_s: number[];
  heart_rate_variability_sdnn_ms: number | null;
  algorithm: string;
  lead_name: string | null;
  parameters: Record<string, unknown>;
}

export interface ECGReport {
  id: string;
  source_document_id: string;
  image_quality: {
    score: number;
    blur_variance: number;
    contrast_p95_p5: number;
    trace_coverage: number;
    issues: string[];
  };
  calibration: {
    small_grid_px: number;
    large_grid_px: number;
    paper_speed_mm_s: number;
    gain_mm_mv: number;
    seconds_per_pixel: number;
    mv_per_pixel: number;
    method: string;
    confidence: number;
  };
  paper_speed: number;
  gain: number;
  leads: ECGLead[];
  measurements: ECGMeasurements;
  processing_metadata: {
    algorithm: string;
    warnings: string[];
    layout: Record<string, unknown>;
    labels: { method: string; recognised: string[]; raw: string[] };
    perspective: Record<string, unknown>;
    grid: Record<string, unknown>;
    ocr_heart_rate_bpm: number | null;
    disclaimer: string;
  };
  provenance: Record<string, unknown>;
}

export interface ECGRecordSummary {
  id: string;
  document_id: string;
  page_number: number;
  status: "queued" | "running" | "succeeded" | "failed" | "cancelled";
  options: Record<string, unknown>;
  leads_count: number;
  heart_rate_bpm: number | null;
  engine: string;
  algorithm_version: string | null;
  error_message: string | null;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ECGRecordDetail extends ECGRecordSummary {
  report: ECGReport | null;
}

export interface TemperaturePoint {
  series: string;
  value: number;
  unit: string;
  column_index: number;
  pixel_x: number;
  pixel_y: number;
  timestamp: string | null;
  timestamp_inferred: boolean;
  original_value?: number;
  reviewed_value?: number;
}

export interface TemperatureLegendEntry {
  series: string;
  label: string;
  color_rgb: number[];
  swatch_bbox: number[];
}

export interface TemperatureReport {
  id: string;
  source_document_id: string;
  page_number: number;
  measurement_type: string;
  series: Record<string, TemperaturePoint[]>;
  legend: TemperatureLegendEntry[];
  axis: Record<string, unknown>;
  timestamps: Array<string | null>;
  blood_pressure: Array<{
    systolic: number;
    diastolic: number;
    unit: string;
    column_index: number;
    timestamp: string | null;
    source_text: string;
  }>;
  image_quality: {
    score: number;
    grid_confidence?: number;
    columns?: number;
    rows?: number;
    points?: number;
    measurement_type?: string;
    missing_timestamps?: number;
  };
  warnings: string[];
  provenance: Record<string, unknown>;
}

export interface TemperatureCorrection {
  id: string;
  record_id: string;
  series: string;
  point_index: number;
  timestamp: string | null;
  original_value: number;
  revised_value: number;
  reason: string | null;
  corrected_by: string | null;
  created_at: string;
}

export interface TemperatureRecordSummary {
  id: string;
  document_id: string;
  page_number: number;
  status: "queued" | "running" | "succeeded" | "failed" | "cancelled";
  options: Record<string, unknown>;
  measurement_type: string | null;
  series_count: number;
  engine: string;
  algorithm_version: string | null;
  error_message: string | null;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface TemperatureRecordDetail extends TemperatureRecordSummary {
  report: TemperatureReport | null;
  corrections: TemperatureCorrection[];
}

export interface ImagingStudy {
  id: string;
  patient_id: string | null;
  study_instance_uid: string;
  study_date: string | null;
  description: string | null;
  modality: string | null;
  patient_hash: string | null;
  orthanc_id: string | null;
  created_by: string | null;
  created_at: string;
}

export interface ImagingSeries {
  id: string;
  study_id: string;
  series_instance_uid: string;
  series_number: number | null;
  modality: string | null;
  body_part: string | null;
  description: string | null;
  instance_count: number;
  created_at: string;
}

export interface ImagingInstance {
  id: string;
  series_id: string;
  sop_instance_uid: string;
  instance_number: number | null;
  rows: number | null;
  columns: number | null;
  photometric_interpretation: string | null;
  bits_allocated: number | null;
  transfer_syntax_uid: string | null;
  size_bytes: number;
  sha256: string;
  anonymized: boolean;
  orthanc_instance_id: string | null;
  warnings: string[];
  created_at: string;
}

export interface ImagingStudyDetail extends ImagingStudy {
  series: ImagingSeries[];
  viewer_url: string | null;
}

export interface ImagingUploadResult {
  study: ImagingStudy;
  series: ImagingSeries;
  instance: ImagingInstance;
  created: boolean;
  warnings: string[];
}

export interface OrthancStatus {
  configured: boolean;
  enabled: boolean;
  available: boolean | null;
  url: string | null;
  error: string | null;
  system?: Record<string, unknown> | null;
}

export interface ImagingModel {
  id: string;
  name: string;
  task_type: string;
  framework: string | null;
  version: string | null;
  source_url: string | null;
  license: string | null;
  checksum: string | null;
  status: string;
  description: string | null;
  model_metadata: Record<string, unknown>;
  created_at: string;
}

export interface InferenceTask {
  id: string;
  series_id: string;
  model_id: string | null;
  status: string;
  options: Record<string, unknown>;
  result: Record<string, unknown> | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}
