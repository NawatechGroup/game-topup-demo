"""JSON API. Session login; CSRF is off for /api/ because this demo is driven by automated tests."""

from functools import wraps

from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from . import backoffice
from . import orders as order_rules
from . import promos as promo_rules
from . import synthetic
from .catalog import catalog as build_catalog
from .errors import StoreError
from .utils import read_json


def error(status, code, message):
    return JsonResponse({"error": {"code": code, "message": message}}, status=status)


def store_error(exc):
    return error(exc.status, exc.code, exc.message)


def api_login_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return error(401, "not_authenticated", "Silakan login dulu.")
        if not hasattr(request.user, "profile"):
            return error(403, "no_profile", "User ini belum punya profil toko.")
        return view(request, *args, **kwargs)

    return wrapper


def profile_json(user):
    profile = user.profile
    return {
        "username": user.username,
        "name": user.first_name,
        "role": profile.role,
        "phone": profile.masked_phone,
        "balance": profile.balance,
    }


@csrf_exempt
@require_POST
def login_view(request):
    data = read_json(request)
    if data is None:
        return error(400, "invalid_json", "Kirim body JSON.")
    user = authenticate(request, username=data.get("username", ""), password=data.get("password", ""))
    if user is None:
        return error(401, "invalid_credentials", "Username atau password salah, atau akun terkunci.")
    login(request, user)
    if not hasattr(user, "profile"):
        return JsonResponse({"user": {"username": user.username}})
    return JsonResponse({"user": profile_json(user)})


@csrf_exempt
@require_POST
def logout_view(request):
    logout(request)
    return JsonResponse({"status": "logged_out"})


@require_GET
@api_login_required
def me(request):
    return JsonResponse({"user": profile_json(request.user)})


@require_GET
@api_login_required
def catalog(request):
    return JsonResponse(build_catalog())


def item_json(item):
    return {
        "id": item.pk,
        "product": item.product.code,
        "name": item.name,
        "game": item.product.game.code,
        "partner": item.product.partner.code,
        "price": item.price,
        "cashback_share": item.cashback_share,
        "voucher_code": item.voucher_code,
        "refunded": item.is_refunded,
        "refund_amount": item.refund_amount,
    }


def order_json(order):
    """An order. product, game, partner and voucher_code describe the first item (all of it for one-item
    orders); items lists every item and refunds the refunded ones."""
    items = list(order.items.all())
    first = items[0] if items else None
    return {
        "id": order.pk,
        "player": order.player.user.username,
        "game": first.product.game.code if first else None,
        "product": first.product.code if first else None,
        "partner": first.product.partner.code if first else None,
        "channel": order.channel,
        "payment_method": order.payment_method.code,
        "price": order.price,
        "status": order.status,
        "failure_reason": order.failure_reason,
        "voucher_code": first.voucher_code if first else "",
        "created_at": order.created_at.isoformat(),
        "delivered_at": order.delivered_at.isoformat() if order.delivered_at else None,
        "promo_code": order.promo.code if order.promo else None,
        "cashback": order.cashback,
        "refund_amount": order.refund_amount,
        "refund_reason": order.refund_reason,
        "refunded_by": order.refunded_by.user.username if order.refunded_by else None,
        "refunded_at": order.refunded_at.isoformat() if order.refunded_at else None,
        "items": [item_json(i) for i in items],
        "refunds": [{"item_id": i.pk, "name": i.name, "amount": i.refund_amount} for i in items if i.is_refunded],
    }


def _fresh(order):
    return order_rules.get_order_for(order.player.user, order.pk)


@csrf_exempt
@api_login_required
def orders(request):
    """GET: list orders (?scope=mine|all, ?status=...). POST: buy a top-up package."""
    if request.method == "GET":
        try:
            items = order_rules.orders_for(request.user, request.GET.get("scope", "mine"), request.GET.get("status"))
        except StoreError as exc:
            return store_error(exc)
        return JsonResponse({"orders": [order_json(o) for o in items]})
    if request.method == "POST":
        data = read_json(request)
        if data is None:
            return error(400, "invalid_json", "Kirim body JSON.")
        try:
            order = order_rules.place_order(
                request.user,
                data.get("products") or data.get("items") or data.get("product") or [],
                data.get("channel"),
                data.get("payment_method"),
                data.get("promo_code") or data.get("promo"),
            )
        except StoreError as exc:
            return store_error(exc)
        return JsonResponse({"order": order_json(_fresh(order))}, status=201)
    return error(405, "method_not_allowed", "Pakai GET atau POST.")


