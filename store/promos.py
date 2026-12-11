"""Promo rules. A promo gives cashback to the store balance after a delivered top-up."""

from django.utils import timezone

from .errors import StoreError
from .models import Promo, PromoClaim


def rupiah(amount):
    return "Rp " + f"{amount:,}".replace(",", ".")


def active_promos():
    today = timezone.localdate()
    return Promo.objects.filter(is_active=True, valid_from__lte=today, valid_until__gte=today)


def check_promo(promo_code, profile, price):
    """Return the Promo if it can be used on this purchase, or raise StoreError."""
    code = (promo_code or "").strip().upper()
    promo = Promo.objects.filter(code=code, is_active=True).first()
    if promo is None:
        raise StoreError("unknown_promo", f"Kode promo '{code}' tidak ada.")
    today = timezone.localdate()
    if today < promo.valid_from:
        raise StoreError("promo_not_started", f"Promo {code} belum dimulai.")
    if today > promo.valid_until:
        raise StoreError("promo_expired", f"Promo {code} sudah berakhir.")
    if price < promo.min_purchase:
        raise StoreError("promo_min_purchase", f"Promo {code} berlaku untuk pembelian minimal {rupiah(promo.min_purchase)}.")
    if PromoClaim.objects.filter(promo=promo).count() >= promo.quota:
        raise StoreError("promo_quota_exhausted", f"Kuota promo {code} sudah habis.")
    used = PromoClaim.objects.filter(promo=promo, player=profile).count()
    if used > promo.max_claims_per_player:
        raise StoreError(
            "promo_limit_reached",
            f"Promo {code} hanya bisa dipakai {promo.max_claims_per_player}x per player.",
        )
    return promo


def cashback_for(promo, price):
    return min(price * promo.cashback_percent // 100, promo.max_cashback)


def claim(promo, profile, order):
    """Record the claim and credit the cashback. Call only for a delivered order, inside its transaction."""
    amount = cashback_for(promo, order.price)
    PromoClaim.objects.create(promo=promo, player=profile, order=order, cashback=amount)
    profile.balance += amount
    profile.save(update_fields=["balance"])
    return amount
