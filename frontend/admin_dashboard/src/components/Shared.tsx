import { AlertCircle, Check, ChevronLeft, ChevronRight, LoaderCircle, RefreshCw } from "lucide-react";
import type { ReactNode } from "react";

export function PageHeading({
  eyebrow,
  title,
  subtitle,
  action,
}: {
  eyebrow?: string;
  title: string;
  subtitle?: string;
  action?: ReactNode;
}) {
  return (
    <div className="page-heading">
      <div>
        {eyebrow && <div className="eyebrow">{eyebrow}</div>}
        <h1>{title}</h1>
        {subtitle && <p>{subtitle}</p>}
      </div>
      {action && <div className="heading-action">{action}</div>}
    </div>
  );
}

export function LoadingState({ label = "Loading data…" }: { label?: string }) {
  return <div className="state-box"><LoaderCircle className="spin" size={22} /><span>{label}</span></div>;
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="error-state">
      <div className="error-icon"><AlertCircle size={19} /></div>
      <div><strong>We couldn’t load this data</strong><p>{message}</p></div>
      {onRetry && <button className="button button-outline button-small" onClick={onRetry}><RefreshCw size={14} /> Retry</button>}
    </div>
  );
}

export function EmptyState({ title, description }: { title: string; description: string }) {
  return <div className="empty-state"><div className="empty-icon"><Check size={19} /></div><strong>{title}</strong><p>{description}</p></div>;
}

export function StatusBadge({ status }: { status: string }) {
  const normalized = status.toUpperCase().replace(/_/g, " ");
  const tone = ["ACCEPTED", "CLOSED", "AI COMPLETED"].includes(normalized)
    ? "success"
    : ["REJECTED", "FAILED"].includes(normalized)
      ? "danger"
      : ["UNDER REVIEW", "AI PROCESSING", "NEEDS REVIEW"].includes(normalized)
        ? "warning"
        : "neutral";
  return <span className={`status-badge status-${tone}`}><span />{normalized.toLowerCase().replace(/\b\w/g, (letter) => letter.toUpperCase())}</span>;
}

export function Pagination({
  page,
  pageSize,
  total,
  onPageChange,
}: {
  page: number;
  pageSize: number;
  total: number;
  onPageChange: (page: number) => void;
}) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  const first = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const last = Math.min(page * pageSize, total);
  return (
    <div className="pagination">
      <span>Showing <strong>{first}–{last}</strong> of <strong>{total}</strong></span>
      <div className="pagination-controls">
        <button aria-label="Previous page" disabled={page <= 1} onClick={() => onPageChange(page - 1)}><ChevronLeft size={16} /></button>
        <span>Page {page} of {pages}</span>
        <button aria-label="Next page" disabled={page >= pages} onClick={() => onPageChange(page + 1)}><ChevronRight size={16} /></button>
      </div>
    </div>
  );
}
