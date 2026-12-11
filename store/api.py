"""JSON API. Session login; CSRF is off for /api/ because this demo is driven by automated tests."""

from functools import wraps

from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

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
