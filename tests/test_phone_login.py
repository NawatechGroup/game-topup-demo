"""Player login with phone number + OTP, and the demo SMS inbox."""

import re

import pytest
from django.test import Client

from store.models import Profile, Role, SmsMessage
from store.phone_login import DEMO_MAX_ATTEMPTS, MAX_ATTEMPTS, NEW_PLAYER_DEMO_BALANCE

OTP_RE = re.compile(r"Kode OTP Selaras Anda: (\d{6})")


def _send_otp(client, phone):
    return client.post("/login", {"phone": phone})


def _latest_otp(phone):
    body = SmsMessage.objects.filter(phone=phone).latest("id").body
    return OTP_RE.search(body).group(1)


def _sign_in(client, phone):
    _send_otp(client, phone)
    return client.post("/login", {"phone": phone, "otp": _latest_otp(phone)})


def test_login_page_asks_for_phone(client, seed):
    response = client.get("/login")

    assert response.status_code == 200
    assert b'<label for="phone">Nomor HP</label>' in response.content
    assert b"Kirim OTP" in response.content


def test_otp_is_sent_by_sms_and_shown_in_demo_mode(client, seed):
    response = _send_otp(client, "089100000001")

    assert response.status_code == 200
    code = _latest_otp("089100000001")
    assert f'id="demo-otp">{code}<'.encode() in response.content
    assert b'<label for="otp">Kode OTP</label>' in response.content


def test_otp_is_not_shown_outside_demo_mode(client, seed, settings):
    settings.DEMO_MODE = False

    response = _send_otp(client, "089100000001")

    assert b"demo-otp" not in response.content
    assert SmsMessage.objects.filter(phone="089100000001").exists()


def test_new_number_becomes_a_player_and_lands_on_home(client, seed):
    response = _sign_in(client, "089100000002")

    assert response.status_code == 302
    home = client.get(response["Location"])
    assert "Masuk sebagai 089100000002" in home.content.decode()
    profile = Profile.objects.get(phone="089100000002")
    assert profile.role == Role.PLAYER
    assert profile.balance == NEW_PLAYER_DEMO_BALANCE


def test_existing_player_signs_in_with_their_number(client, seed):
    _sign_in(client, "081200000001")

    assert client.get("/api/me").json()["user"]["username"] == "andi"


def test_wrong_code_is_refused(client, seed):
    _send_otp(client, "089100000003")
    wrong = "000000" if _latest_otp("089100000003") != "000000" else "111111"

    response = client.post("/login", {"phone": "089100000003", "otp": wrong})

    assert response.status_code == 400
    assert 'role="alert">Kode OTP salah' in response.content.decode()
    assert client.get("/api/me").status_code == 401


def test_a_code_works_only_once(seed):
    phone = "089100000004"
    first = Client()
    _send_otp(first, phone)
    code = _latest_otp(phone)
    assert first.post("/login", {"phone": phone, "otp": code}).status_code == 302

    second = Client()
    assert second.post("/login", {"phone": phone, "otp": code}).status_code == 400


@pytest.mark.parametrize("phone", ["12345", "0812", "62812000000001", "08abc0000000"])
def test_invalid_number_is_refused(client, seed, phone):
    response = _send_otp(client, phone)

    assert response.status_code == 400
    assert "Nomor HP tidak valid" in response.content.decode()


@pytest.mark.parametrize("phone", ["081200000003", "081200000004", "081200000099"])
def test_staff_and_probe_numbers_cannot_use_otp(client, seed, phone):
    response = _send_otp(client, phone)

    assert response.status_code == 403
    assert "akun staff" in response.content.decode()
    assert not SmsMessage.objects.filter(phone=phone).exists()


def test_locked_account_cannot_sign_in(client, seed):
    response = _send_otp(client, "081200000005")

    assert response.status_code == 403
    assert "terkunci" in response.content.decode()


def test_rate_limit_per_phone(client, seed, settings):
    settings.DEMO_MODE = False
    for _ in range(MAX_ATTEMPTS):
        assert _send_otp(client, "089100000005").status_code == 200

    response = _send_otp(client, "089100000005")

    assert response.status_code == 429
    assert "Terlalu banyak percobaan" in response.content.decode()
    assert _send_otp(client, "089100000006").status_code == 200  # another number is not blocked


def test_demo_mode_allows_more_attempts(client, seed):
    for _ in range(DEMO_MAX_ATTEMPTS):
        assert _send_otp(client, "089100000007").status_code == 200
    assert _send_otp(client, "089100000007").status_code == 429


def test_sms_inbox_lists_messages_newest_last(client, seed):
    _send_otp(client, "089100000008")
    _send_otp(client, "089100000009")
    _send_otp(client, "089100000008")

    page = client.get("/sms?phone=089100000008").content.decode()
    bodies = re.findall(r'<div class="sms-body">(.*?)</div>', page)

    assert len(bodies) == 2
    assert OTP_RE.search(bodies[-1]).group(1) == _latest_otp("089100000008")
    assert "089100000009" not in page


def test_sms_inbox_is_closed_outside_demo_mode(client, seed, settings):
    settings.DEMO_MODE = False

    assert client.get("/sms").status_code == 404


def test_staff_password_login_still_works(client, seed):
    from store import demo_data

    response = client.post("/accounts/login/", {"username": "budi", "password": demo_data.DEMO_PASSWORD})

    assert response.status_code == 302
    assert client.get("/api/me").json()["user"]["role"] == "ops"


def test_pages_send_anonymous_users_to_phone_login(client, seed):
    response = client.get("/")

    assert response.status_code == 302
    assert response["Location"].startswith("/login")
