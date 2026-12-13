import { Activity, AlertTriangle, ClipboardList, RefreshCw, Shield } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router-dom";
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
} from "../api";
import { EmptyState, ErrorState, LoadingState, PageHeading, StatusBadge } from "../components/Shared";
import { EvidenceCard } from "../components/EvidencePreview";
import { aiResultTitle, detectionsForResult, noDetectionMessage } from "../utils/aiResults";
import type { AIDetection, AIJobStatus, AIResult, Evidence, OCRJobStatus, OCRResult, Report, RuleEvaluation } from "../types";

const PROCESSING_POLL_INTERVAL_MS = 5000;
const MAX_PROCESSING_POLLS = 12;

type AnalysisKind = "ai" | "ocr" | "rules";

interface PageDefinition {
  kind: AnalysisKind;
  title: string;
  eyebrow: string;
  subtitle: string;
  icon: typeof Activity;
}

const pageDefinitions: Record<AnalysisKind, PageDefinition> = {
  ai: {
    kind: "ai",
    title: "AI Analysis",
    eyebrow: "INTELLIGENCE",
    subtitle: "View persisted YOLO detection results for a selected report.",
    icon: Activity,
  },
  ocr: {
    kind: "ocr",
    title: "OCR Analysis",
    eyebrow: "INTELLIGENCE",
    subtitle: "View persisted number-plate OCR results and worker status.",
    icon: ClipboardList,
  },
  rules: {
    kind: "rules",
    title: "Rule Engine",
    eyebrow: "ADVISORY REVIEW",
    subtitle: "View advisory rule evaluations for saved AI detections.",
    icon: Shield,
  },
};

function messageOf(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback;
}

function queueStatusMessage(error: unknown, processor: "AI" | "OCR"): string {
  if (error instanceof ApiError && error.status === 503) {
    return `Redis-backed ${processor} queue is unavailable. No saved ${processor} result exists; processing status cannot be checked until Redis is restored.`;
  }
  return messageOf(error, `${processor} queue status is unavailable.`);
}

export function AIAnalysisPage() {
  return <AnalysisPage definition={pageDefinitions.ai} />;
}

export function OCRAnalysisPage() {
  return <AnalysisPage definition={pageDefinitions.ocr} />;
}

export function RuleEnginePage() {
  return <AnalysisPage definition={pageDefinitions.rules} />;
}

