import pytest


def _create_report(client, token):
    response = client.post(
        "/api/violations",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "violation_type": "no_helmet",
            "latitude": 19.0,
            "longitude": 72.0,
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def _post_ai_result(client, token, report_id, payload):
    return client.post(
        f"/api/processing/reports/{report_id}/ai-result",
        headers={"Authorization": f"Bearer {token}"},
        json=payload,
    )


def test_rule_results_require_admin_or_rto_and_return_empty(client, citizen, admin):
    _, citizen_token = citizen
    _, admin_token = admin
    report_id = _create_report(client, citizen_token)

    assert client.get(
        f"/api/processing/reports/{report_id}/rule-results"
    ).status_code == 401
    assert client.get(
        f"/api/processing/reports/{report_id}/rule-results",
        headers={"Authorization": f"Bearer {citizen_token}"},
    ).status_code == 403

    response = client.get(
        f"/api/processing/reports/{report_id}/rule-results",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 200
    assert response.json() == []


def test_rule_results_evaluate_actual_yolo_detections(client, citizen, admin):
    _, citizen_token = citizen
    _, admin_token = admin
    report_id = _create_report(client, citizen_token)
    headers = {"Authorization": f"Bearer {admin_token}"}
    ai_response = _post_ai_result(
        client,
        admin_token,
        report_id,
        {
            "job_id": "43b3bde5-b808-44bb-8129-43230b7c61d0",
            "detected_violation": "no_helmet",
            "confidence_score": 0.91,
            "bbox": [100, 120, 300, 400],
            "needs_review": False,
            "processing_status": "COMPLETED",
            "model_version": "best.pt",
            "detections": [
                {
                    "violation": "no_helmet",
                    "confidence": 0.91,
                    "bbox": [100, 120, 300, 400],
                    "needs_review": False,
                }
            ],
        },
    )
    assert ai_response.status_code == 201

    response = client.get(
        f"/api/processing/reports/{report_id}/rule-results",
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json() == [
        {
            "ai_result_id": ai_response.json()["result_id"],
            "detection_index": 0,
            "processing_status": "COMPLETED",
            "evaluation_status": "COMPLETED",
            "violation": "NO_HELMET",
            "confidence_score": 0.91,
            "bbox": [100.0, 120.0, 300.0, 400.0],
            "suggestion": "NO_HELMET_REVIEW",
            "needs_review": False,
            "reason": None,
        }
    ]


@pytest.mark.parametrize(
    ("violation", "expected_suggestion", "expected_needs_review", "expected_reason"),
    [
        ("mobile_phone", "MOBILE_PHONE_REVIEW", False, None),
        ("no_seatbelt", None, True, "No configured rule mapping"),
    ],
)
def test_unsupported_detection_returns_advisory_review(
    client,
    citizen,
    admin,
    violation,
    expected_suggestion,
    expected_needs_review,
    expected_reason,
):
    _, citizen_token = citizen
    _, admin_token = admin
    report_id = _create_report(client, citizen_token)
    ai_response = _post_ai_result(
        client,
        admin_token,
        report_id,
        {
            "detected_violation": violation,
            "confidence_score": 0.95,
            "processing_status": "COMPLETED",
        },
    )
    assert ai_response.status_code == 201

    response = client.get(
        f"/api/processing/reports/{report_id}/rule-results",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 200
    evaluation = response.json()[0]
    assert evaluation["violation"] == violation.upper()
    assert evaluation["suggestion"] == expected_suggestion
    assert evaluation["needs_review"] is expected_needs_review
    assert evaluation["reason"] == expected_reason


def test_rule_results_report_no_detections_without_applying_a_rule(
    client, citizen, admin
):
    _, citizen_token = citizen
    _, admin_token = admin
    report_id = _create_report(client, citizen_token)
    ai_response = _post_ai_result(
        client,
        admin_token,
        report_id,
        {
            "job_id": "5b40a827-bde6-4d4d-aac2-8d168a98d1b3",
            "detected_violation": "UNKNOWN",
            "confidence_score": 0,
            "needs_review": True,
            "processing_status": "NEEDS_REVIEW",
            "detections": [],
        },
    )
    assert ai_response.status_code == 201

    response = client.get(
        f"/api/processing/reports/{report_id}/rule-results",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 200
    assert response.json()[0]["evaluation_status"] == "NO_DETECTIONS"
    assert response.json()[0]["suggestion"] is None
