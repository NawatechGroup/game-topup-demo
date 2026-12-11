"""Ops and finance rules: refunds and the daily settlement report."""

import datetime

from django.db import transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone

from .errors import StoreError
from .models import Order, OrderStatus, PaymentMethod, Profile, Role

MAX_REASON_LENGTH = 200


def _require_role(user, role, code, message):
    if user.profile.role != role:
        raise StoreError(code, message, status=403)


def refund_order(user, order_id, reason):
    """Ops refunds a delivered order. The price minus any cashback goes back to the store balance."""
    _require_role(user, Role.OPS, "not_ops", "Hanya ops yang bisa melakukan refund.")
    reason = (reason or "").strip()
    if not reason:
        raise StoreError("reason_required", "Tulis alasan refund.")
    if len(reason) > MAX_REASON_LENGTH:
        raise StoreError("reason_too_long", f"Alasan maksimal {MAX_REASON_LENGTH} karakter.")
    with transaction.atomic():
        order = Order.objects.select_for_update().filter(pk=order_id).first()
        if order is None:
            raise StoreError("not_found", "Order tidak ditemukan.", status=404)
        if order.status != OrderStatus.DELIVERED:
            raise StoreError(
                "invalid_status", f"Hanya order yang berhasil yang bisa di-refund; status order ini {order.status}.", status=409
            )
        player = Profile.objects.select_for_update().get(pk=order.player_id)
        order.refund_amount = order.price - order.cashback
        player.balance += order.refund_amount
        player.save(update_fields=["balance"])
        order.status = OrderStatus.REFUNDED
        order.refund_reason = reason
        order.refunded_by = user.profile
        order.refunded_at = timezone.now()
        order.save(update_fields=["status", "refund_amount", "refund_reason", "refunded_by", "refunded_at"])
    return order


def parse_day(value):
    if not value:
        return timezone.localdate()
    try:
        return datetime.date.fromisoformat(value)
    except ValueError:
        raise StoreError("invalid_date", "Tanggal harus berformat 2026-12-11.") from None


def settlement(user, day):
    """Daily settlement per payment type, for orders created that day (WIB). Synthetic orders are left out.

    gross = price of delivered and refunded orders; net = gross - cashback - refunds.
    """
    _require_role(user, Role.FINANCE, "not_finance", "Hanya finance yang bisa melihat settlement.")
    orders = Order.objects.filter(created_at__date=day, player__is_synthetic=False)
    paid = Q(status__in=[OrderStatus.DELIVERED, OrderStatus.REFUNDED])
    rows = []
    for method in PaymentMethod.objects.all():
        stats = orders.filter(payment_method=method).aggregate(
            delivered=Count("id", filter=Q(status=OrderStatus.DELIVERED)),
            refunded=Count("id", filter=Q(status=OrderStatus.REFUNDED)),
            failed=Count("id", filter=Q(status=OrderStatus.FAILED)),
            gross=Sum("price", filter=paid, default=0),
            cashback=Sum("cashback", filter=paid, default=0),
            refunds=Sum("refund_amount", filter=Q(status=OrderStatus.REFUNDED), default=0),
        )
        stats["net"] = stats["gross"] - stats["cashback"] - stats["refunds"]
        rows.append({"payment_method": method.code, "name": method.name, **stats})
    keys = ["delivered", "refunded", "failed", "gross", "cashback", "refunds", "net"]
    total = {k: sum(r[k] for r in rows) for k in keys}
    return {"date": day.isoformat(), "rows": rows, "total": total}
