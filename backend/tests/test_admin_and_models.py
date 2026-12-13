from sqlalchemy.exc import IntegrityError

from app.models.citizen import CitizenProfile
from app.models.report import Report
from app.models.status_history import ReportStatusHistory
from app.models.user import User


def _create_report(client, token):
    return client.post(
        "/api/violations",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "vehicle_number": "MH12AB1234",
            "violation_type": "no_helmet",
            "latitude": 19.0,
            "longitude": 72.0,
        },
    ).json()


def test_admin_status_transition_history_and_dashboard(client, citizen, admin, db_factory):
    _, citizen_token = citizen
    _, admin_token = admin
    report = _create_report(client, citizen_token)
    headers = {"Authorization": f"Bearer {admin_token}"}

    denied = client.patch(
        f"/api/admin/reports/{report['id']}/status",
        headers={"Authorization": f"Bearer {citizen_token}"},
        json={"status": "UNDER_REVIEW"},
    )
    assert denied.status_code == 403

    reviewed = client.patch(
        f"/api/admin/reports/{report['id']}/status",
        headers=headers,
        json={"status": "UNDER_REVIEW", "remarks": "Evidence checked"},
    )
    assert reviewed.status_code == 200
    assert reviewed.json()["old_status"] == "SUBMITTED"
    assert reviewed.json()["new_status"] == "UNDER_REVIEW"

    approved = client.patch(
        f"/api/admin/reports/{report['id']}/status",
        headers=headers,
        json={"status": "ACCEPTED"},
    )
    assert approved.status_code == 200
    summary = client.get("/api/admin/dashboard/summary", headers=headers)
    assert summary.status_code == 200
    assert summary.json()["by_status"]["ACCEPTED"] == 1

    reports = client.get("/api/admin/reports?page=1&page_size=1", headers=headers)
    assert reports.status_code == 200
    assert reports.json()["total"] == 1
    assert reports.json()["items"][0]["report_status"] == "ACCEPTED"
    with db_factory() as db:
        stored = db.get(Report, report["id"])
        history = sorted(stored.status_history, key=lambda item: item.id)
        assert [item.new_status for item in history] == [
            "SUBMITTED", "UNDER_REVIEW", "ACCEPTED"
        ]


def test_invalid_status_transition_is_rejected(client, citizen, admin):
    _, citizen_token = citizen
    _, admin_token = admin
    report = _create_report(client, citizen_token)
    response = client.patch(
        f"/api/admin/reports/{report['id']}/status",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"status": "ACCEPTED"},
    )
    assert response.status_code == 400


def test_admin_analytics_aggregates_stored_records(client, citizen, admin):
    _, citizen_token = citizen
    _, admin_token = admin
    citizen_headers = {"Authorization": f"Bearer {citizen_token}"}
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    report = _create_report(client, citizen_token)

    for status in ("UNDER_REVIEW", "ACCEPTED"):
        response = client.patch(
            f"/api/admin/reports/{report['id']}/status",
            headers=admin_headers,
            json={"status": status},
        )
        assert response.status_code == 200

    ai_result = client.post(
        f"/api/processing/reports/{report['id']}/ai-result",
        headers=admin_headers,
        json={
            "detected_violation": "no_helmet",
            "confidence_score": 0.94,
            "processing_status": "COMPLETED",
        },
    )
    assert ai_result.status_code == 201
    ocr_result = client.post(
        f"/api/processing/reports/{report['id']}/ocr-result",
        headers=admin_headers,
        json={
            "vehicle_number": "MH12AB1234",
            "raw_text": "MH12AB1234",
            "confidence_score": 0.91,
            "ocr_status": "COMPLETED",
        },
    )
    assert ocr_result.status_code == 201

    denied = client.get("/api/admin/analytics", headers=citizen_headers)
    assert denied.status_code == 403

    response = client.get("/api/admin/analytics", headers=admin_headers)
    assert response.status_code == 200
    analytics = response.json()
    assert analytics["total_reports"] == 1
    assert analytics["by_status"] == {"ACCEPTED": 1}
    assert analytics["categories"] == [{"category": "no_helmet", "count": 1}]
    assert analytics["reports_over_time"][-1]["count"] == 1
    assert analytics["ai_processing"] == {
        "total": 1,
        "by_status": {"COMPLETED": 1},
    }
    assert analytics["ocr_processing"] == {
        "total": 1,
        "by_status": {"COMPLETED": 1},
    }
    assert analytics["reviews"] == {
        "total_decisions": 2,
        "reviewer_count": 1,
        "by_decision": {"ACCEPTED": 1, "UNDER_REVIEW": 1},
    }


def test_ai_result_does_not_change_report_status_before_human_review(
    client, citizen, admin
):
    _, citizen_token = citizen
    _, admin_token = admin
    report = _create_report(client, citizen_token)
    headers = {"Authorization": f"Bearer {admin_token}"}

    queued = client.patch(
        f"/api/admin/reports/{report['id']}/status",
        headers=headers,
        json={"status": "AI_PROCESSING"},
    )
    assert queued.status_code == 200

    result = client.post(
        f"/api/processing/reports/{report['id']}/ai-result",
        headers=headers,
        json={
            "job_id": "4e2eb34b-dbb6-448d-94d2-caf23ad05c41",
            "detected_violation": "no_helmet",
            "confidence_score": 0.94,
            "processing_status": "COMPLETED",
            "needs_review": True,
            "model_version": "existing-model",
            "bbox": [10, 20, 100, 120],
        },
    )
    assert result.status_code == 201

    report_after_ai = client.get(
        f"/api/violations/{report['id']}",
        headers={"Authorization": f"Bearer {citizen_token}"},
    )
    assert report_after_ai.status_code == 200
    assert report_after_ai.json()["report_status"] == "AI_PROCESSING"

    reviewed = client.patch(
        f"/api/admin/reports/{report['id']}/status",
        headers=headers,
        json={"status": "UNDER_REVIEW", "remarks": "Human review started"},
    )
    assert reviewed.status_code == 200
    assert reviewed.json()["new_status"] == "UNDER_REVIEW"


