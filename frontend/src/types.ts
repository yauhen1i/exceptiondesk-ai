export type CaseStatus = "new" | "analyzed" | "approved" | "rejected" | "escalated";
export type Severity = "low" | "medium" | "high" | "critical";

export interface Difference {
  code: string;
  label: string;
  severity: Severity;
  expected: string;
  actual: string;
  delta?: string | null;
}

export interface PolicyCitation {
  id: string;
  title: string;
  section: string;
  excerpt: string;
}

export interface ToolTrace {
  tool: string;
  purpose: string;
  status: "success" | "blocked" | "failed";
  duration_ms: number;
  output_summary: string;
}

export interface AnalysisResult {
  id: string;
  case_id: string;
  created_at: string;
  risk_score: number;
  recommendation: "approve" | "hold" | "escalate" | "block";
  confidence: number;
  executive_summary: string;
  rationale: string[];
  differences: Difference[];
  citations: PolicyCitation[];
  trace: ToolTrace[];
  provider: "nebius" | "rules";
  model: string;
  prompt_version: string;
}

export interface PurchaseOrder {
  id: string;
  supplier_id: string;
  supplier_name: string;
  category: string;
  quantity: number;
  unit_price: number;
  currency: string;
  expected_delivery_date: string;
  approved_bank_account: string;
}

export interface Invoice {
  id: string;
  po_id: string;
  quantity: number;
  unit_price: number;
  currency: string;
  invoice_date: string;
  bank_account: string;
}

export interface DeliveryRecord {
  quantity_received: number;
  received_date: string | null;
  status: "received" | "partial" | "pending";
}

export interface AuditEvent {
  id: number;
  case_id: string;
  event_type: string;
  actor: string;
  created_at: string;
  payload: Record<string, unknown>;
}

export interface CaseSummary {
  id: string;
  title: string;
  supplier_name: string;
  invoice_id: string;
  amount: number;
  currency: string;
  status: CaseStatus;
  risk_score: number;
  issue_count: number;
  highest_severity: Severity | null;
  updated_at: string;
}

export interface CaseDetail {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  status: CaseStatus;
  purchase_order: PurchaseOrder;
  invoice: Invoice;
  delivery: DeliveryRecord;
  preview_differences: Difference[];
  latest_analysis: AnalysisResult | null;
  audit: AuditEvent[];
}

export interface RecentRun {
  analysis_id: string;
  case_id: string;
  created_at: string;
  risk_score: number;
  recommendation: string;
  provider: string;
}

export interface OperationsSummary {
  total_cases: number;
  open_cases: number;
  high_risk_cases: number;
  analyzed_cases: number;
  decisions_recorded: number;
  average_risk_score: number;
  approval_rate: number;
  nebius_configured: boolean;
  model: string;
  recent_runs: RecentRun[];
}

export interface EvaluationResult {
  total: number;
  passed: number;
  pass_rate: number;
  failures: Array<{ case_id: string; expected: string; actual: string }>;
}
