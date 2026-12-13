import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  ExternalLink,
  FileClock,
  FileText,
  Image,
  MapPin,
  RefreshCw,
  Search,
  ShieldAlert,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Link, useParams } from "react-router-dom";
import {
  ApiError,
  getAIJobStatus,
  getAIResults,
  getOCRJobStatus,
  getOCRResults,
  getReport,
  getReportEvidence,
  getReports,
  getRuleResults,
  updateReportStatus,
} from "../api";
import { EmptyState, ErrorState, LoadingState, PageHeading, Pagination, StatusBadge } from "../components/Shared";
import { EvidenceCard } from "../components/EvidencePreview";
import { aiResultTitle, detectionsForResult, noDetectionMessage } from "../utils/aiResults";
import type { AIJobStatus, AIResult, Evidence, OCRJobStatus, OCRResult, Report, ReportList, RuleEvaluation } from "../types";

const PAGE_SIZE = 10;
const PROCESSING_POLL_INTERVAL_MS = 5000;
const MAX_PROCESSING_POLLS = 12;

const statusFilters = [
  ["", "All statuses"],
  ["SUBMITTED", "Submitted"],
  ["UNDER_REVIEW", "Under review"],
  ["ACCEPTED", "Accepted"],
  ["REJECTED", "Rejected"],
  ["NEEDS_REVIEW", "Needs review"],
  ["AI_PROCESSING", "AI processing"],
  ["AI_COMPLETED", "AI completed"],
  ["CLOSED", "Closed"],
];

function formatDate(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "Date unavailable"
    : new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeStyle: "short" }).format(date);
}

export function ReportsPage({ reviewQueue = false }: { reviewQueue?: boolean }) {
  const [data, setData] = useState<ReportList | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState(reviewQueue ? "SUBMITTED" : "");
  const [violationType, setViolationType] = useState("");
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [searchDraft, setSearchDraft] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await getReports({ status: status || undefined, violationType: violationType || undefined, page, pageSize: PAGE_SIZE }));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to load reports.");
    } finally {
      setLoading(false);
    }
  }, [status, violationType, page]);

  useEffect(() => { void load(); }, [load]);

  const filteredItems = useMemo(() => {
    if (!data) return [];
    const query = search.trim().toLowerCase();
    if (!query) return data.items;
    return data.items.filter((report) =>
      String(report.id).includes(query.replace(/^#?(rpt-)?/i, "")) ||
      (report.vehicle_number || "").toLowerCase().includes(query),
    );
  }, [data, search]);

  function submitSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSearch(searchDraft);
  }

  function resetFilters() {
    setSearch("");
    setSearchDraft("");
    setStatus(reviewQueue ? "SUBMITTED" : "");
    setViolationType("");
    setPage(1);
  }

  return (
    <>
      <PageHeading
        eyebrow={reviewQueue ? "ACTION REQUIRED" : "REPORT MANAGEMENT"}
        title={reviewQueue ? "Review queue" : "All reports"}
        subtitle={reviewQueue ? "Reports awaiting an administrator decision." : "Search, filter, and review citizen-submitted reports."}
        action={<button className="button button-outline" onClick={() => void load()} disabled={loading}><RefreshCw size={15} className={loading ? "spin" : ""} /> Refresh</button>}
      />
      <section className="panel reports-panel">
        <div className="reports-toolbar">
          <form className="search-box" onSubmit={submitSearch}>
            <Search size={17} />
            <input aria-label="Search current page by report ID or vehicle" placeholder="Search report ID or vehicle…" value={searchDraft} onChange={(event) => setSearchDraft(event.target.value)} />
            {searchDraft && <button type="button" aria-label="Clear search" onClick={() => { setSearchDraft(""); setSearch(""); }}>×</button>}
          </form>
          <div className="filter-box"><label htmlFor="status-filter">Status</label><select id="status-filter" value={status} onChange={(event) => { setPage(1); setStatus(event.target.value); }}><option value="">All statuses</option>{statusFilters.filter(([value]) => value).map(([value, label]) => <option value={value} key={value}>{label}</option>)}</select></div>
          <div className="filter-box"><label htmlFor="category-filter">Violation type</label><input id="category-filter" placeholder="Exact category…" value={violationType} onChange={(event) => { setPage(1); setViolationType(event.target.value); }} /></div>
          {(search || status !== (reviewQueue ? "SUBMITTED" : "") || violationType) && <button className="clear-filters" onClick={resetFilters}>Clear filters</button>}
        </div>
        <div className="search-hint"><span className="hint-dot" /> Search matches report ID or vehicle number on this page. Backend filters apply to status and exact violation type.</div>
        {error && <ErrorState message={error} onRetry={() => void load()} />}
        {loading && !data ? <LoadingState label="Loading reports…" /> : data && filteredItems.length === 0 ? (
          <EmptyState title={search || status || violationType ? "No matching reports" : "No reports available"} description={search ? "Try another report ID or vehicle number on this page." : "Reports will appear here when they are submitted."} />
        ) : data ? (
          <>
            <div className="table-scroll"><table className="data-table reports-table">
              <thead><tr><th>Report ID</th><th>Citizen</th><th>Violation type</th><th>Vehicle number</th><th>Submitted</th><th>Status</th><th>Action</th></tr></thead>
              <tbody>{filteredItems.map((report) => <tr key={report.id}>
                <td><Link className="report-id" to={`/reports/${report.id}`}>#RPT-{report.id}</Link></td>
                <td><span className="citizen-cell"><span className="citizen-mini">{String(report.citizen_id).slice(-2)}</span>Citizen #{report.citizen_id}</span></td>
                <td>{report.violation_type || "Unspecified"}</td>
                <td className="vehicle-value">{report.vehicle_number || "—"}</td>
                <td>{formatDate(report.submitted_at)}</td>
                <td><StatusBadge status={report.report_status} /></td>
                <td><Link className="table-view-link" to={`/reports/${report.id}`}>View <ArrowRight size={14} /></Link></td>
              </tr>)}</tbody>
            </table></div>
            {search && <div className="search-result-note">Search is limited to this page of {data.page_size} reports.</div>}
            <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPageChange={setPage} />
          </>
        ) : null}
      </section>
    </>
  );
}

