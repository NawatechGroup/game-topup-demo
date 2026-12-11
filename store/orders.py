"""Top-up rules. Views and the API call these; they never change orders directly."""

import secrets

from django.db import transaction
from django.utils import timezone

from . import promos
from .errors import StoreError
from .models import CHANNEL_PAYMENT_METHODS, Channel, Order, OrderStatus, PaymentMethod, Product, Profile, Role

FAILURE_MESSAGES = {
    "payment_timeout": "Pembayaran tidak merespons (timeout). Saldo Anda tidak terpotong.",
    "partner_timeout": "Mitra tidak merespons (timeout). Saldo Anda tidak terpotong.",
}

_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _voucher_code(product):
    prefix = "".join(word[0] for word in product.game.name.split())[:3].upper()
    part = lambda: "".join(secrets.choice(_CODE_ALPHABET) for _ in range(4))  # noqa: E731
    return f"{prefix}-{part()}-{part()}"


def _check_order(profile, product_code, channel, payment_method_code):
    """Check every rule that can refuse the order before money moves. Returns (product, method)."""
    if profile.role != Role.PLAYER:
        raise StoreError("not_player", "Hanya player yang bisa top-up.", status=403)
    product = Product.objects.select_related("game", "partner").filter(code=product_code, is_active=True).first()
    if product is None:
        raise StoreError("unknown_product", f"Paket '{product_code}' tidak ada atau tidak dijual.")
    if channel not in Channel.values:
        raise StoreError("invalid_channel", f"Channel '{channel}' tidak dikenal.")
    method = PaymentMethod.objects.filter(code=payment_method_code, is_active=True).first()
    if method is None:
        raise StoreError("unknown_payment_method", f"Cara bayar '{payment_method_code}' tidak ada atau tidak aktif.")
    if method.code not in CHANNEL_PAYMENT_METHODS[channel]:
        raise StoreError(
            "payment_not_available_on_channel",
            f"{method.name} tidak tersedia di channel {Channel(channel).label}.",
        )
    if method.max_amount is not None and product.price > method.max_amount:
        raise StoreError(
            "payment_limit_exceeded",
            f"Pembayaran dengan {method.name} maksimal Rp {method.max_amount:,} per transaksi.".replace(",", "."),
        )
    if method.code == "balance" and profile.balance < product.price:
        raise StoreError("insufficient_balance", "Saldo toko tidak cukup.")
    return product, method


def place_order(user, product_code, channel, payment_method_code, promo_code=None):
    """Buy a top-up package, optionally with a promo code. Returns the Order, delivered or failed.

    Rules that refuse the order raise StoreError and save nothing. A payment or
    partner outage still saves the order, as failed, and takes no money and no promo.
    """
    with transaction.atomic():
        profile = Profile.objects.select_for_update().get(user=user)
        product, method = _check_order(profile, product_code, channel, payment_method_code)
        promo = promos.check_promo(promo_code, profile, product.price) if promo_code else None
        order = Order(
            player=profile, product=product, channel=channel, payment_method=method, price=product.price, promo=promo
        )
        if method.simulate_outage:
            order.status, order.failure_reason = OrderStatus.FAILED, "payment_timeout"
        elif product.partner.simulate_outage:
            order.status, order.failure_reason = OrderStatus.FAILED, "partner_timeout"
        else:
            if method.code == "balance":
                profile.balance -= product.price
                profile.save(update_fields=["balance"])
            order.status = OrderStatus.DELIVERED
            order.voucher_code = _voucher_code(product)
            order.delivered_at = timezone.now()
        order.save()
        if promo is not None and order.status == OrderStatus.DELIVERED:
            order.cashback = promos.claim(promo, profile, order)
            order.save(update_fields=["cashback"])
    return order


def orders_for(user, scope="mine", status=None):
    """Orders the user may list. scope: mine, or all (ops and finance)."""
    profile = user.profile
    base = Order.objects.select_related("product__game", "product__partner", "payment_method", "player__user")
    if scope == "mine":
        items = base.filter(player=profile)
    elif scope == "all":
        if profile.role not in (Role.OPS, Role.FINANCE):
            raise StoreError("not_staff", "Hanya ops dan finance yang bisa melihat semua order.", status=403)
        items = base
    else:
        raise StoreError("invalid_scope", f"Scope '{scope}' tidak dikenal.")
    if status:
        if status not in OrderStatus.values:
            raise StoreError("invalid_status_filter", f"Status '{status}' tidak dikenal.")
        items = items.filter(status=status)
    return items


def get_order_for(user, order_id):
    order = (
        Order.objects.select_related("product__game", "product__partner", "payment_method", "player__user")
        .filter(pk=order_id)
        .first()
    )
    profile = user.profile
    if order is None or (order.player_id != profile.pk and profile.role not in (Role.OPS, Role.FINANCE)):
        raise StoreError("not_found", "Order tidak ditemukan.", status=404)
    return order
