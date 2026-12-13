from pathlib import Path
import os

from traffic_ai.schemas.detection_result import DetectionResult


VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov"}


def _intersection_over_union(first: list[float], second: list[float]) -> float:
    x1 = max(first[0], second[0])
    y1 = max(first[1], second[1])
    x2 = min(first[2], second[2])
    y2 = min(first[3], second[3])
    intersection = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    first_area = max(0.0, first[2] - first[0]) * max(0.0, first[3] - first[1])
    second_area = max(0.0, second[2] - second[0]) * max(0.0, second[3] - second[1])
    union = first_area + second_area - intersection
    return intersection / union if union > 0 else 0.0


def _canonical_violation(class_name: str) -> str:
    name = str(class_name).strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "helmet": "no_helmet",
        "nohelmet": "no_helmet",
        "triple": "triple_riding",
        "tripleriding": "triple_riding",
        "mobilephone": "mobile_phone",
        "phone": "mobile_phone",
        "mobile_used": "mobile_phone",
        "using_phone": "mobile_phone",
        "cell_phone": "mobile_phone",
        "cellphone": "mobile_phone",
        "wrongside": "wrong_side",
        "noseatbelt": "no_seatbelt",
    }
    canonical = aliases.get(name, name)
    if "phone" in name or "mobile" in name or "cell" in name:
        return "mobile_phone"
    return canonical


