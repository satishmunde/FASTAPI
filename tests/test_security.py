from unittest.mock import patch

from app.core.auth.security import (
    create_refresh_token,
    generate_otp,
    get_password_hash,
    hash_otp,
    verify_password,
)
from app.features.auth.service import otp_service


def test_otp_hashing():
    otp = "123456"
    assert hash_otp(otp) == hash_otp(otp)


def test_generate_otp_length():
    otp = generate_otp()
    assert len(otp) == 6
    assert otp.isdigit()


def test_password_hash_roundtrip():
    password = "secure-password"
    hashed = get_password_hash(password)
    assert verify_password(password, hashed)


def test_otp_verify_flow(fake_redis):
    phone = "+15550002222"
    with patch("app.features.auth.otp_service.generate_otp", return_value="654321"):
        otp_service.create_and_send_sms_otp(phone)
    assert otp_service.verify_sms_otp(phone, "654321") is True
    assert otp_service.verify_sms_otp(phone, "654321") is False


def test_refresh_blacklists_old_token(client, regular_user, fake_redis):
    refresh = create_refresh_token(subject=regular_user.id)
    response = client.post("/api/auth/refresh/", json={"refresh_token": refresh})
    assert response.status_code == 200
    new_refresh = response.json()["refresh_token"]
    assert new_refresh != refresh

    replay = client.post("/api/auth/refresh/", json={"refresh_token": refresh})
    assert replay.status_code == 401
