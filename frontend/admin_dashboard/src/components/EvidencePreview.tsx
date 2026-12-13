import { useEffect, useState } from "react";
import { getEvidenceFile } from "../api";
import type { AIDetection, AIResult, Evidence } from "../types";
import { aiResultTitle, detectionsForResult, noDetectionMessage } from "../utils/aiResults";

const detectionColors: Record<string, { stroke: string; label: string; fill: string }> = {
  NO_HELMET: { stroke: "#f59e0b", label: "#b45309", fill: "#f59e0b24" },
  TRIPLE_RIDING: { stroke: "#f43f5e", label: "#be123c", fill: "#f43f5e24" },
  NO_SEATBELT: { stroke: "#38bdf8", label: "#0369a1", fill: "#38bdf824" },
  MOBILE_PHONE: { stroke: "#a78bfa", label: "#6d28d9", fill: "#a78bfa24" },
  WRONG_SIDE: { stroke: "#fb923c", label: "#c2410c", fill: "#fb923c24" },
};

function boxForDetection(
  detection: AIDetection,
  imageWidth: number,
  imageHeight: number,
): { x: number; y: number; width: number; height: number } | null {
  if (detection.bbox.length !== 4 || !detection.bbox.every(Number.isFinite)) return null;
  const [x1, y1, x2, y2] = detection.bbox;
  const x = Math.max(0, Math.min(imageWidth, Math.min(x1, x2)));
  const y = Math.max(0, Math.min(imageHeight, Math.min(y1, y2)));
  const right = Math.max(0, Math.min(imageWidth, Math.max(x1, x2)));
  const bottom = Math.max(0, Math.min(imageHeight, Math.max(y1, y2)));
  if (right <= x || bottom <= y) return null;
  return { x, y, width: right - x, height: bottom - y };
}

function colorsForViolation(violation: string) {
  return detectionColors[violation.toUpperCase()] ?? {
    stroke: "#34d399",
    label: "#047857",
    fill: "#34d39924",
  };
}

export function EvidenceCard({ evidence, result }: { evidence: Evidence; result?: AIResult }) {
  const [fileUrl, setFileUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [imageSize, setImageSize] = useState<{ width: number; height: number } | null>(null);
  const isImage = evidence.file_type === "image/jpeg" || evidence.file_type === "image/png";
  const isVideo = evidence.file_type === "video/mp4" || evidence.file_type === "video/quicktime";
  const detections = result ? detectionsForResult(result) : [];

  useEffect(() => {
    let active = true;
    let objectUrl: string | null = null;
    if (!isImage && !isVideo) {
      setLoading(false);
      setFileUrl(null);
      return () => { active = false; };
    }
    setLoading(true);
    setError(null);
    setFileUrl(null);
    setImageSize(null);
    void getEvidenceFile(evidence.id).then((file) => {
      if (!active) return;
      objectUrl = URL.createObjectURL(file);
      setFileUrl(objectUrl);
    }).catch((cause) => {
      if (active) setError(cause instanceof Error ? cause.message : "Unable to load this evidence file.");
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [evidence.id, isImage, isVideo]);

  function renderAnnotatedImage() {
    if (!result || !imageSize) return null;
    const visibleDetections = detections.flatMap((detection, index) => {
      const box = boxForDetection(detection, imageSize.width, imageSize.height);
      return box ? [{ detection, box, index }] : [];
    });
    if (visibleDetections.length === 0) return null;
    return (
      <svg
        className="evidence-detection-overlay"
        viewBox={`0 0 ${imageSize.width} ${imageSize.height}`}
        role="img"
        aria-label={`${visibleDetections.length} model detection boxes`}
      >
        {visibleDetections.map(({ detection, box, index }) => {
          const label = `${detection.violation.replace(/_/g, " ")} ${(detection.confidence * 100).toFixed(1)}%`;
          const fontSize = Math.max(12, imageSize.width * 0.025);
          const labelHeight = fontSize + 8;
          const labelWidth = Math.min(
            imageSize.width - box.x,
            label.length * fontSize * 0.58 + 12,
          );
          const labelY = Math.max(0, box.y - labelHeight);
          const colors = colorsForViolation(detection.violation);
          return (
            <g key={`${detection.violation}-${index}`}>
              <rect
                className="evidence-detection-box"
                x={box.x}
                y={box.y}
                width={box.width}
                height={box.height}
                style={{ stroke: colors.stroke, fill: colors.fill }}
              />
              <rect
                className="evidence-detection-label-bg"
                x={box.x}
                y={labelY}
                width={labelWidth}
                height={labelHeight}
                rx={3}
                style={{ fill: colors.label }}
              />
              <text
                className="evidence-detection-label"
                x={box.x + 6}
                y={labelY + fontSize + 1}
                fontSize={fontSize}
              >
                {label}
              </text>
            </g>
          );
        })}
      </svg>
    );
  }

  return (
    <article className="evidence-card">
      {loading ? <div className="evidence-preview-placeholder"><span className="button-spinner" /><span>Loading preview…</span></div> : error ? (
        <div className="evidence-preview-placeholder evidence-preview-error">{error}</div>
      ) : fileUrl && isImage ? (
        <div className="evidence-preview-grid">
          <figure className="evidence-preview-panel">
            <figcaption>Original evidence</figcaption>
            <div className="evidence-preview-frame">
              <img
                className="evidence-image"
                src={fileUrl}
                alt={evidence.file_name || "Original report evidence"}
                onLoad={(event) => setImageSize({
                  width: event.currentTarget.naturalWidth,
                  height: event.currentTarget.naturalHeight,
                })}
              />
            </div>
          </figure>
          {result && (
            <figure className="evidence-preview-panel">
              <figcaption>AI annotated preview · {aiResultTitle(result, detections).replace(/_/g, " ")}</figcaption>
              <div className="evidence-preview-frame">
                <img
                  className="evidence-image"
                  src={fileUrl}
                  alt="Report evidence with model detections overlaid"
                />
                {renderAnnotatedImage()}
              </div>
              {detections.length === 0 || !imageSize || !detections.some((detection) =>
                boxForDetection(detection, imageSize.width, imageSize.height) !== null,
              ) ? (
                <p className="analysis-no-detections">{result && imageSize ? noDetectionMessage(result, detections) : "Loading image dimensions for detection overlay."}</p>
              ) : null}
            </figure>
          )}
        </div>
      ) : fileUrl && isVideo ? (
        <video className="evidence-preview" src={fileUrl} controls aria-label={evidence.file_name || "Report evidence"} />
      ) : (
        <div className="evidence-preview-placeholder">Preview not available for this file type.</div>
      )}
      <div className="evidence-meta"><strong>{evidence.file_name || "Evidence file"}</strong><span>{evidence.file_type} · {(evidence.file_size / 1024).toFixed(1)} KB</span></div>
    </article>
  );
}
