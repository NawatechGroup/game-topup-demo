"""Business rules for reimbursement claims. Views and the API call these; they never change data directly."""

import datetime

from django.utils import timezone

from .models import Category, Claim, ClaimStatus, Role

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


def claims_for(user, scope="mine", status=None):
    """Claims the user may list. scope: mine, team (managers: direct reports) or all (finance)."""
    employee = user.employee
    base = Claim.objects.select_related("category", "employee__user")
    if scope == "mine":
        items = base.filter(employee=employee)
    elif scope == "team":
        if employee.role != Role.MANAGER:
            raise ClaimError("not_manager", "Only managers can see team claims.", status=403)
        items = base.filter(employee__manager=employee)
    elif scope == "all":
        if employee.role != Role.FINANCE:
            raise ClaimError("not_finance", "Only finance can see all claims.", status=403)
        items = base
    else:
        raise ClaimError("invalid_scope", f"Unknown scope '{scope}'.")
    if status:
        if status not in ClaimStatus.values:
            raise ClaimError("invalid_status_filter", f"Unknown status '{status}'.")
        items = items.filter(status=status)
    return items


def is_manager_of(user, claim):
    return claim.employee.manager_id is not None and claim.employee.manager_id == user.employee.pk


def can_view(user, claim):
    return (
        claim.employee_id == user.employee.pk
        or is_manager_of(user, claim)
        or user.employee.role == Role.FINANCE
    )


def get_claim_for(user, claim_id):
    claim = Claim.objects.select_related("category", "employee__user").filter(pk=claim_id).first()
    if claim is None or not can_view(user, claim):
        raise ClaimError("not_found", "Claim not found.", status=404)
    return claim


def _decide(user, claim_id, new_status, note):
    claim = get_claim_for(user, claim_id)
    if not is_manager_of(user, claim):
        raise ClaimError("not_manager", "Only the employee's manager can decide on this claim.", status=403)
    if claim.status != ClaimStatus.SUBMITTED:
        raise ClaimError("invalid_status", f"Only submitted claims can be decided; this one is {claim.status}.", status=409)
    note = (note or "").strip()
    if len(note) > MAX_DESCRIPTION_LENGTH:
        raise ClaimError("note_too_long", f"Keep the note under {MAX_DESCRIPTION_LENGTH} characters.")
    claim.status = new_status
    claim.decided_by = user.employee
    claim.decided_at = timezone.now()
    claim.decision_note = note
    claim.save(update_fields=["status", "decided_by", "decided_at", "decision_note"])
    return claim


def approve_claim(user, claim_id, note=""):
    """The employee's manager approves a submitted claim."""
    return _decide(user, claim_id, ClaimStatus.APPROVED, note)


def reject_claim(user, claim_id, note):
    """The employee's manager rejects a submitted claim. A reason is required."""
    if not (note or "").strip():
        raise ClaimError("note_required", "Give a reason when rejecting a claim.")
    return _decide(user, claim_id, ClaimStatus.REJECTED, note)


def pay_claim(user, claim_id):
    """Finance marks an approved claim as paid."""
    claim = get_claim_for(user, claim_id)
    if user.employee.role != Role.FINANCE:
        raise ClaimError("not_finance", "Only finance can mark claims as paid.", status=403)
    if claim.status != ClaimStatus.APPROVED:
        raise ClaimError("invalid_status", f"Only approved claims can be paid; this one is {claim.status}.", status=409)
    claim.status = ClaimStatus.PAID
    claim.paid_by = user.employee
    claim.paid_at = timezone.now()
    claim.save(update_fields=["status", "paid_by", "paid_at"])
    return claim
