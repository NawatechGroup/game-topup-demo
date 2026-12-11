"""JSON API. Session login; CSRF is off for /api/ because this is a demo for automated tests."""

from functools import wraps

from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from .models import Category
from .utils import read_json


def error(status, code, message):
    return JsonResponse({"error": {"code": code, "message": message}}, status=status)


def api_login_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return error(401, "not_authenticated", "Log in first.")
        if not hasattr(request.user, "employee"):
            return error(403, "no_profile", "This user has no HR profile.")
        return view(request, *args, **kwargs)

    return wrapper


def user_json(user):
    profile = user.employee
    return {
        "username": user.username,
        "name": user.first_name,
        "role": profile.role,
        "department": profile.department,
        "manager": profile.manager.user.username if profile.manager else None,
    }


def category_json(category):
    return {"code": category.code, "name": category.name, "limit_amount": category.limit_amount}


@csrf_exempt
@require_POST
def login_view(request):
    data = read_json(request)
    if data is None:
        return error(400, "invalid_json", "Send a JSON body.")
    user = authenticate(request, username=data.get("username", ""), password=data.get("password", ""))
    if user is None:
        return error(401, "invalid_credentials", "Wrong username or password, or the account is locked.")
    login(request, user)
    return JsonResponse({"user": user_json(user)} if hasattr(user, "employee") else {"user": {"username": user.username}})


@csrf_exempt
@require_POST
def logout_view(request):
    logout(request)
    return JsonResponse({"status": "logged_out"})


@require_GET
@api_login_required
def me(request):
    return JsonResponse({"user": user_json(request.user)})


@require_GET
@api_login_required
def categories(request):
    items = Category.objects.filter(is_active=True)
    return JsonResponse({"categories": [category_json(c) for c in items]})
