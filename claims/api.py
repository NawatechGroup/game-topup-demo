"""JSON API. Session login; CSRF is off for /api/ because this is a demo for automated tests."""

from functools import wraps

from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from . import services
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


def claim_json(claim):
    return {
        "id": claim.pk,
        "employee": claim.employee.user.username,
        "category": claim.category.code,
        "amount": claim.amount,
        "expense_date": claim.expense_date.isoformat(),
        "description": claim.description,
        "status": claim.status,
        "created_at": claim.created_at.isoformat(),
        "decided_by": claim.decided_by.user.username if claim.decided_by else None,
        "decided_at": claim.decided_at.isoformat() if claim.decided_at else None,
        "decision_note": claim.decision_note,
        "paid_by": claim.paid_by.user.username if claim.paid_by else None,
        "paid_at": claim.paid_at.isoformat() if claim.paid_at else None,
    }


def claim_error(exc):
    return error(exc.status, exc.code, exc.message)


@csrf_exempt
@api_login_required
def claims(request):
    """GET: list claims (?scope=mine|team|all, ?status=...). POST: submit a claim."""
    if request.method == "GET":
        try:
            items = services.claims_for(request.user, request.GET.get("scope", "mine"), request.GET.get("status"))
        except services.ClaimError as exc:
            return claim_error(exc)
        return JsonResponse({"claims": [claim_json(c) for c in items]})
    if request.method == "POST":
        data = read_json(request)
        if data is None:
            return error(400, "invalid_json", "Send a JSON body.")
        try:
            claim = services.submit_claim(
                request.user,
                data.get("category"),
                data.get("amount"),
                data.get("expense_date"),
                data.get("description", ""),
            )
        except services.ClaimError as exc:
            return claim_error(exc)
        return JsonResponse({"claim": claim_json(claim)}, status=201)
    return error(405, "method_not_allowed", "Use GET or POST.")


@require_GET
@api_login_required
def claim_detail(request, claim_id):
    try:
        claim = services.get_claim_for(request.user, claim_id)
    except services.ClaimError as exc:
        return claim_error(exc)
    return JsonResponse({"claim": claim_json(claim)})


def _decision(request, claim_id, action):
    data = read_json(request)
    if data is None:
        return error(400, "invalid_json", "Send a JSON body.")
    try:
        claim = action(request.user, claim_id, data.get("note", ""))
    except services.ClaimError as exc:
        return claim_error(exc)
    return JsonResponse({"claim": claim_json(claim)})


@csrf_exempt
@require_POST
@api_login_required
def approve(request, claim_id):
    return _decision(request, claim_id, services.approve_claim)


@csrf_exempt
@require_POST
@api_login_required
def reject(request, claim_id):
    return _decision(request, claim_id, services.reject_claim)


@csrf_exempt
@require_POST
@api_login_required
def pay(request, claim_id):
    try:
        claim = services.pay_claim(request.user, claim_id)
    except services.ClaimError as exc:
        return claim_error(exc)
    return JsonResponse({"claim": claim_json(claim)})
