import {
  ArrowDownRight,
  ArrowRight,
  ArrowUpRight,
  BarChart3,
  CalendarDays,
  CheckCircle2,
  CircleAlert,
  Clock3,
  FileClock,
  FileText,
  RefreshCw,
  ShieldCheck,
  SlidersHorizontal,
  Sun,
  Moon,
  Users,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getAdminAnalytics, getDashboardSummary, getReports } from "../api";
import { useAuth } from "../auth";
import { initials } from "../components/AdminLayout";
import { EmptyState, ErrorState, LoadingState, PageHeading, StatusBadge } from "../components/Shared";
import type { AdminAnalytics, DashboardSummary, Report } from "../types";

const statusOrder = ["SUBMITTED", "UNDER_REVIEW", "ACCEPTED", "REJECTED", "AI_PROCESSING", "AI_COMPLETED", "NEEDS_REVIEW", "CLOSED"];

function countFor(summary: DashboardSummary | null, status: string): number {
  return summary?.by_status?.[status] ?? 0;
}

function formatDate(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "Date unavailable"
    : new Intl.DateTimeFormat("en-IN", { day: "2-digit", month: "short", year: "numeric" }).format(date);
}

export function DashboardPage() {
  const { user } = useAuth();
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [reports, setReports] = useState<Report[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [stats, recent] = await Promise.all([
        getDashboardSummary(),
        getReports({ page: 1, pageSize: 5 }),
      ]);
      setSummary(stats);
      setReports(recent.items);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to load dashboard data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const kpis = [
    { label: "Total reports", value: summary?.total_reports, icon: FileText, color: "orange", sub: "All submissions" },
    { label: "Pending reports", value: countFor(summary, "SUBMITTED"), icon: Clock3, color: "blue", sub: "Awaiting review" },
    { label: "Under review", value: countFor(summary, "UNDER_REVIEW"), icon: FileClock, color: "amber", sub: "Being assessed" },
    { label: "Approved reports", value: countFor(summary, "ACCEPTED"), icon: CheckCircle2, color: "green", sub: "Accepted by RTO" },
    { label: "Rejected reports", value: countFor(summary, "REJECTED"), icon: CircleAlert, color: "red", sub: "Not approved" },
  ];

  return (
    <>
      <PageHeading
        eyebrow="OVERVIEW"
        title={`Good day, ${firstName(user?.full_name)}.`}
        subtitle="Here’s the latest view of your traffic report operations."
        action={<button className="button button-outline" onClick={() => void load()} disabled={loading}><RefreshCw size={15} className={loading ? "spin" : ""} /> Refresh</button>}
      />
      <div className="welcome-strip">
        <div className="welcome-icon"><ShieldCheck size={19} /></div>
        <div><strong>RTO operations at a glance</strong><span>Live figures from your secured reporting system</span></div>
        <span className="live-tag"><i /> LIVE DATA</span>
      </div>
      {error && <ErrorState message={error} onRetry={() => void load()} />}
      {loading && !summary ? <LoadingState label="Loading your dashboard…" /> : (
        <>
          <section className="kpi-grid" aria-label="Report statistics">
            {kpis.map(({ label, value, icon: Icon, color, sub }) => (
              <article className="kpi-card" key={label}>
                <div className={`kpi-icon kpi-${color}`}><Icon size={19} /></div>
                <div className="kpi-label">{label}</div>
                <div className="kpi-value">{error ? "—" : (value ?? 0).toLocaleString("en-IN")}</div>
                <div className="kpi-sub">{sub}</div>
              </article>
            ))}
          </section>
          <div className="dashboard-grid">
            <section className="panel recent-panel">
              <div className="panel-heading">
                <div><h2>Recent reports</h2><p>Latest submissions received by the system</p></div>
                <Link to="/reports" className="text-link">View all <ArrowRight size={15} /></Link>
              </div>
              {loading && reports.length === 0 ? <LoadingState /> : reports.length === 0 ? (
                <EmptyState title="No reports yet" description="New submissions will appear here when available." />
              ) : (
                <div className="table-scroll"><table className="data-table">
                  <thead><tr><th>Report</th><th>Violation</th><th>Vehicle</th><th>Submitted</th><th>Status</th><th /></tr></thead>
                  <tbody>{reports.map((report) => <tr key={report.id}>
                    <td><Link className="report-id" to={`/reports/${report.id}`}>#RPT-{report.id}</Link><small className="table-sub">Citizen #{report.citizen_id}</small></td>
                    <td>{report.violation_type || "Unspecified"}</td>
                    <td>{report.vehicle_number || "—"}</td>
                    <td>{formatDate(report.submitted_at)}</td>
                    <td><StatusBadge status={report.report_status} /></td>
                    <td><Link className="row-action" to={`/reports/${report.id}`} aria-label={`View report ${report.id}`}><ArrowRight size={16} /></Link></td>
                  </tr>)}</tbody>
                </table></div>
              )}
              {error && reports.length > 0 && <div className="inline-warning">The recent-report list may be incomplete: {error}</div>}
            </section>
            <section className="panel status-panel">
              <div className="panel-heading"><div><h2>Reports by status</h2><p>Live distribution</p></div><div className="mini-chart-icon"><BarChart3 size={17} /></div></div>
              {summary && !error ? (
                <div className="status-chart">
                  {statusOrder.filter((status) => countFor(summary, status) > 0).length === 0 ? (
                    <EmptyState title="No status data" description="There are no reports to chart yet." />
                  ) : statusOrder.filter((status) => countFor(summary, status) > 0).map((status) => {
                    const count = countFor(summary, status);
                    const percent = summary.total_reports ? (count / summary.total_reports) * 100 : 0;
                    return <div className="chart-row" key={status}>
                      <div className="chart-label"><span>{status.replace(/_/g, " ")}</span><strong>{count}</strong></div>
                      <div className="bar-track"><span className={`bar-fill bar-${status.toLowerCase()}`} style={{ width: `${Math.max(percent, 3)}%` }} /></div>
                    </div>;
                  })}
                  <div className="chart-footnote">Source: admin dashboard summary API</div>
                </div>
              ) : error ? <div className="chart-unavailable"><CircleAlert size={18} /><span>Live status data is unavailable.</span></div> : <LoadingState />}
            </section>
          </div>
          <section className="panel workflow-panel">
            <div className="panel-heading"><div><h2>Review workflow</h2><p>Move reports through verified review stages</p></div><Link to="/review-queue" className="text-link">Open queue <ArrowRight size={15} /></Link></div>
            <div className="workflow-steps">
              <div className="workflow-step"><span className="workflow-number">01</span><div><strong>New submission</strong><small>Review report details and evidence availability</small></div><ArrowRight size={16} /></div>
              <div className="workflow-step"><span className="workflow-number blue-number">02</span><div><strong>Under review</strong><small>Assess the information provided by the citizen</small></div><ArrowRight size={16} /></div>
              <div className="workflow-step"><span className="workflow-number green-number">03</span><div><strong>Decision recorded</strong><small>Approve or reject with an optional remark</small></div><CheckCircle2 size={17} /></div>
            </div>
          </section>
        </>
      )}
    </>
  );
}

export function AnalyticsPage() {
  const [analytics, setAnalytics] = useState<AdminAnalytics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try { setAnalytics(await getAdminAnalytics()); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Unable to load analytics."); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { void load(); }, [load]);
  const maxDailyReports = Math.max(
    1,
    ...(analytics?.reports_over_time.map(({ count }) => count) ?? []),
  );
  const processingMetrics = analytics ? [
    { label: "AI", summary: analytics.ai_processing },
    { label: "OCR", summary: analytics.ocr_processing },
  ] : [];

  return (
    <>
      <PageHeading eyebrow="INSIGHTS" title="Analytics" subtitle="Verified aggregate counts available from the backend." action={<button className="button button-outline" onClick={() => void load()} disabled={loading}><RefreshCw size={15} className={loading ? "spin" : ""} /> Refresh data</button>} />
      {error && <ErrorState message={error} onRetry={() => void load()} />}
      {loading ? <LoadingState label="Loading analytics…" /> : analytics && (
        <>
          <div className="analytics-summary">
            <div className="panel analytics-total"><span>Total reports</span><strong>{analytics.total_reports.toLocaleString("en-IN")}</strong><small>All statuses included</small></div>
            <div className="panel analytics-note"><div className="note-icon"><SlidersHorizontal size={18} /></div><div><strong>Verified live aggregates</strong><p>Category, daily, processing, and review figures come from records currently stored by the backend. No sample values are used.</p></div></div>
          </div>
          <div className="panel analytics-panel">
            <div className="panel-heading"><div><h2>Report status distribution</h2><p>Counts returned directly by the admin summary endpoint</p></div><div className="mini-chart-icon"><BarChart3 size={17} /></div></div>
            {Object.entries(analytics.by_status).length === 0 ? <EmptyState title="No reports found" description="Status breakdown will appear after reports are submitted." /> : (
              <div className="analytics-status-list">{Object.entries(analytics.by_status).sort(([a], [b]) => a.localeCompare(b)).map(([status, count]) => {
                const percent = analytics.total_reports ? (count / analytics.total_reports) * 100 : 0;
                return <div className="analytics-status" key={status}><div className="analytics-status-head"><StatusBadge status={status} /><span><strong>{count.toLocaleString("en-IN")}</strong><small>{percent.toFixed(1)}% of total</small></span></div><div className="bar-track"><span className="bar-fill" style={{ width: `${Math.max(percent, count ? 2 : 0)}%` }} /></div></div>;
              })}</div>
            )}
          </div>
          <div className="analytics-detail-grid">
            <section className="panel analytics-detail-card">
              <div className="panel-heading"><div><h2>Violation categories</h2><p>Reported categories from stored submissions</p></div><div className="mini-chart-icon"><BarChart3 size={17} /></div></div>
              {analytics.categories.length === 0 ? <EmptyState title="No category data" description="Categories will appear when reports are submitted." /> : (
                <div className="analytics-metric-list">{analytics.categories.map(({ category, count }) => {
                  const percent = analytics.total_reports ? (count / analytics.total_reports) * 100 : 0;
                  return <div className="analytics-metric-row" key={category}>
                    <div className="analytics-metric-copy"><span>{category.replace(/_/g, " ")}</span><strong>{count.toLocaleString("en-IN")}</strong></div>
                    <div className="bar-track"><span className="bar-fill" style={{ width: `${Math.max(percent, 2)}%` }} /></div>
                  </div>;
                })}</div>
              )}
            </section>
            <section className="panel analytics-detail-card">
              <div className="panel-heading"><div><h2>Reports over time</h2><p>Daily submissions in the last 30 days</p></div><CalendarDays size={18} className="detail-heading-icon" /></div>
              {analytics.reports_over_time.length === 0 ? <EmptyState title="No recent reports" description="No submissions were recorded during the last 30 days." /> : (
                <div className="analytics-metric-list">{analytics.reports_over_time.map(({ date, count }) => (
                  <div className="analytics-metric-row" key={date}>
                    <div className="analytics-metric-copy"><span>{formatDate(date)}</span><strong>{count.toLocaleString("en-IN")}</strong></div>
                    <div className="bar-track"><span className="bar-fill" style={{ width: `${Math.max((count / maxDailyReports) * 100, 2)}%` }} /></div>
                  </div>
                ))}</div>
              )}
            </section>
            <section className="panel analytics-detail-card">
              <div className="panel-heading"><div><h2>AI / OCR processing</h2><p>Persisted processing results grouped by status</p></div><ActivityIcon /></div>
              <div className="analytics-processing-grid">{processingMetrics.map(({ label, summary }) => (
                <div className="analytics-processing-section" key={label}>
                  <div className="analytics-metric-copy"><strong>{label}</strong><span>{summary.total.toLocaleString("en-IN")} results</span></div>
                  {Object.entries(summary.by_status).length === 0 ? <small className="analytics-empty-note">No {label} results recorded.</small> : (
                    <div className="analytics-compact-list">{Object.entries(summary.by_status).sort(([a], [b]) => a.localeCompare(b)).map(([status, count]) => (
                      <div className="analytics-compact-row" key={status}><span>{status.replace(/_/g, " ")}</span><strong>{count.toLocaleString("en-IN")}</strong></div>
                    ))}</div>
                  )}
                </div>
              ))}</div>
            </section>
            <section className="panel analytics-detail-card">
              <div className="panel-heading"><div><h2>Admin review statistics</h2><p>Persisted review records grouped by status and participating reviewers</p></div><Users size={18} className="detail-heading-icon" /></div>
              <div className="analytics-review-summary">
                <div><strong>{analytics.reviews.total_decisions.toLocaleString("en-IN")}</strong><span>review records</span></div>
                <div><strong>{analytics.reviews.reviewer_count.toLocaleString("en-IN")}</strong><span>reviewers</span></div>
              </div>
              {Object.entries(analytics.reviews.by_decision).length === 0 ? <p className="analytics-empty-note">No review records have been recorded.</p> : (
                <div className="analytics-compact-list">{Object.entries(analytics.reviews.by_decision).sort(([a], [b]) => a.localeCompare(b)).map(([status, count]) => (
                  <div className="analytics-compact-row" key={status}><span>{status.replace(/_/g, " ")}</span><strong>{count.toLocaleString("en-IN")}</strong></div>
                ))}</div>
              )}
            </section>
          </div>
        </>
      )}
    </>
  );
}

function ActivityIcon() {
  return <span className="small-icon-letters">AI</span>;
}

export function ProfilePage() {
  const { user } = useAuth();
  return (
    <>
      <PageHeading eyebrow="ACCOUNT" title="Administrator profile" subtitle="Identity information verified by the backend." />
      {user ? <div className="panel profile-card">
        <div className="profile-large-avatar">{initials(user.full_name)}</div>
        <div className="profile-card-details"><span className="eyebrow">AUTHORIZED ACCOUNT</span><h2>{user.full_name}</h2><p>{user.email || "Email not available"}</p><div className="profile-tags"><span className="role-tag"><ShieldCheck size={14} /> {user.role}</span><span className={`account-tag ${user.is_active ? "active-account" : "inactive-account"}`}>{user.is_active ? "Active" : "Inactive"}</span></div></div>
        <div className="profile-readonly"><strong>Account ID</strong><span>{user.id}</span><strong>Phone</strong><span>{user.phone_number || "Not provided"}</span><strong>Access</strong><span>Role verified on sign-in</span></div>
      </div> : <LoadingState />}
      <div className="panel profile-info"><ShieldCheck size={18} /><span>Passwords and authentication tokens are never displayed or stored in browser persistence.</span></div>
    </>
  );
}

export function SettingsPage({ darkMode, onToggleTheme }: { darkMode: boolean; onToggleTheme: () => void }) {
  const { logout } = useAuth();
  return (
    <>
      <PageHeading eyebrow="PREFERENCES" title="Settings" subtitle="Manage local dashboard preferences and access." />
      <section className="panel settings-section">
        <div className="settings-title"><div className="settings-icon"><Sun size={18} /></div><div><h2>Appearance</h2><p>Theme preference is saved on this browser.</p></div></div>
        <button className="setting-row" onClick={onToggleTheme}><span className="setting-row-icon">{darkMode ? <Moon size={17} /> : <Sun size={17} />}</span><span><strong>{darkMode ? "Dark theme" : "Light theme"}</strong><small>Switch to {darkMode ? "light" : "dark"} appearance</small></span><span className={`switch ${darkMode ? "switch-on" : ""}`}><i /></span></button>
      </section>
      <section className="panel settings-section">
        <div className="settings-title"><div className="settings-icon settings-icon-orange"><ShieldCheck size={18} /></div><div><h2>Security</h2><p>Your access token is held in memory only.</p></div></div>
        <button className="setting-row" onClick={logout}><span className="setting-row-icon"><ArrowDownRight size={17} /></span><span><strong>End admin session</strong><small>Sign out and clear the current access token</small></span><ArrowUpRight size={16} /></button>
      </section>
    </>
  );
}

function firstName(name?: string | null) {
  return name?.trim().split(/\s+/)[0] || "Administrator";
}