def test_ai_result_persists_multiple_detections_without_job_id(client, citizen, admin):
    _, citizen_token = citizen
    _, admin_token = admin
    report = _create_report(client, citizen_token)
    headers = {"Authorization": f"Bearer {admin_token}"}

    response = client.post(
        f"/api/processing/reports/{report['id']}/ai-result",
        headers=headers,
        json={
            "detected_violation": "no_helmet",
            "confidence_score": 0.72,
            "processing_status": "NEEDS_REVIEW",
            "needs_review": True,
            "model_version": "test-multiple-detections",
            "bbox": [10, 20, 100, 120],
            "detections": [
                {
                    "violation": "no_helmet",
                    "confidence": 0.72,
                    "bbox": [10, 20, 100, 120],
                    "needs_review": True,
                },
                {
                    "violation": "triple_riding",
                    "confidence": 0.61,
                    "bbox": [120, 25, 220, 180],
                    "needs_review": True,
                },
            ],
        },
    )
    assert response.status_code == 201

    saved = client.get(
        f"/api/processing/reports/{report['id']}/ai-results",
        headers=headers,
    )
    assert saved.status_code == 200
    assert len(saved.json()) == 1
    assert [item["violation"] for item in saved.json()[0]["detections"]] == [
        "no_helmet",
        "triple_riding",
    ]
    assert saved.json()[0]["detections"][1]["bbox"] == [120.0, 25.0, 220.0, 180.0]
    assert saved.json()[0]["model_version"] == "test-multiple-detections"


def test_ai_and_ocr_contracts_validate_confidence_and_persist_results(
    client, citizen, admin
):
    _, citizen_token = citizen
    _, admin_token = admin
    report = _create_report(client, citizen_token)
    headers = {"Authorization": f"Bearer {admin_token}"}

    empty_results = client.get(
        f"/api/processing/reports/{report['id']}/ai-results",
        headers=headers,
    )
    assert empty_results.status_code == 200
    assert empty_results.json() == []

    invalid = client.post(
        f"/api/processing/reports/{report['id']}/ai-result",
        headers=headers,
        json={"detected_violation": "no_helmet", "confidence_score": 1.1},
    )
    assert invalid.status_code == 422

    ai_result = client.post(
        f"/api/processing/reports/{report['id']}/ai-result",
        headers=headers,
        json={
            "detected_violation": "no_helmet",
            "confidence_score": 0.94,
            "vehicle_number": "mh12ab1234",
            "processing_status": "COMPLETED",
            "needs_review": True,
            "model_version": "test-model",
            "bbox": [10, 20, 100, 120],
        },
    )
    assert ai_result.status_code == 201
    populated_results = client.get(
        f"/api/processing/reports/{report['id']}/ai-results",
        headers=headers,
    )
    assert populated_results.status_code == 200
    assert populated_results.json() == [
        {
            "id": ai_result.json()["result_id"],
            "report_id": report["id"],
            "job_id": None,
            "detected_violation": "no_helmet",
            "confidence_score": 0.94,
            "bbox": [10.0, 20.0, 100.0, 120.0],
            "detections": [],
            "needs_review": True,
            "processing_status": "COMPLETED",
            "model_version": "test-model",
        }
    ]
    current_report = client.get(
        f"/api/violations/{report['id']}",
        headers={"Authorization": f"Bearer {citizen_token}"},
    )
    assert current_report.json()["vehicle_number"] == "MH12AB1234"

    ocr_result = client.post(
        f"/api/processing/reports/{report['id']}/ocr-result",
        headers=headers,
        json={
            "vehicle_number": "mh12cd5678",
            "raw_text": "MH12CD5678",
            "confidence_score": 0.91,
            "ocr_status": "COMPLETED",
        },
    )
    assert ocr_result.status_code == 201


def test_orm_relationships_and_unique_constraints(db_factory):
    with db_factory() as db:
        user = User(
            name="Citizen",
            username="citizen@example.com",
            full_name="Citizen",
            email="citizen@example.com",
            password_hash="not-used",
            role="CITIZEN",
            status="ACTIVE",
            is_active=True,
        )
        db.add(user)
        db.flush()
        profile = CitizenProfile(user_id=user.id, city="Pune")
        report = Report(
            citizen_id=user.id,
            vehicle_number="MH12AB1234",
            violation_type="no_helmet",
            latitude=19.0,
            longitude=72.0,
            status="SUBMITTED",
            report_status="SUBMITTED",
        )
        db.add_all([profile, report])
        db.flush()
        db.add(
            ReportStatusHistory(
                report_id=report.id,
                old_status=None,
                new_status="SUBMITTED",
                updated_by=user.id,
            )
        )
        db.commit()
        assert user.citizen_profile.city == "Pune"
        assert user.reports[0].status_history[0].new_status == "SUBMITTED"

        duplicate = User(
            name="Duplicate",
            username="duplicate@example.com",
            full_name="Duplicate",
            email="citizen@example.com",
            password_hash="not-used",
            role="CITIZEN",
            status="ACTIVE",
            is_active=True,
        )
        db.add(duplicate)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
        else:
            raise AssertionError("The unique email constraint was not enforced")
