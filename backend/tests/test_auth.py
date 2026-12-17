def test_invalid_login(client):
    response = client.post(
        "/api/auth/login",
        json={"username": "missing", "password": "wrong123"},
    )
    assert response.status_code == 401
