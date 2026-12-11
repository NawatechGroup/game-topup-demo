"""Web pages. They use the same rules as the API."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from . import backoffice
from . import orders as order_rules
from . import promos as promo_rules
from . import synthetic
from .catalog import catalog
from .errors import StoreError
from .models import Channel, OrderStatus, PaymentMethod, Partner, Role


def no_access(request):
    return render(request, "store/no_access.html", status=403)


@login_required
def home(request):
    profile = getattr(request.user, "profile", None)
    if profile is None:
        return no_access(request)
    if profile.role == Role.PLAYER and request.method == "POST":
        try:
            order = order_rules.place_order(
                request.user,
                request.POST.get("product"),
                request.POST.get("channel"),
                request.POST.get("payment_method"),
                request.POST.get("promo_code", "").strip() or None,
            )
        except StoreError as exc:
            messages.error(request, exc.message)
        else:
            if order.status == OrderStatus.DELIVERED:
                text = f"Top-up berhasil. Kode voucher: {order.voucher_code}"
                if order.cashback:
                    text += f". Cashback {promo_rules.rupiah(order.cashback)} masuk ke saldo toko"
                messages.success(request, text + ".")
            else:
                messages.error(request, f"Top-up gagal. {order_rules.FAILURE_MESSAGES[order.failure_reason]}")
            return redirect("store:home")
    context = {"catalog": catalog()}
    if profile.role == Role.PLAYER:
        context["orders"] = order_rules.orders_for(request.user, "mine")[:20]
        context["promos"] = promo_rules.active_promos()
    return render(request, "store/home.html", context)


def _role(request):
    profile = getattr(request.user, "profile", None)
    return profile.role if profile else None


@login_required
def ops_orders(request):
    """Ops: all orders, newest first, with refunds."""
    if _role(request) != Role.OPS:
        return no_access(request)
    if request.method == "POST":
        try:
            order = backoffice.refund_order(request.user, int(request.POST.get("order_id", 0)), request.POST.get("reason"))
        except (StoreError, ValueError) as exc:
            messages.error(request, getattr(exc, "message", "Permintaan tidak valid."))
        else:
            messages.success(request, f"Order #{order.pk} di-refund {promo_rules.rupiah(order.refund_amount)} ke saldo toko.")
        return redirect("store:ops_orders")
    status = request.GET.get("status") or None
    show_synthetic = request.GET.get("synthetic") == "1"
    try:
        items = order_rules.orders_for(request.user, "all", status)
        if not show_synthetic:
            items = items.filter(player__is_synthetic=False)
        items = items[:50]
    except StoreError as exc:
        messages.error(request, exc.message)
        items = []
    return render(
        request,
        "store/ops_orders.html",
        {"orders": items, "status": status, "statuses": OrderStatus.choices, "show_synthetic": show_synthetic},
    )


@login_required
def finance_settlement(request):
    if _role(request) != Role.FINANCE:
        return no_access(request)
    try:
        report = backoffice.settlement(request.user, backoffice.parse_day(request.GET.get("date")))
    except StoreError as exc:
        messages.error(request, exc.message)
        report = backoffice.settlement(request.user, backoffice.parse_day(None))
    return render(request, "store/settlement.html", {"report": report})


@login_required
def ops_synthetic(request):
    """Ops: synthetic check matrix, the open alert, and the demo outage switches."""
    if _role(request) != Role.OPS:
        return no_access(request)
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "run":
                run = synthetic.run_check()
                if run.ok:
                    messages.success(request, f"Synthetic check selesai: {run.checked} kombinasi OK.")
                else:
                    messages.error(request, f"Synthetic check selesai: {run.failed} dari {run.checked} kombinasi gagal.")
            elif action == "outage":
                item = synthetic.set_outage(
                    request.user, request.POST.get("kind"), request.POST.get("code"), request.POST.get("down") == "1"
                )
                state = "dimatikan (simulasi gangguan)" if item.simulate_outage else "normal kembali"
                messages.success(request, f"{item.name} {state}.")
            elif action == "ack":
                synthetic.acknowledge(request.user, int(request.POST.get("alert_id", 0)))
                messages.success(request, "Alert ditandai sudah ditangani ops.")
        except (StoreError, ValueError) as exc:
            messages.error(request, getattr(exc, "message", "Permintaan tidak valid."))
        return redirect("store:ops_synthetic")
    run = synthetic.latest_run()
    return render(
        request,
        "store/ops_synthetic.html",
        {
            "run": run,
            "matrix": synthetic.matrix(run),
            "channels": Channel.choices,
            "alert": synthetic.open_alert(),
            "partners": Partner.objects.all(),
            "payment_methods": PaymentMethod.objects.filter(is_active=True),
        },
    )
