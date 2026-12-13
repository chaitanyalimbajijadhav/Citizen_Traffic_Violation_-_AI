def test_health_and_openapi_are_available(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["database"] == "connected"

    documentation = client.get("/docs")
    assert documentation.status_code == 200
    openapi = client.get("/openapi.json")
    assert openapi.status_code == 200
    assert "/api/auth/register" in openapi.json()["paths"]
    assert "/api/admin/reports/{report_id}/status" in openapi.json()["paths"]
