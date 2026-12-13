export interface AdminUser {
  id: number;
  full_name: string;
  email: string | null;
  phone_number: string | null;
  role: string;
  is_active: boolean;
}

export interface Report {
  id: number;
  citizen_id: number;
  vehicle_number: string | null;
  violation_type: string | null;
  description: string | null;
  latitude: number;
  longitude: number;
  location_address: string | null;
  report_status: string;
  submitted_at: string;
  updated_at: string;
}

export interface ReportList {
  items: Report[];
  total: number;
  page: number;
  page_size: number;
}

export interface DashboardSummary {
  total_reports: number;
  by_status: Record<string, number>;
}

export interface AnalyticsCategory {
  category: string;
  count: number;
}

export interface AnalyticsDay {
  date: string;
  count: number;
}

export interface ProcessingAnalytics {
  total: number;
  by_status: Record<string, number>;
}

export interface ReviewAnalytics {
  total_decisions: number;
  reviewer_count: number;
  by_decision: Record<string, number>;
}

export interface AdminAnalytics extends DashboardSummary {
  categories: AnalyticsCategory[];
  reports_over_time: AnalyticsDay[];
  ai_processing: ProcessingAnalytics;
  ocr_processing: ProcessingAnalytics;
  reviews: ReviewAnalytics;
}

export interface StatusUpdateResponse {
  report_id: number;
  old_status: string | null;
  new_status: string;
  remarks: string | null;
}

export interface Evidence {
  id: number;
  report_id: number;
  file_name: string | null;
  file_type: string;
  file_size: number;
  uploaded_at: string;
}

export interface AIDetection {
  violation: string;
  confidence: number;
  bbox: number[];
  needs_review: boolean;
  human_review?: boolean;
}

export interface AIResult {
  id: number;
  report_id: number;
  job_id: string | null;
  detected_violation: string;
  confidence_score: number;
  bbox: number[] | null;
  detections: AIDetection[];
  needs_review: boolean;
  processing_status: string;
  model_version: string | null;
}

export interface OCRResult {
  id: number;
  report_id: number;
  number_plate_text: string | null;
  raw_text: string | null;
  confidence_score: number;
  engine_version: string | null;
  needs_review: boolean;
  processing_status: string;
  created_at: string;
}

export interface EvidenceJobStatus {
  evidence_id: number;
  job_id: string | null;
  status: string;
}

export interface OCRJobStatus {
  report_id: number;
  jobs: EvidenceJobStatus[];
}

export interface AIJobStatus {
  report_id: number;
  jobs: EvidenceJobStatus[];
}

export interface RuleEvaluation {
  ai_result_id: number;
  detection_index: number | null;
  processing_status: string;
  evaluation_status: "COMPLETED" | "SKIPPED" | "NO_DETECTIONS";
  violation: string;
  confidence_score: number;
  bbox: number[] | null;
  suggestion: string | null;
  needs_review: boolean;
  reason: string | null;
}
