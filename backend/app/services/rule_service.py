import importlib
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

from app.models.result import AIResult

_PACKAGE_NAME = "traffic_ai_rule_engine"
_RULE_APP_PATH = Path(__file__).resolve().parents[3] / "rule-engine" / "app"


def _load_evaluator():
    if _PACKAGE_NAME not in sys.modules:
        spec = importlib.util.spec_from_file_location(
            _PACKAGE_NAME,
            _RULE_APP_PATH / "__init__.py",
            submodule_search_locations=[str(_RULE_APP_PATH)],
        )
        if spec is None or spec.loader is None:
            raise RuntimeError("Unable to load the configured rule engine")
        package = importlib.util.module_from_spec(spec)
        sys.modules[_PACKAGE_NAME] = package
        spec.loader.exec_module(package)
    return importlib.import_module(f"{_PACKAGE_NAME}.engine").evaluate_violation


def evaluate_report_ai_results(results: list[AIResult]) -> list[dict[str, Any]]:
    evaluate_violation = _load_evaluator()
    evaluations = []

    for result in results:
        processing_status = result.processing_status.upper()
        if processing_status in {"QUEUED", "PROCESSING", "FAILED"}:
            evaluations.append(
                {
                    "ai_result_id": result.id,
                    "detection_index": None,
                    "processing_status": processing_status,
                    "evaluation_status": "SKIPPED",
                    "violation": result.detected_class,
                    "confidence_score": result.confidence,
                    "bbox": None,
                    "suggestion": None,
                    "needs_review": result.needs_review == "true",
                    "reason": None,
                }
            )
            continue

        detections = (
            json.loads(result.detections_json)
            if result.detections_json is not None
            else None
        )
        if detections == [] and result.detected_class.upper() == "UNKNOWN":
            evaluations.append(
                {
                    "ai_result_id": result.id,
                    "detection_index": None,
                    "processing_status": processing_status,
                    "evaluation_status": "NO_DETECTIONS",
                    "violation": result.detected_class,
                    "confidence_score": result.confidence,
                    "bbox": None,
                    "suggestion": None,
                    "needs_review": result.needs_review == "true",
                    "reason": None,
                }
            )
            continue

        sources = detections or [
            {
                "violation": result.detected_class,
                "confidence": result.confidence,
                "bbox": None,
                "needs_review": result.needs_review == "true",
            }
        ]
        for detection_index, detection in enumerate(sources):
            output = evaluate_violation(
                {
                    "violation": detection["violation"],
                    "confidence": detection["confidence"],
                    "bbox": None,
                    "needs_review": detection["needs_review"],
                }
            )
            evaluations.append(
                {
                    "ai_result_id": result.id,
                    "detection_index": detection_index,
                    "processing_status": processing_status,
                    "evaluation_status": "COMPLETED",
                    "violation": output["violation"],
                    "confidence_score": detection["confidence"],
                    "bbox": detection.get("bbox"),
                    "suggestion": output["suggestion"],
                    "needs_review": output["needs_review"],
                    "reason": output.get("reason"),
                }
            )

    return evaluations
