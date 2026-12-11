"""Simple web pages. The same rules as the API, through claims.services."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from . import services
from .models import Category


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
