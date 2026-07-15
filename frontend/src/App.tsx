import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Bot,
  Check,
  CheckCircle2,
  ChevronRight,
  CircleDollarSign,
  ClipboardCheck,
  Clock3,
  FileCheck2,
  Gauge,
  GitBranch,
  Layers3,
  LockKeyhole,
  Network,
  RefreshCw,
  Search,
  ShieldCheck,
  Sparkles,
  X,
  XCircle,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";

import { api } from "./api";
import { compactDate, money, titleCase } from "./format";
import type {
  AnalysisResult,
  CaseDetail,
  CaseStatus,
  CaseSummary,
  Difference,
  EvaluationResult,
  OperationsSummary,
  Severity,
} from "./types";

type View = "cases" | "operations";

const FINAL_STATUSES: CaseStatus[] = ["approved", "rejected", "escalated"];

function StatusBadge({ status }: { status: CaseStatus }) {
  return (
    <span className={`status-badge status-${status}`}>
      <span className="status-dot" />
      {titleCase(status)}
    </span>
  );
}

function SeverityBadge({ severity }: { severity: Severity }) {
  return <span className={`severity severity-${severity}`}>{severity}</span>;
}

function StatCard({
  icon,
  label,
  value,
  detail,
  tone = "blue",
}: {
  icon: React.ReactNode;
  label: string;
  value: string | number;
  detail: string;
  tone?: "blue" | "amber" | "green" | "violet";
}) {
  return (
    <article className="stat-card">
      <div className={`stat-icon stat-${tone}`}>{icon}</div>
      <div>
        <p>{label}</p>
        <strong>{value}</strong>
        <span>{detail}</span>
      </div>
    </article>
  );
}

function RiskRing({ score }: { score: number }) {
  const color = score >= 50 ? "#e45858" : score >= 20 ? "#e7a73c" : "#2ca58d";
  return (
    <div
      className="risk-ring"
      style={{
        background: `conic-gradient(${color} ${score * 3.6}deg, #e8edf4 0deg)`,
      }}
      aria-label={`Risk score ${score} out of 100`}
    >
      <div>
        <strong>{score}</strong>
        <span>risk</span>
      </div>
    </div>
  );
}

function DifferenceCard({ difference }: { difference: Difference }) {
  return (
    <article className="difference-card">
      <div className="difference-heading">
        <SeverityBadge severity={difference.severity} />
        <span className="mono-label">{difference.code}</span>
      </div>
      <h4>{difference.label}</h4>
      <div className="compare-row">
        <div>
          <span>Expected</span>
          <strong>{difference.expected}</strong>
        </div>
        <ArrowRight size={15} />
        <div>
          <span>Observed</span>
          <strong>{difference.actual}</strong>
        </div>
      </div>
      {difference.delta && <p className="delta-label">{difference.delta}</p>}
    </article>
  );
}

function EmptyAnalysis({
  issues,
  onAnalyze,
  busy,
}: {
  issues: Difference[];
  onAnalyze: () => void;
  busy: boolean;
}) {
  return (
    <div className="empty-analysis">
      <div className="empty-orbit">
        <Bot size={29} />
        <span className="orbit-dot orbit-one" />
        <span className="orbit-dot orbit-two" />
      </div>
      <p className="eyebrow">Governed workflow ready</p>
      <h3>Investigate this exception</h3>
      <p>
        Run deterministic matching, supplier verification, policy retrieval and a grounded
        explanation. The workflow cannot execute payment or alter ERP data.
      </p>
      <div className="preflight-row">
        <span>
          <Layers3 size={15} /> {issues.length} preflight issue{issues.length === 1 ? "" : "s"}
        </span>
        <span>
          <LockKeyhole size={15} /> Human approval required
        </span>
      </div>
      <button className="primary-button" onClick={onAnalyze} disabled={busy}>
        {busy ? <RefreshCw className="spin" size={17} /> : <Sparkles size={17} />}
        {busy ? "Running controls…" : "Run agentic analysis"}
      </button>
    </div>
  );
}

