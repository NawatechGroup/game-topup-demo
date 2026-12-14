"""Ops and finance rules: refunds and the daily settlement report."""

import datetime

from django.db import transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone

from .errors import StoreError
from .models import Order, OrderStatus, PaymentMethod, Profile, Role
from .sms import refund_text, send_sms

MAX_REASON_LENGTH = 200


def _require_role(user, role, code, message):
    if user.profile.role != role:
        raise StoreError(code, message, status=403)


def _refund_items(order, items, by_profile):
    """Refund `items` of a delivered order (inside a transaction, order and player locked). Returns the amount.

    Each item gives back its price minus its share of the order cashback, to the store balance, and the
    player gets an SMS per item. The order becomes "refunded" once every item is.
    """
    now = timezone.now()
    player = Profile.objects.select_for_update().get(pk=order.player_id)
    total = 0
    for item in items:
        item.refund_amount = item.price - item.cashback_share
        item.refunded_at, item.refunded_by = now, by_profile
        item.save(update_fields=["refund_amount", "refunded_at", "refunded_by"])
        total += item.refund_amount
        if player.phone:
            send_sms(player.phone, refund_text(item.refund_amount, item.name))
    player.balance += total
    player.save(update_fields=["balance"])
    order.refund_amount += total
    fields = ["refund_amount"]
    if not order.items.filter(refunded_at__isnull=True).exists():
        order.status, order.refunded_at, order.refunded_by = OrderStatus.REFUNDED, now, by_profile
        fields += ["status", "refunded_at", "refunded_by"]
    order.save(update_fields=fields)
    return total


def _locked_order(order_id):
    order = Order.objects.select_for_update().filter(pk=order_id).first()
    if order is None:
        raise StoreError("not_found", "Order tidak ditemukan.", status=404)
    return order


def refund_order(user, order_id, reason):
    """Ops refunds every item of a delivered order that is not refunded yet. Each item gives back its price
    minus its share of the cashback."""
    _require_role(user, Role.OPS, "not_ops", "Hanya ops yang bisa melakukan refund.")
    reason = (reason or "").strip()
    if not reason:
        raise StoreError("reason_required", "Tulis alasan refund.")
    if len(reason) > MAX_REASON_LENGTH:
        raise StoreError("reason_too_long", f"Alasan maksimal {MAX_REASON_LENGTH} karakter.")
    with transaction.atomic():
        order = _locked_order(order_id)
        if order.status != OrderStatus.DELIVERED:
            raise StoreError(
                "invalid_status", f"Hanya order yang berhasil yang bisa di-refund; status order ini {order.status}.", status=409
            )
        order.refund_reason = reason
        order.save(update_fields=["refund_reason"])
        _refund_items(order, list(order.items.filter(refunded_at__isnull=True)), user.profile)
    order.refresh_from_db()
    return order


def refund_item(user, order_id, item_id):
    """A player refunds one item of their own delivered order (for example a voucher they will not use).
    Returns the OrderItem with its refund_amount."""
    with transaction.atomic():
        order = _locked_order(order_id)
        if order.player_id != user.profile.pk:
            raise StoreError("not_found", "Order tidak ditemukan.", status=404)
        item = order.items.filter(pk=item_id).first()
        if item is None:
            raise StoreError("not_found", "Item tidak ada di order ini.", status=404)
        if item.is_refunded:
            raise StoreError("already_refunded", "Item sudah direfund", status=409)
        if order.status != OrderStatus.DELIVERED:
            raise StoreError(
                "invalid_status", f"Hanya order yang berhasil yang bisa di-refund; status order ini {order.status}.", status=409
            )
        _refund_items(order, [item], user.profile)
    item.refresh_from_db()
    return item


def parse_day(value):
    if not value:
        return timezone.localdate()
    try:
        return datetime.date.fromisoformat(value)
    except ValueError:
        raise StoreError("invalid_date", "Tanggal harus berformat 2026-12-11.") from None


def settlement(user, day):
    """Daily settlement per payment type, for orders created that day (WIB). Synthetic orders are left out.

    gross = price of delivered and refunded orders; refunds = what went back to players, also for orders with
    only some items refunded; net = gross - cashback - refunds.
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
            refunds=Sum("refund_amount", filter=paid, default=0),
        )
        stats["net"] = stats["gross"] - stats["cashback"] - stats["refunds"]
        rows.append({"payment_method": method.code, "name": method.name, **stats})
    keys = ["delivered", "refunded", "failed", "gross", "cashback", "refunds", "net"]
    total = {k: sum(r[k] for r in rows) for k in keys}
    return {"date": day.isoformat(), "rows": rows, "total": total}