function AnalysisPage({ definition }: { definition: PageDefinition }) {
  const [searchParams, setSearchParams] = useSearchParams();
  const rawReportId = searchParams.get("reportId");
  const requestedReportId = Number(rawReportId);
  const selectedReportId = Number.isInteger(requestedReportId) && requestedReportId > 0
    ? requestedReportId
    : null;
  const [reports, setReports] = useState<Report[]>([]);
  const [reportsLoading, setReportsLoading] = useState(true);
  const [reportsError, setReportsError] = useState<string | null>(null);
  const [reportIdDraft, setReportIdDraft] = useState("");
  const [selectionError, setSelectionError] = useState<string | null>(null);
  const [selectedReport, setSelectedReport] = useState<Report | null>(null);
  const [reportLoading, setReportLoading] = useState(false);
  const [reportError, setReportError] = useState<string | null>(null);
  const [aiResults, setAIResults] = useState<AIResult[]>([]);
  const [aiStatus, setAIStatus] = useState<AIJobStatus | null>(null);
  const [ocrResults, setOCRResults] = useState<OCRResult[]>([]);
  const [ocrStatus, setOCRStatus] = useState<OCRJobStatus | null>(null);
  const [ruleResults, setRuleResults] = useState<RuleEvaluation[]>([]);
  const [evidence, setEvidence] = useState<Evidence[]>([]);
  const [evidenceLoading, setEvidenceLoading] = useState(false);
  const [evidenceError, setEvidenceError] = useState<string | null>(null);
  const [resultsLoading, setResultsLoading] = useState(false);
  const [resultsError, setResultsError] = useState<string | null>(null);
  const [statusError, setStatusError] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [pollingStopped, setPollingStopped] = useState(false);
  const pollAttempts = useRef(0);

  useEffect(() => {
    let active = true;
    setReportsLoading(true);
    setReportsError(null);
    void getReports({ page: 1, pageSize: 100 })
      .then((result) => {
        if (active) setReports(result.items);
      })
      .catch((cause: unknown) => {
        if (active) setReportsError(messageOf(cause, "Unable to load reports."));
      })
      .finally(() => {
        if (active) setReportsLoading(false);
      });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    let active = true;
    setSelectedReport(null);
    setReportError(null);
    setReportLoading(Boolean(selectedReportId));
    if (!selectedReportId) {
      setReportLoading(false);
      return () => { active = false; };
    }

    const listedReport = reports.find((report) => report.id === selectedReportId);
    const loadReport = listedReport
      ? Promise.resolve(listedReport)
      : getReport(selectedReportId);
    void loadReport
      .then((report) => {
        if (active) setSelectedReport(report);
      })
      .catch((cause: unknown) => {
        if (active) setReportError(messageOf(cause, "Unable to load the selected report."));
      })
      .finally(() => {
        if (active) setReportLoading(false);
      });
    return () => { active = false; };
  }, [reports, selectedReportId]);

  useEffect(() => {
    let active = true;
    setAIResults([]);
    setAIStatus(null);
    setOCRResults([]);
    setOCRStatus(null);
    setRuleResults([]);
    setEvidence([]);
    setEvidenceError(null);
    setEvidenceLoading(false);
    setResultsError(null);
    setStatusError(null);
    if (!selectedReportId || selectedReport?.id !== selectedReportId) {
      setResultsLoading(false);
      return () => { active = false; };
    }
    const reportId = selectedReportId;

    setResultsLoading(true);
    async function loadResults() {
      if (definition.kind === "ai") {
        let results: AIResult[] = [];
        setEvidenceLoading(true);
        try {
          const [resultOutcome, evidenceOutcome] = await Promise.allSettled([
            getAIResults(reportId),
            getReportEvidence(reportId),
          ]);
          if (resultOutcome.status === "rejected") throw resultOutcome.reason;
          if (!active) return;
          results = resultOutcome.value;
          setAIResults(results);
          if (evidenceOutcome.status === "fulfilled") setEvidence(evidenceOutcome.value);
          else setEvidenceError(messageOf(evidenceOutcome.reason, "Unable to load report evidence."));
        } finally {
          if (active) setEvidenceLoading(false);
        }
        if (results.length === 0) {
          try {
            const status = await getAIJobStatus(reportId);
            if (active) setAIStatus(status);
          } catch (cause) {
            if (active) setStatusError(queueStatusMessage(cause, "AI"));
          }
        }
      } else if (definition.kind === "ocr") {
        const results = await getOCRResults(reportId);
        if (!active) return;
        setOCRResults(results);
        if (results.length === 0) {
          try {
            const status = await getOCRJobStatus(reportId);
            if (active) setOCRStatus(status);
          } catch (cause) {
            if (active) setStatusError(queueStatusMessage(cause, "OCR"));
          }
        }
      } else {
        const results = await getRuleResults(reportId);
        if (active) setRuleResults(results);
      }
    }
    void loadResults()
      .catch((cause: unknown) => {
        if (active) setResultsError(messageOf(cause, "Unable to load analysis results."));
      })
      .finally(() => {
        if (active) setResultsLoading(false);
      });
    return () => { active = false; };
  }, [definition.kind, refreshKey, selectedReport, selectedReportId]);

  useEffect(() => {
    pollAttempts.current = 0;
    setPollingStopped(false);
  }, [definition.kind, selectedReportId]);

  useEffect(() => {
    if (
      definition.kind === "rules" ||
      !selectedReportId ||
      resultsLoading ||
      resultsError ||
      statusError ||
      pollingStopped
    ) {
      return;
    }
    const jobs = definition.kind === "ai" ? aiStatus?.jobs : ocrStatus?.jobs;
    if (!jobs?.some((job) => job.status === "QUEUED" || job.status === "PROCESSING")) {
      return;
    }
    if (pollAttempts.current >= MAX_PROCESSING_POLLS) {
      setPollingStopped(true);
      return;
    }
    const timeoutId = window.setTimeout(() => {
      pollAttempts.current += 1;
      setRefreshKey((current) => current + 1);
    }, PROCESSING_POLL_INTERVAL_MS);
    return () => window.clearTimeout(timeoutId);
  }, [
    aiStatus,
    definition.kind,
    ocrStatus,
    pollingStopped,
    resultsError,
    resultsLoading,
    selectedReportId,
    statusError,
  ]);

  function chooseReport(value: string) {
    setSelectionError(null);
    if (!value) {
      setSearchParams({});
      return;
    }
    setSearchParams({ reportId: value });
  }

  function openReportById(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const parsedId = Number(reportIdDraft.trim());
    if (!Number.isInteger(parsedId) || parsedId < 1) {
      setSelectionError("Enter a valid positive report ID.");
      return;
    }
    chooseReport(String(parsedId));
  }

  function refreshAnalysis() {
    pollAttempts.current = 0;
    setPollingStopped(false);
    setRefreshKey((current) => current + 1);
  }

  const Icon = definition.icon;
  return (
    <>
      <PageHeading
        eyebrow={definition.eyebrow}
        title={definition.title}
        subtitle={definition.subtitle}
        action={<Icon size={19} className="detail-section-icon" />}
      />
      <section className="panel analysis-selector">
        <div className="panel-heading">
          <div><h2>Select report</h2><p>Results are fetched from the authenticated report APIs.</p></div>
          {selectedReport && <Link className="text-link" to={`/reports/${selectedReport.id}`}>Open report #{selectedReport.id}</Link>}
        </div>
        {reportsError && <ErrorState message={reportsError} />}
        <div className="analysis-selector-controls">
          <label className="filter-box">
            <span>Recent reports</span>
            <select
              aria-label="Select report"
              value={selectedReportId ? String(selectedReportId) : ""}
              onChange={(event) => chooseReport(event.target.value)}
              disabled={reportsLoading}
            >
              <option value="">{reportsLoading ? "Loading reports…" : "Select a report"}</option>
              {reports.map((report) => (
                <option key={report.id} value={report.id}>
                  #RPT-{report.id} · {report.report_status}
                </option>
              ))}
              {selectedReportId && !reports.some((report) => report.id === selectedReportId) && selectedReport && (
                <option value={selectedReport.id}>#RPT-{selectedReport.id} · {selectedReport.report_status}</option>
              )}
            </select>
          </label>
          <form className="analysis-report-lookup" onSubmit={openReportById}>
            <label htmlFor="analysis-report-id">Or enter report ID</label>
            <div>
              <input
                id="analysis-report-id"
                inputMode="numeric"
                value={reportIdDraft}
                onChange={(event) => setReportIdDraft(event.target.value)}
                placeholder="Report ID"
              />
              <button className="button button-outline button-small" type="submit">Open</button>
            </div>
          </form>
        </div>
        {selectionError && <p className="analysis-inline-error">{selectionError}</p>}
        {rawReportId && !selectedReportId && <p className="analysis-inline-error">The report ID in the address is invalid.</p>}
      </section>

      {reportLoading && <LoadingState label="Loading selected report…" />}
      {reportError && <ErrorState message={reportError} />}
      {selectedReport && !reportLoading && (
        <section className="panel analysis-results">
          <div className="panel-heading">
            <div><h2>Report #RPT-{selectedReport.id}</h2><p>Current report status: <StatusBadge status={selectedReport.report_status} /></p></div>
            <button
              className="button button-outline button-small"
              onClick={refreshAnalysis}
              disabled={resultsLoading}
            >
              <RefreshCw size={13} className={resultsLoading ? "spin" : ""} /> Refresh
            </button>
          </div>
          {resultsError && <ErrorState message={resultsError} onRetry={refreshAnalysis} />}
          {statusError && <div className="analysis-status-warning"><AlertTriangle size={15} />{statusError}</div>}
          {resultsLoading ? <LoadingState label="Loading saved results…" /> : resultsError ? null : (
            <AnalysisContent
              definition={definition}
              report={selectedReport}
              aiResults={aiResults}
              aiStatus={aiStatus}
              ocrResults={ocrResults}
              ocrStatus={ocrStatus}
              ruleResults={ruleResults}
              pollingStopped={pollingStopped}
              evidence={evidence}
              evidenceLoading={evidenceLoading}
              evidenceError={evidenceError}
            />
          )}
        </section>
      )}
      {!selectedReportId && !reportsLoading && !reportsError && (
        <EmptyState title="Select a report to begin" description="Choose a recent report or enter its ID to view its saved analysis." />
      )}
    </>
  );
}

function AnalysisContent({
  definition,
  report,
  aiResults,
  aiStatus,
  ocrResults,
  ocrStatus,
  ruleResults,
  pollingStopped,
  evidence,
  evidenceLoading,
  evidenceError,
}: {
  definition: PageDefinition;
  report: Report;
  aiResults: AIResult[];
  aiStatus: AIJobStatus | null;
  ocrResults: OCRResult[];
  ocrStatus: OCRJobStatus | null;
  ruleResults: RuleEvaluation[];
  pollingStopped: boolean;
  evidence: Evidence[];
  evidenceLoading: boolean;
  evidenceError: string | null;
}) {
  if (definition.kind === "ai") {
    const imageEvidence = evidence.filter((item) =>
      item.file_type === "image/jpeg" || item.file_type === "image/png",
    );
    const overlayResult = imageEvidence.length === 1 && aiResults.length > 0
      ? aiResults[aiResults.length - 1]
      : undefined;
    let resultState: ReactNode;
    if (aiResults.length === 0) {
      const jobs = aiStatus?.jobs ?? [];
      const activeJob = jobs.find((job) => job.status === "QUEUED" || job.status === "PROCESSING");
      const failedJob = jobs.find((job) => job.status === "FAILED" || job.status === "DEAD_LETTER");
      const completedJob = jobs.find((job) => job.status === "COMPLETED" || job.status === "NEEDS_REVIEW");
      if (activeJob) {
        resultState = (
          <>
            <div className="processing-state"><span className="button-spinner" />AI job {activeJob.status.toLowerCase()} for evidence #{activeJob.evidence_id}; no result is persisted yet.</div>
            {pollingStopped && <div className="analysis-status-warning"><AlertTriangle size={15} />Automatic checks stopped after one minute. Use Refresh to check again.</div>}
          </>
        );
      } else if (failedJob) {
        resultState = <div className="analysis-status-warning"><AlertTriangle size={15} />AI processing {failedJob.status.toLowerCase()} for evidence #{failedJob.evidence_id}. No result is available.</div>;
      } else if (completedJob) {
        resultState = <div className="analysis-status-warning"><AlertTriangle size={15} />The AI queue reports completion for evidence #{completedJob.evidence_id}, but no result is persisted. Refresh or check backend logs.</div>;
      } else if (report.report_status === "AI_PROCESSING") {
        resultState = aiStatus === null
          ? <div className="analysis-status-warning"><AlertTriangle size={15} />The report is marked AI processing, but the queue status could not be confirmed. No AI result is persisted.</div>
          : <div className="analysis-status-warning"><AlertTriangle size={15} />The report is marked AI processing, but no active queue job or saved result was found. Refresh after checking the AI worker.</div>;
      } else {
        resultState = <EmptyState title="No AI results recorded" description={pollingStopped ? "Automatic checks stopped after one minute. Refresh to check again; no detection is assumed." : "This report has no persisted AI result. No detection is assumed."} />;
      }
    } else {
      resultState = (
        <>
          <div className="ai-review-notice"><AlertTriangle size={16} /><span>AI detections are unconfirmed and require human review. They do not automatically change the report status.</span></div>
          <div className="ai-results-list">{aiResults.map((result) => <AIResultCard key={result.id} result={result} />)}</div>
        </>
      );
    }
    return (
      <>
        <section className="analysis-evidence-section">
          <div className="analysis-evidence-heading"><h3>Uploaded evidence</h3><span>Original files are preserved</span></div>
          {evidenceLoading ? <LoadingState label="Loading report evidence…" /> : evidenceError ? <ErrorState message={evidenceError} /> : evidence.length === 0 ? (
            <EmptyState title="No evidence available" description="This report has no uploaded evidence to display." />
          ) : (
            <>
              {imageEvidence.length > 1 && aiResults.length > 0 && (
                <div className="analysis-status-warning">
                  <AlertTriangle size={15} />
                  Saved AI results do not identify their evidence file, so boxes are not overlaid on multiple images to avoid misattribution.
                </div>
              )}
              <div className="evidence-grid">
                {evidence.map((item) => (
                  <EvidenceCard
                    evidence={item}
                    result={overlayResult && item.id === imageEvidence[0]?.id ? overlayResult : undefined}
                    key={item.id}
                  />
                ))}
              </div>
            </>
          )}
        </section>
        {resultState}
      </>
    );
  }

  if (definition.kind === "ocr") {
    if (ocrResults.length === 0) {
      const jobs = ocrStatus?.jobs ?? [];
      const activeJob = jobs.find((job) => job.status === "QUEUED" || job.status === "PROCESSING");
      const failedJob = jobs.find((job) => job.status === "FAILED" || job.status === "DEAD_LETTER");
      if (activeJob) {
        return (
          <>
            <div className="processing-state"><span className="button-spinner" />OCR job {activeJob.status.toLowerCase()} for evidence #{activeJob.evidence_id}.</div>
            {pollingStopped && <div className="analysis-status-warning"><AlertTriangle size={15} />Automatic checks stopped after one minute. Use Refresh to check again.</div>}
          </>
        );
      }
      if (failedJob) {
        return <div className="analysis-status-warning"><AlertTriangle size={15} />OCR processing {failedJob.status.toLowerCase()} for evidence #{failedJob.evidence_id}. No OCR result was stored.</div>;
      }
      const completedJob = jobs.find((job) => job.status === "COMPLETED" || job.status === "NEEDS_REVIEW");
      if (completedJob) {
        return <div className="analysis-status-warning"><AlertTriangle size={15} />The OCR queue reports completion for evidence #{completedJob.evidence_id}, but no result is persisted. Refresh or check backend logs.</div>;
      }
      return <EmptyState title="No OCR results recorded" description={pollingStopped ? "Automatic checks stopped after one minute. Refresh to check again; no number-plate text has been persisted." : "No number-plate text has been persisted for this report."} />;
    }
    return <div className="analysis-result-list">{ocrResults.map((result) => <OCRResultCard key={result.id} result={result} />)}</div>;
  }

  if (ruleResults.length === 0) {
    return <EmptyState title="No rule evaluation available" description="A saved AI detection is required before the existing rule evaluator can return an advisory." />;
  }
  return (
    <>
      <div className="ai-review-notice"><Shield size={16} /><span>Rule output is advisory only. It is not a legal decision; the authorized RTO reviewer makes the final decision.</span></div>
      <div className="analysis-result-list">{ruleResults.map((result, index) => <RuleResultCard key={`${result.ai_result_id}-${result.detection_index ?? index}`} result={result} />)}</div>
    </>
  );
}

function AIResultCard({ result }: { result: AIResult }) {
  const detections = detectionsForResult(result);
  return (
    <article className="ai-result-card">
      <div className="ai-result-heading"><strong>{aiResultTitle(result, detections).replace(/_/g, " ")}</strong><StatusBadge status={result.processing_status} /></div>
      <div className="ai-result-fields">
        <AnalysisField label="Model version" value={result.model_version || "Not provided"} />
        <AnalysisField label="Review status" value={result.needs_review ? "Human review required" : "No review flag set"} />
      </div>
      {detections.length > 0 ? (
        <div className="analysis-detections">
          {detections.map((detection, index) => <AIDetectionRow key={`${detection.violation}-${index}`} detection={detection} />)}
        </div>
      ) : <p className="analysis-no-detections">{noDetectionMessage(result, detections)}</p>}
    </article>
  );
}

function AIDetectionRow({ detection }: { detection: AIDetection }) {
  return (
    <div className="analysis-detection-row">
      <strong>{detection.violation.replace(/_/g, " ")}</strong>
      <AnalysisField label="Confidence" value={`${(detection.confidence * 100).toFixed(1)}%`} />
      <AnalysisField label="Bounding box" value={formatBox(detection.bbox)} mono />
      <AnalysisField label="Review status" value={detection.needs_review ? "Human review required" : "Review flag not set"} />
    </div>
  );
}

function OCRResultCard({ result }: { result: OCRResult }) {
  return (
    <article className="analysis-result-card">
      <div className="analysis-result-title"><strong>OCR result #{result.id}</strong><StatusBadge status={result.processing_status} /></div>
      <div className="analysis-result-fields">
        <AnalysisField label="Extracted number plate" value={result.number_plate_text || "No plate text extracted"} mono />
        <AnalysisField label="Confidence" value={`${(result.confidence_score * 100).toFixed(1)}%`} />
        <AnalysisField label="Review status" value={result.needs_review ? "Human review required" : "No review flag set"} />
        <AnalysisField label="Engine version" value={result.engine_version || "Not provided"} />
        <AnalysisField label="Raw OCR text" value={result.raw_text || "No text returned"} mono />
      </div>
    </article>
  );
}

function RuleResultCard({ result }: { result: RuleEvaluation }) {
  return (
    <article className="analysis-result-card">
      <div className="analysis-result-title">
        <strong>{result.violation.replace(/_/g, " ")}</strong>
        <StatusBadge status={result.evaluation_status} />
      </div>
      <div className="analysis-result-fields">
        <AnalysisField label="Confidence" value={`${(result.confidence_score * 100).toFixed(1)}%`} />
        <AnalysisField label="Review requirement" value={result.needs_review ? "Human review required" : "Review flag not set"} />
        <AnalysisField label="Applicable rule advisory" value={result.suggestion || "No rule suggestion returned"} />
        <AnalysisField label="Review reason" value={result.reason || "No reason provided"} />
        <AnalysisField label="Bounding box" value={formatBox(result.bbox)} mono />
      </div>
    </article>
  );
}

function AnalysisField({ label, value, mono = false }: { label: string; value: ReactNode; mono?: boolean }) {
  return (
    <div className="detail-field">
      <span>{label}</span>
      <strong className={mono ? "mono-value" : ""}>{value}</strong>
    </div>
  );
}

function formatBox(box: number[] | null): string {
  return box ? box.map((coordinate) => coordinate.toFixed(2)).join(", ") : "Not available";
}
