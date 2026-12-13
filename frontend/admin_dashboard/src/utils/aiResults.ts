import type { AIDetection, AIResult } from "../types";

export function detectionsForResult(result: AIResult): AIDetection[] {
  if (Array.isArray(result.detections) && result.detections.length > 0) {
    return result.detections;
  }
  if (result.detected_violation.toUpperCase() === "UNKNOWN") {
    if (result.bbox?.length === 4 && result.confidence_score > 0) {
      return [{
        violation: "UNKNOWN",
        confidence: result.confidence_score,
        bbox: result.bbox,
        needs_review: result.needs_review,
      }];
    }
    return [];
  }
  return [{
    violation: result.detected_violation,
    confidence: result.confidence_score,
    bbox: result.bbox ?? [],
    needs_review: result.needs_review,
  }];
}

export function aiResultTitle(result: AIResult, detections = detectionsForResult(result)): string {
  if (result.processing_status.toUpperCase() === "FAILED") {
    return "AI processing failed";
  }
  if (result.detected_violation.toUpperCase() !== "UNKNOWN") {
    return result.detected_violation;
  }
  const primary = detections.reduce<AIDetection | null>(
    (current, detection) => !current || detection.confidence > current.confidence ? detection : current,
    null,
  );
  if (primary) {
    return primary.violation.toUpperCase() === "UNKNOWN" ? "Unclassified detection" : primary.violation;
  }
  return "No detections";
}

export function noDetectionMessage(result: AIResult, detections = detectionsForResult(result)): string {
  if (result.processing_status.toUpperCase() === "FAILED") {
    return "AI processing failed; no detection result was saved.";
  }
  if (aiResultTitle(result, detections) === "No detections") {
    return "No violation was detected at the configured confidence threshold. No bounding boxes were drawn.";
  }
  return "Detection details were saved, but no valid bounding box is available for this image.";
}