function TraceTimeline({ analysis }: { analysis: AnalysisResult }) {
  return (
    <div className="trace-list">
      {analysis.trace.map((trace, index) => (
        <div className="trace-item" key={`${trace.tool}-${index}`}>
          <div className={`trace-marker trace-${trace.status}`}>
            {trace.status === "blocked" ? <LockKeyhole size={13} /> : <Check size={13} />}
          </div>
          <div className="trace-copy">
            <div>
              <strong>{titleCase(trace.tool)}</strong>
              <span>{trace.duration_ms} ms</span>
            </div>
            <p>{trace.purpose}</p>
            <small>{trace.output_summary}</small>
          </div>
        </div>
      ))}
    </div>
  );
}

function AnalysisPanel({
  analysis,
  finalStatus,
  decisionComment,
  setDecisionComment,
  onDecision,
  busy,
}: {
  analysis: AnalysisResult;
  finalStatus: CaseStatus;
  decisionComment: string;
  setDecisionComment: (value: string) => void;
  onDecision: (decision: "approve" | "reject" | "escalate") => void;
  busy: boolean;
}) {
  const completed = FINAL_STATUSES.includes(finalStatus);
  const approvalBlocked = analysis.recommendation === "block";
  return (
    <>
      <section className="analysis-summary panel-section">
        <div className="analysis-score">
          <RiskRing score={analysis.risk_score} />
          <div>
            <p className="eyebrow">Governed recommendation</p>
            <h3>{titleCase(analysis.recommendation)}</h3>
            <span>{Math.round(analysis.confidence * 100)}% control confidence</span>
          </div>
        </div>
        <div className="analysis-copy">
          <div className="provider-line">
            <span className={`provider-chip provider-${analysis.provider}`}>
              <Sparkles size={13} />
              {analysis.provider === "nebius" ? "Nebius explanation" : "Rules fallback"}
            </span>
            <span>{analysis.prompt_version}</span>
          </div>
          <p>{analysis.executive_summary}</p>
          <ul>
            {analysis.rationale.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      </section>

      <section className="panel-section">
        <div className="section-heading">
          <div>
            <p className="eyebrow">Control findings</p>
            <h3>{analysis.differences.length || "No"} exception signals</h3>
          </div>
          <span className="section-meta">Deterministic checks</span>
        </div>
        {analysis.differences.length ? (
          <div className="difference-grid">
            {analysis.differences.map((difference) => (
              <DifferenceCard difference={difference} key={difference.code} />
            ))}
          </div>
        ) : (
          <div className="clean-match">
            <CheckCircle2 size={22} />
            <div>
              <strong>Clean three-way match</strong>
              <span>Order, invoice, receipt and supplier details align.</span>
            </div>
          </div>
        )}
      </section>

      <div className="analysis-columns">
        <section className="panel-section compact-section">
          <div className="section-heading">
            <div>
              <p className="eyebrow">Agent trace</p>
              <h3>Tool execution</h3>
            </div>
            <GitBranch size={18} />
          </div>
          <TraceTimeline analysis={analysis} />
        </section>
        <section className="panel-section compact-section">
          <div className="section-heading">
            <div>
              <p className="eyebrow">Policy grounding</p>
              <h3>Control evidence</h3>
            </div>
            <FileCheck2 size={18} />
          </div>
          <div className="citation-list">
            {analysis.citations.map((citation) => (
              <article className="citation-card" key={citation.id}>
                <span>{citation.id}</span>
                <h4>{citation.title}</h4>
                <p>“{citation.excerpt}”</p>
                <small>{citation.section}</small>
              </article>
            ))}
          </div>
        </section>
      </div>

      <section className="decision-panel">
        <div className="decision-heading">
          <div className="decision-icon">
            <ShieldCheck size={22} />
          </div>
          <div>
            <p className="eyebrow">Human-in-the-loop gate</p>
            <h3>{completed ? `Decision recorded: ${titleCase(finalStatus)}` : "Record accountable decision"}</h3>
          </div>
        </div>
        {!completed && (
          <>
            <textarea
              value={decisionComment}
              onChange={(event) => setDecisionComment(event.target.value)}
              placeholder="Document the control basis for your decision…"
              maxLength={500}
            />
            {approvalBlocked && (
              <p className="decision-guardrail">
                <LockKeyhole size={14} /> Approval is disabled by the critical control. Reject the
                case or escalate it for independent verification.
              </p>
            )}
            <div className="decision-actions">
              <button
                className="decision-button approve-button"
                disabled={busy || approvalBlocked || decisionComment.trim().length < 3}
                title={approvalBlocked ? "Blocked by the critical control" : undefined}
                onClick={() => onDecision("approve")}
              >
                <CheckCircle2 size={16} /> Approve
              </button>
              <button
                className="decision-button escalate-button"
                disabled={busy || decisionComment.trim().length < 3}
                onClick={() => onDecision("escalate")}
              >
                <AlertTriangle size={16} /> Escalate
              </button>
              <button
                className="decision-button reject-button"
                disabled={busy || decisionComment.trim().length < 3}
                onClick={() => onDecision("reject")}
              >
                <XCircle size={16} /> Reject
              </button>
            </div>
          </>
        )}
      </section>
    </>
  );
}

function CaseWorkspace({
  cases,
  selectedId,
  onSelect,
  detail,
  search,
  setSearch,
  onAnalyze,
  onDecision,
  busy,
}: {
  cases: CaseSummary[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  detail: CaseDetail | null;
  search: string;
  setSearch: (value: string) => void;
  onAnalyze: () => void;
  onDecision: (decision: "approve" | "reject" | "escalate", comment: string) => void;
  busy: boolean;
}) {
  const [decisionComment, setDecisionComment] = useState("");
  const filteredCases = useMemo(() => {
    const query = search.toLowerCase();
    return cases.filter((item) =>
      [item.id, item.invoice_id, item.supplier_name, item.title].some((field) =>
        field.toLowerCase().includes(query),
      ),
    );
  }, [cases, search]);

  useEffect(() => setDecisionComment(""), [selectedId]);

  return (
    <div className="workspace-grid">
      <aside className="case-queue surface">
        <div className="queue-heading">
          <div>
            <p className="eyebrow">Work queue</p>
            <h2>Exceptions</h2>
          </div>
          <span className="count-pill">{cases.length}</span>
        </div>
        <label className="search-field">
          <Search size={16} />
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search cases"
          />
          {search && (
            <button onClick={() => setSearch("")} aria-label="Clear search">
              <X size={14} />
            </button>
          )}
        </label>
        <div className="case-list">
          {filteredCases.map((item) => (
            <button
              key={item.id}
              className={`case-row ${selectedId === item.id ? "case-row-active" : ""}`}
              onClick={() => onSelect(item.id)}
            >
              <div className="case-row-top">
                <span>{item.id}</span>
                <StatusBadge status={item.status} />
              </div>
              <h3>{item.title}</h3>
              <p>{item.supplier_name}</p>
              <div className="case-row-meta">
                <span>{money(item.amount, item.currency)}</span>
                <span className={`risk-text risk-${item.highest_severity ?? "low"}`}>
                  {item.issue_count} issue{item.issue_count === 1 ? "" : "s"}
                </span>
              </div>
            </button>
          ))}
        </div>
      </aside>

      <section className="case-detail surface">
        {!detail ? (
          <div className="loading-state">
            <RefreshCw className="spin" /> Loading case…
          </div>
        ) : (
          <>
            <header className="case-header">
              <div>
                <div className="case-kicker">
                  <span>{detail.id}</span>
                  <ChevronRight size={14} />
                  <span>{detail.invoice.id}</span>
                </div>
                <h1>{detail.title}</h1>
                <p>{detail.purchase_order.supplier_name}</p>
              </div>
              <StatusBadge status={detail.status} />
            </header>

            <section className="document-strip">
              <div>
                <span>Invoice total</span>
                <strong>
                  {money(
                    detail.invoice.quantity * detail.invoice.unit_price,
                    detail.invoice.currency,
                  )}
                </strong>
              </div>
              <div>
                <span>Ordered / invoiced</span>
                <strong>
                  {detail.purchase_order.quantity} / {detail.invoice.quantity} units
                </strong>
              </div>
              <div>
                <span>Goods received</span>
                <strong>{detail.delivery.quantity_received} units</strong>
              </div>
              <div>
                <span>Category</span>
                <strong>{detail.purchase_order.category}</strong>
              </div>
            </section>

            {detail.latest_analysis ? (
              <AnalysisPanel
                analysis={detail.latest_analysis}
                finalStatus={detail.status}
                decisionComment={decisionComment}
                setDecisionComment={setDecisionComment}
                onDecision={(decision) => onDecision(decision, decisionComment)}
                busy={busy}
              />
            ) : (
              <EmptyAnalysis
                issues={detail.preview_differences}
                onAnalyze={onAnalyze}
                busy={busy}
              />
            )}

            <section className="audit-section panel-section">
              <div className="section-heading">
                <div>
                  <p className="eyebrow">Accountability</p>
                  <h3>Audit history</h3>
                </div>
                <span className="section-meta">{detail.audit.length} events</span>
              </div>
              <div className="audit-list">
                {detail.audit.map((event) => (
                  <div className="audit-row" key={event.id}>
                    <span className="audit-symbol">
                      {event.event_type === "human_decision" ? (
                        <ClipboardCheck size={15} />
                      ) : event.event_type === "analysis_completed" ? (
                        <Bot size={15} />
                      ) : (
                        <Network size={15} />
                      )}
                    </span>
                    <div>
                      <strong>{titleCase(event.event_type)}</strong>
                      <span>{event.actor}</span>
                    </div>
                    <time>{compactDate(event.created_at)}</time>
                  </div>
                ))}
              </div>
            </section>
          </>
        )}
      </section>
    </div>
  );
}

function OperationsView({
  operations,
  evaluation,
  onEvaluate,
  busy,
}: {
  operations: OperationsSummary | null;
  evaluation: EvaluationResult | null;
  onEvaluate: () => void;
  busy: boolean;
}) {
  if (!operations) {
    return <div className="surface loading-state">Loading operations data…</div>;
  }
  return (
    <div className="operations-layout">
      <section className="ops-grid">
        <StatCard
          icon={<Gauge size={20} />}
          label="Average risk"
          value={operations.average_risk_score}
          detail="Latest analyzed cases"
          tone="amber"
        />
        <StatCard
          icon={<GitBranch size={20} />}
          label="Analyzed"
          value={operations.analyzed_cases}
          detail={`of ${operations.total_cases} cases`}
          tone="blue"
        />
        <StatCard
          icon={<ClipboardCheck size={20} />}
          label="Human decisions"
          value={operations.decisions_recorded}
          detail={`${Math.round(operations.approval_rate * 100)}% approval rate`}
          tone="green"
        />
        <StatCard
          icon={<AlertTriangle size={20} />}
          label="High risk"
          value={operations.high_risk_cases}
          detail="Risk score 30 or above"
          tone="violet"
        />
      </section>

      <div className="ops-columns">
        <section className="surface ops-panel">
          <div className="section-heading">
            <div>
              <p className="eyebrow">Runtime</p>
              <h2>AI provider health</h2>
            </div>
            <span className={`runtime-status ${operations.nebius_configured ? "online" : "fallback"}`}>
              <span /> {operations.nebius_configured ? "Nebius connected" : "Rules-only mode"}
            </span>
          </div>
          <div className="runtime-card">
            <div className="runtime-logo">N</div>
            <div>
              <strong>Nebius Token Factory</strong>
              <span>{operations.model}</span>
            </div>
            <div className="runtime-security">
              <ShieldCheck size={17} />
              <span>Deterministic controls remain authoritative</span>
            </div>
          </div>
          <div className="control-bars">
            <div>
              <span>Control coverage</span>
              <strong>100%</strong>
              <i style={{ width: "100%" }} />
            </div>
            <div>
              <span>
                Golden-case pass rate
                {evaluation ? ` · ${evaluation.passed}/${evaluation.total} cases passed` : ""}
              </span>
              <strong>{evaluation ? `${Math.round(evaluation.pass_rate * 100)}%` : "Not run"}</strong>
              <i style={{ width: evaluation ? `${evaluation.pass_rate * 100}%` : "8%" }} />
            </div>
          </div>
          <button className="secondary-button" onClick={onEvaluate} disabled={busy}>
            {busy ? <RefreshCw className="spin" size={16} /> : <Activity size={16} />}
            Run evaluation suite
          </button>
        </section>

        <section className="surface ops-panel">
          <div className="section-heading">
            <div>
              <p className="eyebrow">LLMOps</p>
              <h2>Recent analysis runs</h2>
            </div>
            <span className="section-meta">Prompt v1</span>
          </div>
          {operations.recent_runs.length ? (
            <div className="run-table">
              {operations.recent_runs.map((run) => (
                <div className="run-row" key={run.analysis_id}>
                  <div className="run-case">
                    <span>{run.case_id}</span>
                    <small>{run.analysis_id}</small>
                  </div>
                  <span className={`provider-chip provider-${run.provider}`}>{run.provider}</span>
                  <span className="run-recommendation">{titleCase(run.recommendation)}</span>
                  <strong className={run.risk_score >= 30 ? "score-high" : "score-low"}>
                    {run.risk_score}
                  </strong>
                  <time>{compactDate(run.created_at)}</time>
                </div>
              ))}
            </div>
          ) : (
            <div className="empty-runs">
              <Activity size={22} />
              <span>No analysis runs yet</span>
              <small>Run a case to populate observability data.</small>
            </div>
          )}
        </section>
      </div>

      <section className="surface governance-panel">
        <div className="section-heading">
          <div>
            <p className="eyebrow">Security & governance</p>
            <h2>Production safeguards</h2>
          </div>
          <LockKeyhole size={19} />
        </div>
        <div className="safeguard-grid">
          {[
            ["Allowlisted tools", "The model can only use read-only procurement controls."],
            ["Human approval", "Every payment recommendation stops at an accountable gate."],
            ["Audit history", "Tool calls, prompt versions and decisions are persisted."],
            ["Fail-closed mode", "Provider errors fall back to deterministic explanations."],
          ].map(([title, detail]) => (
            <article key={title}>
              <CheckCircle2 size={18} />
              <div>
                <strong>{title}</strong>
                <span>{detail}</span>
              </div>
            </article>
          ))}
        </div>
      </section>
    </div>
  );
}

export default function App() {
  const [view, setView] = useState<View>(() =>
    new URLSearchParams(window.location.search).get("view") === "operations"
      ? "operations"
      : "cases",
  );
  const [cases, setCases] = useState<CaseSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<CaseDetail | null>(null);
  const [operations, setOperations] = useState<OperationsSummary | null>(null);
  const [evaluation, setEvaluation] = useState<EvaluationResult | null>(null);
  const [search, setSearch] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async (caseId?: string | null) => {
    const [caseList, ops] = await Promise.all([api.listCases(), api.operations()]);
    setCases(caseList);
    setOperations(ops);
    const target = caseId ?? selectedId ?? caseList[0]?.id;
    if (target) {
      setSelectedId(target);
      setDetail(await api.getCase(target));
    }
  }, [selectedId]);

  useEffect(() => {
    refresh(null).catch((cause) => setError(cause instanceof Error ? cause.message : String(cause)));
    // Initial load only; subsequent refreshes are explicit.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const selectCase = async (caseId: string) => {
    setSelectedId(caseId);
    setDetail(null);
    setError(null);
    try {
      setDetail(await api.getCase(caseId));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : String(cause));
    }
  };

  const analyze = async () => {
    if (!selectedId) return;
    setBusy(true);
    setError(null);
    try {
      await api.analyze(selectedId);
      await refresh(selectedId);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : String(cause));
    } finally {
      setBusy(false);
    }
  };

  const decide = async (
    decision: "approve" | "reject" | "escalate",
    comment: string,
  ) => {
    if (!selectedId) return;
    setBusy(true);
    setError(null);
    try {
      await api.decide(selectedId, decision, comment);
      await refresh(selectedId);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : String(cause));
    } finally {
      setBusy(false);
    }
  };

  const runEvaluation = async () => {
    setBusy(true);
    setError(null);
    try {
      setEvaluation(await api.evaluate());
      setOperations(await api.operations());
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : String(cause));
    } finally {
      setBusy(false);
    }
  };

  const openCases = cases.filter((item) => !FINAL_STATUSES.includes(item.status)).length;
  const highRisk = cases.filter((item) => item.risk_score >= 30).length;
  const cleanMatches = cases.filter((item) => item.issue_count === 0).length;

  return (
    <div className="app-shell">
      <aside className="app-sidebar">
        <div className="brand">
          <div className="brand-mark">
            <span />
            <span />
            <span />
          </div>
          <div>
            <strong>ExceptionDesk</strong>
            <span>AI CONTROL ROOM</span>
          </div>
        </div>
        <nav>
          <button className={view === "cases" ? "nav-active" : ""} onClick={() => setView("cases")}>
            <Layers3 size={18} />
            <span>Case workspace</span>
          </button>
          <button
            className={view === "operations" ? "nav-active" : ""}
            onClick={() => setView("operations")}
          >
            <Activity size={18} />
            <span>Operations</span>
          </button>
        </nav>
        <div className="sidebar-control">
          <div className="control-status">
            <ShieldCheck size={19} />
            <div>
              <strong>Governed mode</strong>
              <span>ERP writes disabled</span>
            </div>
          </div>
          <div className="actor-card">
            <div>EP</div>
            <span>
              <strong>Eugen Pakhomau</strong>
              <small>Procurement analyst</small>
            </span>
          </div>
        </div>
      </aside>

      <main className="app-main">
        <header className="topbar">
          <div>
            <p className="eyebrow">Enterprise procurement intelligence</p>
            <h1>{view === "cases" ? "Exception workbench" : "Operations & governance"}</h1>
          </div>
          <div className="topbar-actions">
            <span className="environment-chip">
              <span /> DEMO ENVIRONMENT
            </span>
            <button className="icon-button" onClick={() => refresh(selectedId)} aria-label="Refresh data">
              <RefreshCw size={17} />
            </button>
          </div>
        </header>

        {error && (
          <div className="error-banner">
            <AlertTriangle size={17} />
            <span>{error}</span>
            <button onClick={() => setError(null)} aria-label="Dismiss error">
              <X size={15} />
            </button>
          </div>
        )}

        {view === "cases" ? (
          <>
            <section className="stats-grid">
              <StatCard
                icon={<Clock3 size={20} />}
                label="Open cases"
                value={openCases}
                detail="Awaiting decision"
                tone="blue"
              />
              <StatCard
                icon={<AlertTriangle size={20} />}
                label="High risk"
                value={highRisk}
                detail="Immediate review"
                tone="amber"
              />
              <StatCard
                icon={<CheckCircle2 size={20} />}
                label="Clean matches"
                value={cleanMatches}
                detail="Straight-through candidates"
                tone="green"
              />
              <StatCard
                icon={<CircleDollarSign size={20} />}
                label="Invoice exposure"
                value={money(cases.reduce((sum, item) => sum + item.amount, 0))}
                detail={`${cases.length} invoices monitored`}
                tone="violet"
              />
            </section>
            <CaseWorkspace
              cases={cases}
              selectedId={selectedId}
              onSelect={selectCase}
              detail={detail}
              search={search}
              setSearch={setSearch}
              onAnalyze={analyze}
              onDecision={decide}
              busy={busy}
            />
          </>
        ) : (
          <OperationsView
            operations={operations}
            evaluation={evaluation}
            onEvaluate={runEvaluation}
            busy={busy}
          />
        )}
      </main>
    </div>
  );
}