const nextActions: Record<string, { label: string; status: string; tone: string }[]> = {
  SUBMITTED: [{ label: "Start review", status: "UNDER_REVIEW", tone: "button-primary" }],
  AI_PROCESSING: [{ label: "Start human review", status: "UNDER_REVIEW", tone: "button-primary" }],
  AI_COMPLETED: [{ label: "Start review", status: "UNDER_REVIEW", tone: "button-primary" }],
  NEEDS_REVIEW: [{ label: "Start review", status: "UNDER_REVIEW", tone: "button-primary" }, { label: "Close report", status: "CLOSED", tone: "button-outline" }],
  UNDER_REVIEW: [
    { label: "Approve report", status: "ACCEPTED", tone: "button-success" },
    { label: "Reject report", status: "REJECTED", tone: "button-danger" },
    { label: "Request more information", status: "NEEDS_REVIEW", tone: "button-outline" },
  ],
  ACCEPTED: [{ label: "Close report", status: "CLOSED", tone: "button-outline" }],
  REJECTED: [{ label: "Close report", status: "CLOSED", tone: "button-outline" }],
};

export function ReportDetailPage() {
  const { reportId } = useParams();
  const [report, setReport] = useState<Report | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [remarks, setRemarks] = useState("");
  const [savingStatus, setSavingStatus] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [evidence, setEvidence] = useState<Evidence[]>([]);
  const [evidenceLoading, setEvidenceLoading] = useState(true);
  const [evidenceError, setEvidenceError] = useState<string | null>(null);
  const [aiResults, setAIResults] = useState<AIResult[]>([]);
  const [aiLoading, setAILoading] = useState(true);
  const [aiError, setAIError] = useState<string | null>(null);
  const [aiStatus, setAIStatus] = useState<AIJobStatus | null>(null);
  const [aiStatusError, setAIStatusError] = useState<string | null>(null);
  const [aiQueueUnavailable, setAIQueueUnavailable] = useState(false);
  const [ocrResults, setOCRResults] = useState<OCRResult[]>([]);
  const [ocrLoading, setOCRLoading] = useState(true);
  const [ocrError, setOCRError] = useState<string | null>(null);
  const [ocrStatus, setOCRStatus] = useState<OCRJobStatus | null>(null);
  const [ocrStatusError, setOCRStatusError] = useState<string | null>(null);
  const [ocrQueueUnavailable, setOCRQueueUnavailable] = useState(false);
  const [ruleResults, setRuleResults] = useState<RuleEvaluation[]>([]);
  const [rulesLoading, setRulesLoading] = useState(false);
  const [rulesError, setRulesError] = useState<string | null>(null);
  const [aiPollingStopped, setAIPollingStopped] = useState(false);
  const [ocrPollingStopped, setOCRPollingStopped] = useState(false);
  const aiPollAttempts = useRef(0);
  const ocrPollAttempts = useRef(0);

  const numericId = Number(reportId);
  const load = useCallback(async () => {
    if (!Number.isInteger(numericId) || numericId < 1) {
      setError("The report ID in the address is invalid.");
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try { setReport(await getReport(numericId)); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Unable to load this report."); }
    finally { setLoading(false); }
  }, [numericId]);

  useEffect(() => { void load(); }, [load]);

  const loadEvidence = useCallback(async () => {
    if (!Number.isInteger(numericId) || numericId < 1) return;
    setEvidenceLoading(true);
    setEvidenceError(null);
    try { setEvidence(await getReportEvidence(numericId)); }
    catch (cause) { setEvidenceError(cause instanceof Error ? cause.message : "Unable to load report evidence."); }
    finally { setEvidenceLoading(false); }
  }, [numericId]);

  const loadAIResults = useCallback(async () => {
    if (!Number.isInteger(numericId) || numericId < 1) return;
    setAILoading(true);
    setAIError(null);
    setAIStatus(null);
    setAIStatusError(null);
    setAIQueueUnavailable(false);
    try {
      const results = await getAIResults(numericId);
      setAIResults(results);
      if (results.length > 0) {
        setAIStatus(null);
        return;
      }
      try {
        setAIStatus(await getAIJobStatus(numericId));
      } catch (cause) {
        setAIStatusError(cause instanceof Error ? cause.message : "AI processing status is unavailable.");
        setAIQueueUnavailable(cause instanceof ApiError && cause.status === 503);
      }
    } catch (cause) {
      setAIError(cause instanceof Error ? cause.message : "Unable to load AI results.");
    }
    finally { setAILoading(false); }
  }, [numericId]);

  const loadOCRResults = useCallback(async () => {
    if (!Number.isInteger(numericId) || numericId < 1) return;
    setOCRLoading(true);
    setOCRError(null);
    setOCRStatus(null);
    setOCRStatusError(null);
    setOCRQueueUnavailable(false);
    try {
      const results = await getOCRResults(numericId);
      setOCRResults(results);
      if (results.length > 0) {
        setOCRStatus(null);
        return;
      }
      try {
        setOCRStatus(await getOCRJobStatus(numericId));
      } catch (cause) {
        setOCRStatusError(cause instanceof Error
          ? cause.message
          : "OCR processing status is unavailable.");
        setOCRQueueUnavailable(cause instanceof ApiError && cause.status === 503);
      }
    } catch (cause) {
      setOCRError(cause instanceof Error ? cause.message : "Unable to load OCR results.");
    } finally {
      setOCRLoading(false);
    }
  }, [numericId]);

  const loadRuleResults = useCallback(async () => {
    if (!Number.isInteger(numericId) || numericId < 1) return;
    setRulesLoading(true);
    setRulesError(null);
    try {
      setRuleResults(await getRuleResults(numericId));
    } catch (cause) {
      setRulesError(cause instanceof Error ? cause.message : "Unable to load rule evaluations.");
    } finally {
      setRulesLoading(false);
    }
  }, [numericId]);

  useEffect(() => {
    void loadEvidence();
    void loadAIResults();
    void loadOCRResults();
  }, [loadEvidence, loadAIResults, loadOCRResults]);

  const aiResultIds = aiResults.map((result) => result.id).join(",");
  useEffect(() => {
    if (!aiResultIds) {
      setRuleResults([]);
      setRulesLoading(false);
      return;
    }
    void loadRuleResults();
  }, [aiResultIds, loadRuleResults]);

  useEffect(() => {
    aiPollAttempts.current = 0;
    setAIPollingStopped(false);
    ocrPollAttempts.current = 0;
    setOCRPollingStopped(false);
  }, [numericId]);

  useEffect(() => {
    if (aiLoading || aiError || aiStatusError || aiResults.length > 0 || aiPollingStopped) return;
    const activeJob = aiStatus?.jobs.some((job) => job.status === "QUEUED" || job.status === "PROCESSING");
    if (!activeJob) return;
    if (aiPollAttempts.current >= MAX_PROCESSING_POLLS) {
      setAIPollingStopped(true);
      return;
    }
    const timeoutId = window.setTimeout(() => {
      aiPollAttempts.current += 1;
      void loadAIResults();
    }, PROCESSING_POLL_INTERVAL_MS);
    return () => window.clearTimeout(timeoutId);
  }, [aiError, aiLoading, aiPollingStopped, aiResults.length, aiStatus, aiStatusError, loadAIResults]);

  useEffect(() => {
    if (ocrLoading || ocrError || ocrStatusError || ocrResults.length > 0 || ocrPollingStopped) return;
    const activeJob = ocrStatus?.jobs.some((job) => job.status === "QUEUED" || job.status === "PROCESSING");
    if (!activeJob) return;
    if (ocrPollAttempts.current >= MAX_PROCESSING_POLLS) {
      setOCRPollingStopped(true);
      return;
    }
    const timeoutId = window.setTimeout(() => {
      ocrPollAttempts.current += 1;
      void loadOCRResults();
    }, PROCESSING_POLL_INTERVAL_MS);
    return () => window.clearTimeout(timeoutId);
  }, [loadOCRResults, ocrError, ocrLoading, ocrPollingStopped, ocrResults.length, ocrStatus, ocrStatusError]);

  function refreshAIResults() {
    aiPollAttempts.current = 0;
    setAIPollingStopped(false);
    void loadAIResults();
  }

  function refreshOCRResults() {
    ocrPollAttempts.current = 0;
    setOCRPollingStopped(false);
    void loadOCRResults();
  }

  async function performAction(action: { label: string; status: string }) {
    if (!report) return;
    const confirmation = action.status === "REJECTED"
      ? `Reject report #RPT-${report.id}? This decision will be recorded.`
      : `${action.label} for report #RPT-${report.id}?`;
    if (!window.confirm(confirmation)) return;
    setSavingStatus(action.status);
    setActionError(null);
    setNotice(null);
    try {
      const result = await updateReportStatus(report.id, action.status, remarks.trim());
      setReport((current) => current ? { ...current, report_status: result.new_status, updated_at: new Date().toISOString() } : current);
      setNotice(`Report status updated to ${result.new_status.replace(/_/g, " ")}.`);
      setRemarks("");
    } catch (cause) {
      setActionError(cause instanceof ApiError && cause.status === 403
        ? "Your account is not authorized to update this report."
        : cause instanceof Error ? cause.message : "The status update failed.");
    } finally {
      setSavingStatus(null);
    }
  }

  if (loading) return <LoadingState label="Loading report details…" />;
  if (error || !report) return <><Link to="/reports" className="back-link"><ArrowLeft size={16} /> Back to reports</Link><ErrorState message={error || "Report not found."} onRetry={() => void load()} /></>;

  const actions = nextActions[report.report_status] || [];
  const imageEvidence = evidence.filter((item) =>
    item.file_type === "image/jpeg" || item.file_type === "image/png",
  );
  const overlayResult = imageEvidence.length === 1 && aiResults.length > 0
    ? aiResults[aiResults.length - 1]
    : undefined;
  const reviewGuidance = [...new Set(ruleResults.map((result) =>
    result.suggestion?.replace(/_/g, " "),
  ).filter((suggestion): suggestion is string => Boolean(suggestion)))];
  const activeAIJob = aiStatus?.jobs.find((job) => job.status === "QUEUED" || job.status === "PROCESSING");
  const failedAIJob = aiStatus?.jobs.find((job) => job.status === "FAILED" || job.status === "DEAD_LETTER");
  const completedAIJob = aiStatus?.jobs.find((job) => job.status === "COMPLETED" || job.status === "NEEDS_REVIEW");
  const activeOCRJob = ocrStatus?.jobs.find((job) => job.status === "QUEUED" || job.status === "PROCESSING");
  const failedOCRJob = ocrStatus?.jobs.find((job) => job.status === "FAILED" || job.status === "DEAD_LETTER");
  const completedOCRJob = ocrStatus?.jobs.find((job) => job.status === "COMPLETED" || job.status === "NEEDS_REVIEW");

  return (
    <>
      <Link to="/reports" className="back-link"><ArrowLeft size={16} /> Back to reports</Link>
      <PageHeading eyebrow="REPORT REVIEW" title={`Report #RPT-${report.id}`} subtitle="Review the submitted information and available backend results." action={<StatusBadge status={report.report_status} />} />
      <nav className="analysis-shortcuts" aria-label="Report analysis pages">
        <Link to={`/ai-analysis?reportId=${report.id}`}>AI Analysis <ArrowRight size={14} /></Link>
        <Link to={`/ocr-analysis?reportId=${report.id}`}>OCR Analysis <ArrowRight size={14} /></Link>
        <Link to={`/rule-engine?reportId=${report.id}`}>Rule Engine <ArrowRight size={14} /></Link>
      </nav>
      {notice && <div className="success-notice"><CheckCircle2 size={17} /><span>{notice}</span></div>}
      {actionError && <ErrorState message={actionError} />}
      <div className="detail-grid">
        <div className="detail-main">
          <section className="panel detail-section">
            <div className="panel-heading"><div><h2>Report information</h2><p>Fields returned by the report API</p></div><FileText size={18} className="detail-section-icon" /></div>
            <div className="detail-fields">
              <DetailField label="Violation type" value={report.violation_type || "Not specified"} />
              <DetailField label="Vehicle number" value={report.vehicle_number || "Not provided"} mono />
              <DetailField label="Submitted" value={formatDate(report.submitted_at)} />
              <DetailField label="Last updated" value={formatDate(report.updated_at)} />
              <DetailField label="Citizen" value={`Citizen #${report.citizen_id}`} />
              <DetailField label="Current status" value={<StatusBadge status={report.report_status} />} />
            </div>
            <div className="detail-description"><strong>Description</strong><p>{report.description || "No description was provided with this report."}</p></div>
          </section>
          <section className="panel detail-section">
            <div className="panel-heading"><div><h2>Location</h2><p>Coordinates provided with the report</p></div><MapPin size={18} className="detail-section-icon" /></div>
            <div className="location-card"><div className="location-pin"><MapPin size={19} /></div><div><strong>{report.location_address || "Address not provided"}</strong><span>{report.latitude.toFixed(5)}, {report.longitude.toFixed(5)}</span></div><a href={`https://www.google.com/maps?q=${report.latitude},${report.longitude}`} target="_blank" rel="noreferrer" className="external-map" aria-label="Open location in maps"><ExternalLink size={16} /></a></div>
          </section>
          <section className="panel detail-section">
            <div className="panel-heading"><div><h2>Report evidence</h2><p>Files attached to this report</p></div><Image size={18} className="detail-section-icon" /></div>
            {evidenceLoading ? <LoadingState label="Loading evidence…" /> : evidenceError ? <ErrorState message={evidenceError} onRetry={() => void loadEvidence()} /> : evidence.length === 0 ? (
              <EmptyState title="No evidence attached" description="No evidence files have been uploaded for this report." />
            ) : (
              <>
                {aiResults.length > 0 && imageEvidence.length > 1 && (
                  <div className="ai-review-notice">
                    <ShieldAlert size={16} />
                    <span>AI results are not linked to a specific evidence file, so bounding boxes are hidden when a report has multiple images.</span>
                  </div>
                )}
                <div className="evidence-grid">{evidence.map((item) => (
                  <EvidenceCard
                    evidence={item}
                    result={imageEvidence.length === 1 && item.id === imageEvidence[0].id ? overlayResult : undefined}
                    key={item.id}
                  />
                ))}</div>
              </>
            )}
          </section>
          <section className="panel detail-section">
            <div className="panel-heading"><div><h2>AI detection results</h2><p>Existing automated analysis associated with this report</p></div><button className="button button-outline button-small" onClick={refreshAIResults} disabled={aiLoading}><RefreshCw size={13} className={aiLoading ? "spin" : ""} /> Refresh</button></div>
            <div className="ai-review-notice"><ShieldAlert size={16} /><span>AI detections are unconfirmed and require human review. They do not automatically change this report’s status.</span></div>
            {aiLoading ? <LoadingState label="Loading AI results…" /> : aiError ? <ErrorState message={aiError} onRetry={refreshAIResults} /> : aiResults.length > 0 ? (
              <div className="ai-results-list">{aiResults.map((result) => <AIResultCard result={result} key={result.id} />)}</div>
            ) : (
              <>
                {aiStatusError && <div className="analysis-status-warning"><ShieldAlert size={15} />{aiQueueUnavailable ? "Redis-backed AI queue is unavailable. No saved AI result exists; processing status cannot be checked until Redis is restored." : aiStatusError}</div>}
                {activeAIJob ? (
                  <>
                    <div className="processing-state"><span className="button-spinner" /><span>AI job {activeAIJob.status.toLowerCase()} for evidence #{activeAIJob.evidence_id}; no result is persisted yet.</span></div>
                    {aiPollingStopped && <div className="analysis-status-warning"><ShieldAlert size={15} />Automatic checks stopped after one minute. Use Refresh to check again.</div>}
                  </>
                ) : failedAIJob ? (
                  <div className="analysis-status-warning"><ShieldAlert size={15} />AI processing {failedAIJob.status.toLowerCase()} for evidence #{failedAIJob.evidence_id}. No AI result is available.</div>
                ) : completedAIJob ? (
                  <div className="analysis-status-warning"><ShieldAlert size={15} />The AI queue reports completion for evidence #{completedAIJob.evidence_id}, but no result is persisted. Refresh or check backend logs.</div>
                ) : report.report_status === "AI_PROCESSING" && !aiStatusError ? (
                  <div className="analysis-status-warning"><ShieldAlert size={15} />The report is marked AI processing, but no active queue job or saved result was found.</div>
                ) : (
                  <EmptyState title="No AI results available" description="No model result has been stored yet. Results appear after a YOLO worker processes image evidence; no detection is assumed." />
                )}
              </>
            )}
          </section>
          <section className="panel detail-section">
            <div className="panel-heading"><div><h2>Rule-engine check</h2><p>Advisory checks derived from the saved AI detections</p></div><ShieldAlert size={18} className="detail-section-icon" /></div>
            <div className="ai-review-notice"><ShieldAlert size={16} /><span>Rule recommendations are advisory. A human reviewer must make the report decision.</span></div>
            {rulesLoading ? <LoadingState label="Evaluating configured rules…" /> : rulesError ? <ErrorState message={rulesError} onRetry={() => void loadRuleResults()} /> : ruleResults.length > 0 ? (
              <div className="analysis-result-list">
                {ruleResults.map((result, index) => (
                  <RuleEvaluationCard result={result} key={`${result.ai_result_id}-${result.detection_index ?? index}`} />
                ))}
              </div>
            ) : aiResults.length === 0 ? (
              <EmptyState title="Rule check is waiting for AI" description="The rule engine needs a saved model result before it can evaluate this report." />
            ) : (
              <EmptyState title="No rule evaluation available" description="The saved AI result did not contain detections that can be evaluated." />
            )}
          </section>
          <section className="panel detail-section">
            <div className="panel-heading"><div><h2>OCR information</h2><p>Number-plate text saved for this report</p></div><button className="button button-outline button-small" onClick={refreshOCRResults} disabled={ocrLoading}><RefreshCw size={13} className={ocrLoading ? "spin" : ""} /> Refresh</button></div>
            {ocrLoading ? <LoadingState label="Loading OCR results…" /> : ocrError ? <ErrorState message={ocrError} onRetry={refreshOCRResults} /> : (
              <>
                {ocrStatusError && <div className="analysis-status-warning"><ShieldAlert size={15} />{ocrQueueUnavailable ? "Redis-backed OCR queue is unavailable. No saved OCR result exists; processing status cannot be checked until Redis is restored." : ocrStatusError}</div>}
                {ocrResults.length > 0 ? (
                  <div className="analysis-result-list">{ocrResults.map((result) => <OCRResultCard result={result} key={result.id} />)}</div>
                ) : activeOCRJob ? (
                  <>
                    <div className="processing-state"><span className="button-spinner" />OCR job {activeOCRJob.status.toLowerCase()} for evidence #{activeOCRJob.evidence_id}; no result is persisted yet.</div>
                    {ocrPollingStopped && <div className="analysis-status-warning"><ShieldAlert size={15} />Automatic checks stopped after one minute. Use Refresh to check again.</div>}
                  </>
                ) : failedOCRJob ? (
                  <div className="analysis-status-warning"><ShieldAlert size={15} />OCR processing {failedOCRJob.status.toLowerCase()} for evidence #{failedOCRJob.evidence_id}. No OCR result was stored.</div>
                ) : completedOCRJob ? (
                  <div className="analysis-status-warning"><ShieldAlert size={15} />The OCR queue reports completion for evidence #{completedOCRJob.evidence_id}, but no result is persisted. Refresh or check backend logs.</div>
                ) : (
                  <EmptyState title="No OCR results recorded" description="No number-plate text has been extracted and saved for this report." />
                )}
              </>
            )}
          </section>
        </div>
        <aside className="detail-side">
          <section className="panel review-card">
            <div className="review-card-title"><div className="review-icon"><FileClock size={17} /></div><div><h2>Review decision</h2><p>Choose an allowed next step</p></div></div>
            <div className="decision-summary"><span>Current status</span><StatusBadge status={report.report_status} /></div>
            {ruleResults.length > 0 && (
              <div className="review-ai-summary">
                <strong>AI-assisted review guidance</strong>
                <span>{reviewGuidance.length > 0 ? reviewGuidance.join(" · ") : "No rule recommendation"}</span>
                <small>Review the detections and evidence before starting the human review.</small>
              </div>
            )}
            <label className="remarks-label" htmlFor="review-remarks">Remarks <span>· optional</span></label>
            <textarea id="review-remarks" rows={4} value={remarks} onChange={(event) => setRemarks(event.target.value)} placeholder="Add context for this status update…" disabled={Boolean(savingStatus)} />
            {actions.length ? (
              <div className="decision-actions">
                {actions.map((action) => <button key={action.status} className={`button ${action.tone}`} disabled={Boolean(savingStatus)} onClick={() => void performAction(action)}>
                  {savingStatus === action.status ? <span className="button-spinner" /> : action.status === "ACCEPTED" ? <CheckCircle2 size={16} /> : action.status === "REJECTED" ? <ShieldAlert size={16} /> : <ArrowRight size={16} />}
                  {savingStatus === action.status ? "Saving…" : action.label}
                </button>)}
              </div>
            ) : <div className="terminal-state"><CheckCircle2 size={17} /><span>No further status transitions are available for this report.</span></div>}
            <div className="decision-footnote"><ShieldAlert size={14} /> Status transitions are validated by the server.</div>
          </section>
          <section className="panel report-meta">
            <strong>Report metadata</strong><div><span>Report ID</span><b>#RPT-{report.id}</b></div><div><span>Citizen ID</span><b>{report.citizen_id}</b></div><div><span>Location coordinates</span><b>{report.latitude.toFixed(3)}, {report.longitude.toFixed(3)}</b></div>
          </section>
        </aside>
      </div>
    </>
  );
}

function RuleEvaluationCard({ result }: { result: RuleEvaluation }) {
  return (
    <article className="analysis-result-card">
      <div className="analysis-result-title">
        <strong>{result.violation.replace(/_/g, " ")}</strong>
        <StatusBadge status={result.evaluation_status} />
      </div>
      <div className="analysis-result-fields">
        <DetailField label="Model confidence" value={`${(result.confidence_score * 100).toFixed(1)}%`} />
        <DetailField label="Rule advisory" value={result.suggestion?.replace(/_/g, " ") || "No recommendation"} />
        <DetailField label="Review requirement" value={result.needs_review ? "Human review required" : "No review flag"} />
        <DetailField label="Review reason" value={result.reason || "No additional reason"} />
      </div>
    </article>
  );
}

function OCRResultCard({ result }: { result: OCRResult }) {
  return (
    <article className="analysis-result-card">
      <div className="analysis-result-title">
        <strong>Saved OCR result #{result.id}</strong>
        <StatusBadge status={result.processing_status} />
      </div>
      <div className="analysis-result-fields">
        <DetailField label="Extracted number plate" value={result.number_plate_text || "No plate text extracted"} mono />
        <DetailField label="Confidence" value={`${(result.confidence_score * 100).toFixed(1)}%`} />
        <DetailField label="Review requirement" value={result.needs_review ? "Human review required" : "No review flag"} />
        <DetailField label="OCR engine" value={result.engine_version || "Not provided"} />
      </div>
    </article>
  );
}

function AIResultCard({ result }: { result: AIResult }) {
  const status = result.processing_status.toUpperCase();
  const detections = detectionsForResult(result);
  return (
    <article className="ai-result-card">
      <div className="ai-result-heading"><strong>{aiResultTitle(result, detections).replace(/_/g, " ")}</strong><StatusBadge status={status} /></div>
      <div className="ai-result-fields">
        <DetailField label="Model version" value={result.model_version || "Not provided"} />
        <DetailField label="Confidence" value={`${(result.confidence_score * 100).toFixed(1)}%`} />
        <DetailField label="Review status" value={result.needs_review ? "Human review required" : "No review flag set"} />
      </div>
      {detections.length > 0 ? (
        <div className="ai-detections">
          {detections.map((detection, index) => (
            <div className="ai-detection-row" key={`${detection.violation}-${index}`}>
              <strong>{detection.violation.replace(/_/g, " ")}</strong>
              <DetailField label="Confidence" value={`${(detection.confidence * 100).toFixed(1)}%`} />
              <DetailField label="Bounding box" value={detection.bbox.length ? detection.bbox.map((coordinate) => coordinate.toFixed(2)).join(", ") : "Not available"} mono />
              <DetailField label="Review status" value={detection.needs_review ? "Human review required" : "Review flag not set"} />
            </div>
          ))}
        </div>
      ) : (
        <p className="analysis-no-detections">{noDetectionMessage(result, detections)}</p>
      )}
    </article>
  );
}

function DetailField({ label, value, mono = false }: { label: string; value: ReactNode; mono?: boolean }) {
  return <div className="detail-field"><span>{label}</span><strong className={mono ? "mono-value" : ""}>{value}</strong></div>;
}
