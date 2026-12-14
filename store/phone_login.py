"""Player login with phone number + one-time code (OTP) sent by SMS.

Staff (ops, finance) keep the username and password login at /accounts/login/.
A phone number seen for the first time becomes a new player account.
"""

import re
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from .errors import StoreError
from .models import LoginAttempt, Otp, Profile, Role
from .sms import otp_text, send_sms

PHONE_RE = re.compile(r"^08\d{8,11}$")
MAX_ATTEMPTS = 5  # per phone, per minute
DEMO_MAX_ATTEMPTS = 30  # demo mode: several test browsers share one app
OTP_TTL = timedelta(minutes=5)
NEW_PLAYER_DEMO_BALANCE = 100_000  # demo mode: new players can try the store balance at once


def max_attempts():
    return DEMO_MAX_ATTEMPTS if settings.DEMO_MODE else MAX_ATTEMPTS


def normalize(phone):
    return re.sub(r"[\s-]", "", phone or "")


def check_phone(phone):
    if not PHONE_RE.match(phone):
        raise StoreError("invalid_phone", "Nomor HP tidak valid. Contoh: 081234567890.")


def _register_attempt(phone):
    since = timezone.now() - timedelta(minutes=1)
    if LoginAttempt.objects.filter(phone=phone, created_at__gte=since).count() >= max_attempts():
        raise StoreError("too_many_attempts", "Terlalu banyak percobaan. Coba lagi dalam satu menit.", status=429)
    LoginAttempt.objects.create(phone=phone)


def _existing_profile(phone):
    return Profile.objects.select_related("user").filter(phone=phone).order_by("pk").first()


def _check_can_use(profile):
    if profile is None:
        return
    if profile.role != Role.PLAYER or profile.is_synthetic:
        raise StoreError(
            "staff_account", "Nomor ini milik akun staff. Staff login dengan username dan password.", status=403
        )
    if not profile.user.is_active:
        raise StoreError("account_locked", "Akun dengan nomor ini terkunci. Hubungi customer service.", status=403)


def request_otp(phone):
    """Send a login code to `phone` by SMS. Returns the code (shown on the page in demo mode only)."""
    phone = normalize(phone)
    check_phone(phone)
    _check_can_use(_existing_profile(phone))
    _register_attempt(phone)
    code = f"{secrets.randbelow(1_000_000):06d}"
    Otp.objects.create(phone=phone, code=code)
    send_sms(phone, otp_text(code))
    return code


def player_for_phone(phone):
    """The player with this phone number, created when the number is new. Raises StoreError for staff or locked accounts."""
    phone = normalize(phone)
    check_phone(phone)
    with transaction.atomic():
        profile = _existing_profile(phone)
        _check_can_use(profile)
        if profile is None:
            user = get_user_model().objects.create_user(username=phone, first_name="Player")
            user.set_unusable_password()
            user.save(update_fields=["password"])
            balance = NEW_PLAYER_DEMO_BALANCE if settings.DEMO_MODE else 0
            profile = Profile.objects.create(user=user, role=Role.PLAYER, phone=phone, balance=balance)
    return profile


def verify_otp(phone, code):
    """Check the code; returns the player's Profile on success, raises StoreError otherwise."""
    phone = normalize(phone)
    check_phone(phone)
    _register_attempt(phone)
    latest = Otp.objects.filter(phone=phone, created_at__gte=timezone.now() - OTP_TTL).order_by("-id").first()
    if latest is None or not secrets.compare_digest(latest.code, (code or "").strip()):
        raise StoreError("wrong_otp", "Kode OTP salah atau sudah kedaluwarsa.")
    Otp.objects.filter(phone=phone).delete()
    return player_for_phone(phone)
