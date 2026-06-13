from unittest.mock import patch


def test_otp_login_and_password_login(client, fake_redis):
    phone = "+15550003333"
    password = "loginpass123"

    with patch("app.features.auth.otp_service.generate_otp", return_value="112233"):
        otp_response = client.post("/api/auth/request-otp/", json={"phone_number": phone})
    assert otp_response.status_code == 200

    verify_response = client.post(
        "/api/auth/verify-otp/",
        json={"phone_number": phone, "otp": "112233", "password": password},
    )
    assert verify_response.status_code == 200
    tokens = verify_response.json()
    assert "access_token" in tokens
    assert "refresh_token" in tokens

    login_response = client.post(
        "/api/auth/login/password/",
        json={"phone_number": phone, "password": password},
    )
    assert login_response.status_code == 200


def test_logout_blacklists_access_token(client, regular_user, auth_headers, fake_redis):
    me_before = client.get("/api/users/me/", headers=auth_headers)
    assert me_before.status_code == 200

    access_token = auth_headers["Authorization"].split(" ", 1)[1]
    logout_response = client.post(
        "/api/auth/logout/",
        json={"access_token": access_token, "refresh_token": "unused"},
    )
    assert logout_response.status_code == 200

    me_after = client.get("/api/users/me/", headers=auth_headers)
    assert me_after.status_code == 401


def test_protected_profile_requires_auth(client):
    response = client.get("/api/users/me/")
    assert response.status_code == 401
