"""Business rules for reimbursement claims. Views and the API call these; they never change data directly."""

import datetime

from django.utils import timezone

from .models import Category, Claim, ClaimStatus

MAX_CLAIM_AGE_DAYS = 90
MAX_DESCRIPTION_LENGTH = 200


class ClaimError(Exception):
    """A rule was broken. code is stable and safe to show; status is the HTTP status the API returns."""

    def __init__(self, code, message, status=400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def _parse_amount(amount):
    if isinstance(amount, bool) or not isinstance(amount, int):
        raise ClaimError("invalid_amount", "Amount must be a whole number of rupiah.")
    if amount <= 0:
        raise ClaimError("invalid_amount", "Amount must be more than 0.")
    return amount


def _parse_date(value):
    if isinstance(value, datetime.date):
        return value
    try:
        return datetime.date.fromisoformat(str(value))
    except ValueError:
        raise ClaimError("invalid_date", "Expense date must look like 2026-12-01.") from None


def submit_claim(user, category_code, amount, expense_date, description=""):
    """Create a claim for the user's own expense. Returns the new Claim."""
    employee = user.employee
    category = Category.objects.filter(code=category_code, is_active=True).first()
    if category is None:
        raise ClaimError("unknown_category", f"There is no active category '{category_code}'.")

    amount = _parse_amount(amount)
    expense_date = _parse_date(expense_date)
    today = timezone.localdate()
    if expense_date > today:
        raise ClaimError("future_date", "The expense date can't be in the future.")
    if (today - expense_date).days > MAX_CLAIM_AGE_DAYS:
        raise ClaimError("expense_too_old", f"Expenses older than {MAX_CLAIM_AGE_DAYS} days can't be claimed.")

    description = (description or "").strip()
    if len(description) > MAX_DESCRIPTION_LENGTH:
        raise ClaimError("description_too_long", f"Keep the description under {MAX_DESCRIPTION_LENGTH} characters.")

    return Claim.objects.create(
        employee=employee,
        category=category,
        amount=amount,
        expense_date=expense_date,
        description=description,
        status=ClaimStatus.SUBMITTED,
    )


def claims_for(user, scope="mine"):
    """Claims the user may list. scope: mine."""
    if scope == "mine":
        return Claim.objects.filter(employee=user.employee).select_related("category", "employee__user")
    raise ClaimError("invalid_scope", f"Unknown scope '{scope}'.")


def can_view(user, claim):
    return claim.employee_id == user.employee.pk


def get_claim_for(user, claim_id):
    claim = Claim.objects.select_related("category", "employee__user").filter(pk=claim_id).first()
    if claim is None or not can_view(user, claim):
        raise ClaimError("not_found", "Claim not found.", status=404)
    return claim