class YOLODetector:
    def __init__(
        self,
        model_path: str | Path,
        confidence_threshold: float = 0.25,
        *,
        triple_riding_model_path: str | Path | None = None,
        triple_riding_confidence: float = 0.54,
        mobile_phone_model_path: str | Path | None = None,
        mobile_phone_confidence: float = 0.42,
        iou_threshold: float = 0.5,
    ) -> None:
        from ultralytics import YOLO

        self.model = YOLO(str(model_path))
        self.confidence_threshold = confidence_threshold
        self.triple_riding_model = None
        self.triple_riding_confidence = triple_riding_confidence
        self.iou_threshold = iou_threshold
        self.mobile_phone_model = None
        self.mobile_phone_confidence = mobile_phone_confidence
        if triple_riding_model_path is not None:
            candidate = Path(triple_riding_model_path)
            if candidate.is_file():
                self.triple_riding_model = YOLO(str(candidate))
        if mobile_phone_model_path is not None:
            candidate = Path(mobile_phone_model_path)
            if candidate.is_file():
                self.mobile_phone_model = YOLO(str(candidate))

    @classmethod
    def from_settings(cls, model_path: str | Path, confidence_threshold: float = 0.25):
        candidate_env = os.getenv("AI_TRIPLE_RIDING_MODEL_PATH")
        enabled = os.getenv("AI_ENABLE_TRIPLE_RIDING_MODEL", "").strip().lower() in {
            "1", "true", "yes", "on"
        }
        candidate = Path(candidate_env) if candidate_env else Path(model_path).with_name("best_triple_riding_candidate.pt")
        mobile_env = os.getenv("AI_MOBILE_PHONE_MODEL_PATH")
        mobile_enabled = os.getenv("AI_ENABLE_MOBILE_PHONE_MODEL", "true").strip().lower() in {
            "1", "true", "yes", "on"
        }
        mobile_candidate = Path(mobile_env) if mobile_env else Path(model_path).with_name("mobile_phone_usage.pt")
        return cls(
            model_path,
            confidence_threshold,
            triple_riding_model_path=candidate if enabled and candidate.is_file() else None,
            mobile_phone_model_path=mobile_candidate if mobile_enabled and mobile_candidate.is_file() else None,
        )

    def predict(self, image_path: str | Path) -> list[DetectionResult]:
        source = Path(image_path)
        if source.suffix.lower() in VIDEO_EXTENSIONS:
            return self.predict_video(source)
        return self._predict_image(source)

    def _predict_image(self, source: Path) -> list[DetectionResult]:
        results = self.model.predict(
            source=str(source),
            conf=self.confidence_threshold,
            verbose=False,
        )

        detections = []
        for result in results:
            if result.boxes is None:
                continue

            for box in result.boxes:
                confidence = float(box.conf[0])
                bbox = [float(value) for value in box.xyxy[0].tolist()]
                class_id = int(box.cls[0])
                violation = _canonical_violation(self.model.names[class_id])
                detections.append(
                    DetectionResult(
                        violation=violation,
                        confidence=confidence,
                        bbox=bbox,
                        needs_review=confidence < 0.7 or violation == "wrong_side",
                        human_review=violation == "wrong_side",
                    )
                )
        detections = self._merge_triple_riding(detections, source)
        return self._merge_mobile_phone(detections, source)

    def _merge_triple_riding(
        self,
        detections: list[DetectionResult],
        source: str | Path | object | None = None,
    ) -> list[DetectionResult]:
        if self.triple_riding_model is None or source is None:
            return detections

        candidate_results = self.triple_riding_model.predict(
            source=source,
            conf=self.triple_riding_confidence,
            verbose=False,
        )
        merged = list(detections)
        for result in candidate_results:
            if result.boxes is None:
                continue
            for box in result.boxes:
                confidence = float(box.conf[0])
                bbox = [float(value) for value in box.xyxy[0].tolist()]
                class_id = int(box.cls[0])
                violation = _canonical_violation(self.triple_riding_model.names[class_id])
                if violation != "triple_riding":
                    continue

                duplicate_index = next(
                    (
                        index
                        for index, existing in enumerate(merged)
                        if existing.violation == "triple_riding"
                        and _intersection_over_union(existing.bbox, bbox) >= self.iou_threshold
                    ),
                    None,
                )
                if duplicate_index is not None:
                    existing = merged[duplicate_index]
                    if confidence > existing.confidence:
                        merged[duplicate_index] = DetectionResult(
                            violation="triple_riding",
                            confidence=confidence,
                            bbox=bbox,
                            needs_review=confidence < 0.70,
                        )
                    continue
                merged.append(
                    DetectionResult(
                        violation="triple_riding",
                        confidence=confidence,
                        bbox=bbox,
                        needs_review=confidence < 0.70,
                    )
                )
        return merged

    def _merge_mobile_phone(
        self,
        detections: list[DetectionResult],
        source: str | Path | object | None = None,
    ) -> list[DetectionResult]:
        if self.mobile_phone_model is None or source is None:
            return detections

        candidate_results = self.mobile_phone_model.predict(
            source=source,
            conf=self.mobile_phone_confidence,
            verbose=False,
        )
        merged = list(detections)
        for result in candidate_results:
            if result.boxes is None:
                continue
            for box in result.boxes:
                confidence = float(box.conf[0])
                bbox = [float(value) for value in box.xyxy[0].tolist()]
                class_id = int(box.cls[0])
                violation = _canonical_violation(self.mobile_phone_model.names[class_id])
                if violation != "mobile_phone":
                    continue

                duplicate_index = next(
                    (
                        index
                        for index, existing in enumerate(merged)
                        if existing.violation == "mobile_phone"
                        and _intersection_over_union(existing.bbox, bbox) >= self.iou_threshold
                    ),
                    None,
                )
                if duplicate_index is not None:
                    existing = merged[duplicate_index]
                    if confidence > existing.confidence:
                        merged[duplicate_index] = DetectionResult(
                            violation="mobile_phone",
                            confidence=confidence,
                            bbox=bbox,
                            needs_review=confidence < 0.70,
                        )
                    continue
                merged.append(
                    DetectionResult(
                        violation="mobile_phone",
                        confidence=confidence,
                        bbox=bbox,
                        needs_review=confidence < 0.70,
                    )
                )
        return merged

    def predict_video(self, video_path: str | Path, output_path: str | Path | None = None) -> list[DetectionResult]:
        import cv2

        video_file = Path(video_path)
        if not video_file.is_file():
            raise FileNotFoundError(f"Input video not found: {video_file}")

        capture = cv2.VideoCapture(str(video_file))
        if not capture.isOpened():
            capture.release()
            raise ValueError(f"Could not open video: {video_file}")

        fps = float(capture.get(cv2.CAP_PROP_FPS) or 0.0)
        width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
        writer = None
        if output_path is not None:
            destination = Path(output_path)
            destination.parent.mkdir(parents=True, exist_ok=True)
            for codec in ("mp4v", "avc1", "XVID", "MJPG"):
                writer = cv2.VideoWriter(
                    str(destination),
                    cv2.VideoWriter_fourcc(*codec),
                    fps if fps > 0 else 30.0,
                    (width, height),
                )
                if writer.isOpened():
                    break
                writer.release()
                writer = None
            if writer is None and destination.suffix.lower() == ".mp4":
                destination = destination.with_suffix(".avi")
                for codec in ("XVID", "MJPG"):
                    writer = cv2.VideoWriter(
                        str(destination),
                        cv2.VideoWriter_fourcc(*codec),
                        fps if fps > 0 else 30.0,
                        (width, height),
                    )
                    if writer.isOpened():
                        break
                    writer.release()
                    writer = None
            if writer is None:
                capture.release()
                raise ValueError("Could not create output video with mp4v, avc1, XVID, or MJPG")

        detections: list[DetectionResult] = []
        frame_number = 0
        try:
            while True:
                ok, frame = capture.read()
                if not ok:
                    break
                results = self.model.predict(
                    source=frame,
                    conf=self.confidence_threshold,
                    verbose=False,
                )
                for result in results:
                    if result.boxes is None:
                        continue
                    for box in result.boxes:
                        class_id = int(box.cls[0].item())
                        violation = _canonical_violation(self.model.names[class_id])
                        if violation != "wrong_side":
                            continue
                        confidence = float(box.conf[0].item())
                        bbox = [float(value) for value in box.xyxy[0].tolist()]
                        detections.append(
                            DetectionResult(
                                violation="wrong_side",
                                confidence=confidence,
                                bbox=bbox,
                                needs_review=True,
                                human_review=True,
                                frame=frame_number,
                                timestamp_seconds=frame_number / fps if fps > 0 else 0.0,
                            )
                        )
                        x1, y1, x2, y2 = map(int, bbox)
                        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 0, 255), 2)
                        cv2.putText(
                            frame,
                            f"wrong_side {confidence:.2f}",
                            (x1, max(y1 - 8, 20)),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.6,
                            (0, 0, 255),
                            2,
                        )
                if writer is not None:
                    writer.write(frame)
                frame_number += 1
        finally:
            capture.release()
            if writer is not None:
                writer.release()
        return detections
