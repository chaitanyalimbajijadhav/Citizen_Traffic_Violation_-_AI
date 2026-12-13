def _report_payload(**overrides):
    payload = {
        "vehicle_number": "mh 12 ab 1234",
        "violation_type": "  no_helmet ",
        "description": " observed at junction ",
        "latitude": 19.076,
        "longitude": 72.8777,
        "location_address": "Main Road",
    }
    payload.update(overrides)
    return payload


def test_citizen_profile_can_be_read_and_updated(client, citizen):
    _, token = citizen
    headers = {"Authorization": f"Bearer {token}"}

    initial = client.get("/api/citizens/me", headers=headers)
    assert initial.status_code == 200
    assert initial.json()["profile"]["user_id"] == initial.json()["user"]["id"]

    updated = client.put(
        "/api/citizens/me",
        headers=headers,
        json={
            "address": "  10 Main Road ",
            "city": "Pune",
            "state": "Maharashtra",
            "pincode": "411001",
            "phone_number": "9876543210",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["profile"]["address"] == "10 Main Road"
    assert updated.json()["user"]["phone_number"] == "9876543210"


def test_report_submission_validation_ownership_and_pagination(client, citizen, db_factory):
    citizen_id, token = citizen
    headers = {"Authorization": f"Bearer {token}"}
    created = client.post(
        "/api/violations",
        headers=headers,
        json=_report_payload(),
    )
    assert created.status_code == 201
    report = created.json()
    assert report["citizen_id"] == citizen_id
    assert report["vehicle_number"] == "MH12AB1234"
    assert report["violation_type"] == "no_helmet"

    invalid = client.post(
        "/api/violations",
        headers=headers,
        json=_report_payload(latitude=91),
    )
    assert invalid.status_code == 422
    invalid_type = client.post(
        "/api/violations",
        headers=headers,
        json=_report_payload(violation_type="   "),
    )
    assert invalid_type.status_code == 422

    own = client.get("/api/violations/my-reports?page=1&page_size=1", headers=headers)
    assert own.status_code == 200
    assert own.json()["total"] == 1
    assert len(own.json()["items"]) == 1

    other_user_id = client.post(
        "/api/auth/register",
        json={
            "name": "Other Citizen",
            "email": "other@example.com",
            "password": "strong-password-123",
        },
    ).json()["id"]
    from app.core.security import create_access_token

    other_token = create_access_token({"sub": str(other_user_id), "role": "CITIZEN"})
    hidden = client.get(
        f"/api/violations/{report['id']}",
        headers={"Authorization": f"Bearer {other_token}"},
    )
    assert hidden.status_code == 404

    assert client.get("/api/violations", headers=headers).status_code == 403
