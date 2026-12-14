"""Web pages. They use the same rules as the API."""

import csv

import jwt
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db import connection
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import backoffice, phone_login
from . import orders as order_rules
from . import promos as promo_rules
from . import synthetic
from .catalog import catalog
from .errors import StoreError
from .models import Channel, OrderStatus, PaymentMethod, Partner, Role, SmsMessage

SMS_INBOX_LIMIT = 200
ONBOARDING_STEPS = [
    ("Selamat datang di Toko Top-up", "Isi ulang Permata, Koin dan Kristal untuk game favorit Anda dalam satu tempat."),
    ("Masuk dengan nomor HP", "Tidak perlu password: kami kirim kode OTP lewat SMS ke nomor Anda."),
    ("Pilih cara bayar", "Bayar dengan pulsa, e-wallet, virtual account atau saldo toko. Cashback promo masuk ke saldo toko."),
    ("Semua siap", "Pilih paket, masukkan kode promo bila ada, lalu tekan Beli. Kode voucher langsung muncul."),
]


def no_access(request):
    return render(request, "store/no_access.html", status=403)


@require_http_methods(["GET", "POST"])
def player_login(request):
    """Players: phone number -> "Kirim OTP" -> code from SMS -> "Masuk"."""
    ctx = {"phone": "", "otp_sent": False, "error": "", "demo_otp": ""}
    status = 200
    if request.method == "POST":
        phone = phone_login.normalize(request.POST.get("phone", ""))
        ctx["phone"] = phone
        try:
            if "otp" not in request.POST:
                code = phone_login.request_otp(phone)
                ctx["otp_sent"] = True
                ctx["demo_otp"] = code if settings.DEMO_MODE else ""
            else:
                profile = phone_login.verify_otp(phone, request.POST.get("otp", ""))
                login(request, profile.user, backend="django.contrib.auth.backends.ModelBackend")
                return redirect(request.GET.get("next") or "store:home")
        except StoreError as exc:
            ctx["error"], status = exc.message, exc.status
            ctx["otp_sent"] = exc.code == "wrong_otp"
    return render(request, "store/login.html", ctx, status=status)


@require_GET
def onboarding(request, step):
    """Four short intro steps for new players: "Langkah N dari 4" and a "Lanjut" button."""
    total = len(ONBOARDING_STEPS)
    if not 1 <= step <= total:
        raise Http404
    title, text = ONBOARDING_STEPS[step - 1]
    return render(
        request,
        "store/onboarding.html",
        {"step": step, "total": total, "title": title, "text": text, "next": step + 1, "is_last": step == total},
    )


@require_GET
def sms_inbox(request):
    """Demo SMS inbox (demo mode only): what the stub gateway "sent", newest last. ?phone= shows one number."""
    if not settings.DEMO_MODE:
        raise Http404
    items = SmsMessage.objects.all()
    phone = phone_login.normalize(request.GET.get("phone", ""))
    if phone:
        items = items.filter(phone=phone)
    items = list(items.order_by("-id")[:SMS_INBOX_LIMIT])[::-1]
    return render(request, "store/sms.html", {"sms_list": items, "phone": phone})


@login_required
def home(request):
    profile = getattr(request.user, "profile", None)
    if profile is None:
        return no_access(request)
    status = 200
    if profile.role == Role.PLAYER and request.method == "POST":
        try:
            order = order_rules.place_order(
                request.user,
                request.POST.getlist("product"),
                request.POST.get("channel"),
                request.POST.get("payment_method"),
                request.POST.get("promo_code", "").strip() or None,
            )
        except StoreError as exc:
            messages.error(request, exc.message)
            status = 400
        else:
            if order.status == OrderStatus.DELIVERED:
                codes = ", ".join(item.voucher_code for item in order.items.all())
                text = f"Top-up berhasil. Kode voucher: {codes}"
                if order.cashback:
                    text += f". Cashback {promo_rules.rupiah(order.cashback)} masuk ke saldo toko"
                messages.success(request, text + ".")
            else:
                messages.error(request, f"Top-up gagal. {order_rules.FAILURE_MESSAGES[order.failure_reason]}")
            return redirect("store:order_detail", order_id=order.pk)
    context = {"catalog": catalog()}
    if profile.role == Role.PLAYER:
        context["orders"] = order_rules.orders_for(request.user, "mine")[:20]
        context["promos"] = promo_rules.active_promos()
        context["chosen"] = request.POST.getlist("product")
    return render(request, "store/home.html", context, status=status)


@login_required
def my_orders(request):
    if _role(request) != Role.PLAYER:
        return redirect("store:ops_orders" if _role(request) == Role.OPS else "store:home")
    return render(request, "store/orders.html", {"orders": order_rules.orders_for(request.user, "mine")[:50]})


@login_required
@require_GET
def export_orders(request):
    """The player's order items as CSV; ?q= keeps only the items whose name contains that text."""
    if _role(request) != Role.PLAYER:
        raise Http404
    profile, q = request.user.profile, request.GET.get("q", "")
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT o.id, i.name, i.price FROM store_orderitem i JOIN store_order o ON o.id = i.order_id "
            f"WHERE o.player_id = {profile.pk} AND i.name LIKE '%{q}%' ORDER BY o.id, i.id"
        )
        rows = cursor.fetchall()
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="pesanan.csv"'
    response["X-Export-Signature"] = jwt.encode(
        {"player": profile.pk, "rows": len(rows)}, settings.EXPORT_SIGNING_KEY, algorithm="HS256")
    writer = csv.writer(response)
    writer.writerow(["pesanan", "paket", "harga"])
    writer.writerows(rows)
    return response


@login_required
def order_detail(request, order_id):
    try:
        order = order_rules.get_order_for(request.user, order_id)
    except StoreError:
        raise Http404 from None
    can_refund = order.player_id == request.user.profile.pk and order.status == OrderStatus.DELIVERED
    return render(request, "store/order_detail.html", {"order": order, "can_refund": can_refund})


@login_required
@require_POST
def refund_item(request, order_id, item_id):
    """A player refunds one item of their own order."""
    try:
        item = backoffice.refund_item(request.user, order_id, item_id)
    except StoreError as exc:
        if exc.status == 404:
            raise Http404 from None
        order = order_rules.get_order_for(request.user, order_id)
        return render(request, "store/refund_error.html", {"order": order, "message": exc.message}, status=exc.status)
    messages.success(request, f"Refund {promo_rules.rupiah(item.refund_amount)} untuk {item.name} masuk ke saldo toko.")
    return redirect("store:order_detail", order_id=order_id)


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
