"""Test-setup API for automated QA runs. On only with SEED_API=1 (the container image turns it on); 404 otherwise.

POST /api/test/orders           {"items": ["300 Permata"], "promo": "HEMAT10", "phone": "0891..."} -> 201 {"order_id": n}
                                Buys with the normal rules (payment "ewallet" and route "app" unless given) and signs
                                this client in as that player, so the next request can open /orders/<n>.
POST /api/test/synthetic/run    -> 200 {"checked": 33, "failed": 0, "ok": true, "failures": [...]}
POST /api/test/outage           {"kind": "partner", "code": "mitra-b", "down": true} -> 200
"""

from functools import wraps

from django.conf import settings
from django.contrib.auth import login
from django.http import Http404, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from . import orders as order_rules
from . import phone_login, synthetic
from .errors import StoreError
from .models import Partner, PaymentMethod, Role, SyntheticOutcome
from .utils import read_json

DEFAULT_PHONE = "081234567890"


def seed_api(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not settings.SEED_API:
            raise Http404
        return view(request, *args, **kwargs)

    return csrf_exempt(require_POST(wrapper))


def _error(exc):
    return JsonResponse({"error": {"code": exc.code, "message": exc.message}}, status=exc.status)


def _session_phone(request):
    profile = getattr(request.user, "profile", None) if request.user.is_authenticated else None
    if profile is not None and profile.role == Role.PLAYER and profile.phone:
        return profile.phone
    return None


@seed_api
def create_order(request):
    data = read_json(request)
    if data is None:
        return JsonResponse({"error": {"code": "invalid_json", "message": "Kirim body JSON."}}, status=400)
    phone = data.get("phone") or _session_phone(request) or DEFAULT_PHONE
    try:
        profile = phone_login.player_for_phone(phone)
        login(request, profile.user, backend="django.contrib.auth.backends.ModelBackend")
        order = order_rules.place_order(
            profile.user,
            data.get("items") or data.get("products") or [],
            data.get("channel") or "app",
            data.get("payment_method") or "ewallet",
            data.get("promo") or data.get("promo_code") or None,
        )
    except StoreError as exc:
        return _error(exc)
    return JsonResponse({"order_id": order.pk, "status": order.status, "phone": profile.phone}, status=201)


@seed_api
def synthetic_run(request):
    run = synthetic.run_check()
    failures = [
        {"partner": r.partner.code, "channel": r.channel, "payment_method": r.payment_method.code, "detail": r.detail}
        for r in run.results.select_related("partner", "payment_method").filter(outcome=SyntheticOutcome.FAILED)
    ]
    alert = synthetic.open_alert()
    return JsonResponse(
        {
            "checked": run.checked,
            "failed": run.failed,
            "ok": run.ok,
            "failures": failures,
            "alert_open": alert is not None,
        }
    )


@seed_api
def outage(request):
    data = read_json(request)
    if data is None:
        return JsonResponse({"error": {"code": "invalid_json", "message": "Kirim body JSON."}}, status=400)
    kind = data.get("kind", "partner")
    model = {"partner": Partner, "payment_method": PaymentMethod}.get(kind)
    down = data.get("down")
    if model is None:
        return _error(StoreError("invalid_kind", "kind harus 'partner' atau 'payment_method'."))
    if not isinstance(down, bool):
        return _error(StoreError("invalid_down", "down harus true atau false."))
    if not model.objects.filter(code=data.get("code")).update(simulate_outage=down):
        return _error(StoreError("not_found", f"'{data.get('code')}' tidak ditemukan.", status=404))
    return JsonResponse({"kind": kind, "code": data["code"], "down": down})
