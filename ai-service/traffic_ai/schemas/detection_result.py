from dataclasses import dataclass


@dataclass(frozen=True)
class DetectionResult:
    violation: str
    confidence: float
    bbox: list[float]
    needs_review: bool
    human_review: bool = False
    frame: int | None = None
    timestamp_seconds: float | None = None
