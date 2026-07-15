import type {
  AnalysisResult,
  CaseDetail,
  CaseSummary,
  EvaluationResult,
  OperationsSummary,
} from "./types";

const API_BASE = import.meta.env.VITE_API_URL ?? "";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      "X-Actor": "eugen.pakhomau",
      ...options?.headers,
    },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: "Unexpected API error" }));
    throw new Error(body.detail ?? `Request failed with status ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export const api = {
  listCases: () => request<CaseSummary[]>("/api/cases"),
  getCase: (caseId: string) => request<CaseDetail>(`/api/cases/${caseId}`),
  analyze: (caseId: string) =>
    request<AnalysisResult>(`/api/cases/${caseId}/analyze`, { method: "POST" }),
  decide: (caseId: string, decision: "approve" | "reject" | "escalate", comment: string) =>
    request(`/api/cases/${caseId}/decision`, {
      method: "POST",
      body: JSON.stringify({ decision, comment }),
    }),
  operations: () => request<OperationsSummary>("/api/operations"),
  evaluate: () => request<EvaluationResult>("/api/evaluation/run", { method: "POST" }),
  reset: () => request<{ status: string }>("/api/system/reset", { method: "POST" }),
};
