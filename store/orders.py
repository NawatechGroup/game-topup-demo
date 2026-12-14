"""Top-up rules. Views and the API call these; they never change orders directly."""

import secrets

from django.db import transaction
from django.db.models import Prefetch, Q
from django.utils import timezone

from . import promos
from .errors import StoreError
from .models import (
    CHANNEL_PAYMENT_METHODS,
    Channel,
    Order,
    OrderItem,
    OrderStatus,
    PaymentMethod,
    Product,
    Profile,
    Role,
)

FAILURE_MESSAGES = {
    "payment_timeout": "Pembayaran tidak merespons (timeout). Saldo Anda tidak terpotong.",
    "partner_timeout": "Mitra tidak merespons (timeout). Saldo Anda tidak terpotong.",
}

MAX_ITEMS = 10

_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _voucher_code(product):
    prefix = "".join(word[0] for word in product.game.name.split())[:3].upper()
    part = lambda: "".join(secrets.choice(_CODE_ALPHABET) for _ in range(4))  # noqa: E731
    return f"{prefix}-{part()}-{part()}"


def _rupiah(amount):
    return f"Rp {amount:,}".replace(",", ".")


def _as_list(products):
    if isinstance(products, str):
        return [products]
    if isinstance(products, (list, tuple)) and all(isinstance(p, str) for p in products):
        return list(products)
    raise StoreError("invalid_items", "Paket harus berupa kode atau nama paket (atau daftarnya).")


def find_products(products):
    """Products by code ("nq-300") or exact name ("300 Permata"), in the order given. Raises StoreError."""
    wanted = [p.strip() for p in _as_list(products) if p and p.strip()]
    if not wanted:
        raise StoreError("no_items", "Pilih minimal satu paket.")
    if len(wanted) > MAX_ITEMS:
        raise StoreError("too_many_items", f"Maksimal {MAX_ITEMS} paket per pesanan.")
    active = Product.objects.select_related("game", "partner").filter(is_active=True)
    found = []
    for key in wanted:
        matches = list(active.filter(Q(code=key) | Q(name=key))[:2])
        if not matches:
            raise StoreError("unknown_product", f"Paket '{key}' tidak ada atau tidak dijual.")
        if len(matches) > 1:
            raise StoreError("ambiguous_product", f"Nama paket '{key}' tidak unik; pakai kode paket.")
        found.append(matches[0])
    return found


def _check_order(profile, products, channel, payment_method_code):
    """Check every rule that can refuse the order before money moves. Returns (products, method, total)."""
    if profile.role != Role.PLAYER:
        raise StoreError("not_player", "Hanya player yang bisa top-up.", status=403)
    products = find_products(products)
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
    total = sum(p.price for p in products)
    if method.max_amount is not None and total > method.max_amount:
        raise StoreError(
            "payment_limit_exceeded",
            f"Pembayaran dengan {method.name} maksimal {_rupiah(method.max_amount)} per transaksi.",
        )
    if method.code == "balance" and profile.balance < total:
        raise StoreError("insufficient_balance", "Saldo toko tidak cukup.")
    return products, method, total


def place_order(user, products, channel, payment_method_code, promo_code=None):
    """Buy one or more top-up packages, optionally with a promo code. Returns the Order, delivered or failed.

    products: a product code or name, or a list of them. Rules that refuse the order raise StoreError and
    save nothing. A payment or partner outage still saves the order, as failed, and takes no money and no promo.
    """
    with transaction.atomic():
        profile = Profile.objects.select_for_update().get(user=user)
        products, method, total = _check_order(profile, products, channel, payment_method_code)
        promo = promos.check_promo(promo_code, profile, total) if promo_code else None
        order = Order(player=profile, channel=channel, payment_method=method, price=total, promo=promo)
        partner_down = any(p.partner.simulate_outage for p in products)
        if method.simulate_outage:
            order.status, order.failure_reason = OrderStatus.FAILED, "payment_timeout"
        elif partner_down:
            order.status, order.failure_reason = OrderStatus.FAILED, "partner_timeout"
        else:
            if method.code == "balance":
                profile.balance -= total
                profile.save(update_fields=["balance"])
            order.status = OrderStatus.DELIVERED
            order.delivered_at = timezone.now()
        order.save()
        delivered = order.status == OrderStatus.DELIVERED
        OrderItem.objects.bulk_create(
            OrderItem(
                order=order,
                product=p,
                name=p.name,
                price=p.price,
                voucher_code=_voucher_code(p) if delivered else "",
            )
            for p in products
        )
        if promo is not None and delivered:
            order.cashback = promos.claim(promo, profile, order)
            order.save(update_fields=["cashback"])
    return order


def with_details(queryset):
    """Orders with what pages and the API show: player, payment type, items with game and partner."""
    return queryset.select_related("payment_method", "player__user", "promo").prefetch_related(
        Prefetch("items", queryset=OrderItem.objects.select_related("product__game", "product__partner"))
    )


def orders_for(user, scope="mine", status=None):
    """Orders the user may list. scope: mine, or all (ops and finance)."""
    profile = user.profile
    base = with_details(Order.objects.all())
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
    order = with_details(Order.objects.filter(pk=order_id)).first()
    profile = user.profile
    if order is None or (order.player_id != profile.pk and profile.role not in (Role.OPS, Role.FINANCE)):
        raise StoreError("not_found", "Order tidak ditemukan.", status=404)
    return order
