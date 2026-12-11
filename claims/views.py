"""Simple web pages. The same rules as the API, through claims.services."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from . import services
from .models import Category, ClaimStatus, Role


@login_required
def my_claims(request):
    if not hasattr(request.user, "employee"):
        return render(request, "claims/no_profile.html", status=403)
    if request.method == "POST":
        amount = request.POST.get("amount", "").strip()
        try:
            services.submit_claim(
                request.user,
                request.POST.get("category"),
                int(amount) if amount.isdigit() else amount,
                request.POST.get("expense_date"),
                request.POST.get("description", ""),
            )
        except services.ClaimError as exc:
            messages.error(request, exc.message)
        else:
            messages.success(request, "Claim submitted.")
            return redirect("claims:my_claims")
    return render(
        request,
        "claims/my_claims.html",
        {
            "claims": services.claims_for(request.user, "mine"),
            "categories": Category.objects.filter(is_active=True),
        },
    )


@login_required
def team_claims(request):
    """Managers approve or reject their team's submitted claims."""
    employee = getattr(request.user, "employee", None)
    if employee is None or employee.role != Role.MANAGER:
        return render(request, "claims/no_profile.html", status=403)
    if request.method == "POST":
        action = services.approve_claim if request.POST.get("action") == "approve" else services.reject_claim
        try:
            claim = action(request.user, int(request.POST.get("claim_id", 0)), request.POST.get("note", ""))
        except (services.ClaimError, ValueError) as exc:
            messages.error(request, getattr(exc, "message", "Invalid request."))
        else:
            messages.success(request, f"Claim #{claim.pk} {claim.status}.")
            return redirect("claims:team_claims")
    return render(
        request,
        "claims/team_claims.html",
        {"claims": services.claims_for(request.user, "team", ClaimStatus.SUBMITTED)},
    )


@login_required
def payments(request):
    """Finance pays approved claims."""
    employee = getattr(request.user, "employee", None)
    if employee is None or employee.role != Role.FINANCE:
        return render(request, "claims/no_profile.html", status=403)
    if request.method == "POST":
        try:
            claim = services.pay_claim(request.user, int(request.POST.get("claim_id", 0)))
        except (services.ClaimError, ValueError) as exc:
            messages.error(request, getattr(exc, "message", "Invalid request."))
        else:
            messages.success(request, f"Claim #{claim.pk} paid.")
            return redirect("claims:payments")
    return render(
        request,
        "claims/payments.html",
        {"claims": services.claims_for(request.user, "all", ClaimStatus.APPROVED)},
    )