@require_GET
@api_login_required
def order_detail(request, order_id):
    """The order's fields at the top level (with items and refunds); "order" repeats them for older clients."""
    try:
        order = order_rules.get_order_for(request.user, order_id)
    except StoreError as exc:
        return store_error(exc)
    data = order_json(order)
    return JsonResponse({**data, "order": data})


def promo_json(promo):
    return {
        "code": promo.code,
        "name": promo.name,
        "cashback_percent": promo.cashback_percent,
        "max_cashback": promo.max_cashback,
        "min_purchase": promo.min_purchase,
        "max_claims_per_player": promo.max_claims_per_player,
        "valid_until": promo.valid_until.isoformat(),
    }


@require_GET
@api_login_required
def promos(request):
    return JsonResponse({"promos": [promo_json(p) for p in promo_rules.active_promos()]})


@csrf_exempt
@require_POST
@api_login_required
def refund(request, order_id):
    data = read_json(request)
    if data is None:
        return error(400, "invalid_json", "Kirim body JSON.")
    try:
        order = backoffice.refund_order(request.user, order_id, data.get("reason", ""))
    except StoreError as exc:
        return store_error(exc)
    return JsonResponse({"order": order_json(_fresh(order))})


@csrf_exempt
@require_POST
@api_login_required
def refund_item(request, order_id, item_id):
    """A player refunds one item of their own order. 200 {"refund": amount, "order": {...}}; 409 already_refunded."""
    try:
        item = backoffice.refund_item(request.user, order_id, item_id)
    except StoreError as exc:
        return store_error(exc)
    order = order_rules.get_order_for(request.user, order_id)
    return JsonResponse({"refund": item.refund_amount, "order": order_json(order)})


@require_GET
@api_login_required
def settlement(request):
    try:
        report = backoffice.settlement(request.user, backoffice.parse_day(request.GET.get("date")))
    except StoreError as exc:
        return store_error(exc)
    return JsonResponse(report)


def run_json(run):
    if run is None:
        return None
    return {
        "id": run.pk,
        "target": run.target,
        "started_at": run.started_at.isoformat(),
        "finished_at": run.finished_at.isoformat() if run.finished_at else None,
        "checked": run.checked,
        "failed": run.failed,
        "ok": run.ok,
    }


@require_GET
@api_login_required
def synthetic_latest(request):
    try:
        synthetic.require_ops(request.user)
    except StoreError as exc:
        return store_error(exc)
    run = synthetic.latest_run()
    alert = synthetic.open_alert()
    return JsonResponse(
        {
            "run": run_json(run),
            "matrix": synthetic.matrix(run),
            "open_alert": synthetic.alert_json(alert) if alert else None,
        }
    )


@csrf_exempt
@require_POST
@api_login_required
def synthetic_run(request):
    try:
        synthetic.require_ops(request.user)
        run = synthetic.run_check()
    except StoreError as exc:
        return store_error(exc)
    return JsonResponse({"run": run_json(run)}, status=201)


@require_GET
@api_login_required
def alerts(request):
    try:
        synthetic.require_ops(request.user)
    except StoreError as exc:
        return store_error(exc)
    items = synthetic.Alert.objects.select_related("acknowledged_by__user")
    if request.GET.get("open") == "1":
        items = items.filter(resolved_at__isnull=True)
    return JsonResponse({"alerts": [synthetic.alert_json(a) for a in items[:50]]})


@csrf_exempt
@require_POST
@api_login_required
def alert_ack(request, alert_id):
    try:
        alert = synthetic.acknowledge(request.user, alert_id)
    except StoreError as exc:
        return store_error(exc)
    return JsonResponse({"alert": synthetic.alert_json(alert)})


@csrf_exempt
@require_POST
@api_login_required
def outage(request):
    """Demo switch. Body: {"kind": "partner"|"payment_method", "code": "...", "down": true|false}."""
    data = read_json(request)
    if data is None:
        return error(400, "invalid_json", "Kirim body JSON.")
    try:
        item = synthetic.set_outage(request.user, data.get("kind"), data.get("code"), data.get("down"))
    except StoreError as exc:
        return store_error(exc)
    return JsonResponse({"kind": data["kind"], "code": item.code, "down": item.simulate_outage})
