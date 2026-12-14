"""Stub SMS gateway. Messages are saved and shown in the demo inbox at /sms instead of being sent."""

from .models import SmsMessage


def dots(amount):
    """63000 -> '63.000' (the SMS format, without 'Rp ' spacing)."""
    return f"{int(amount):,}".replace(",", ".")


def send_sms(phone, body):
    return SmsMessage.objects.create(phone=phone, body=body)


def otp_text(code):
    # The phone numbers belong to the (fictional) operator Selaras Mobile, which sends the login code.
    # QA tools read the code with the pattern "Kode OTP Selaras Anda: <6 digits>": keep this wording.
    return f"Kode OTP Selaras Anda: {code}. Gunakan untuk masuk ke Toko Top-up. Jangan bagikan kode ini kepada siapa pun."


def refund_text(amount, item_name):
    return f"Refund Rp{dots(amount)} untuk {item_name} berhasil diproses"
