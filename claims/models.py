from django.conf import settings
from django.db import models


class Role(models.TextChoices):
    EMPLOYEE = "employee", "Employee"
    MANAGER = "manager", "Manager"
    FINANCE = "finance", "Finance"


class Employee(models.Model):
    """HR profile attached to a Django user."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="employee")
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.EMPLOYEE)
    department = models.CharField(max_length=60, blank=True)
    manager = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="direct_reports"
    )

    class Meta:
        ordering = ["user__username"]

    def __str__(self):
        return f"{self.user.username} ({self.role})"


class Category(models.Model):
    """A reimbursement category. limit_amount is in rupiah, per claim."""

    code = models.SlugField(max_length=30, unique=True)
    name = models.CharField(max_length=60)
    limit_amount = models.PositiveIntegerField(help_text="Maximum amount per claim, in IDR")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class ClaimStatus(models.TextChoices):
    SUBMITTED = "submitted", "Submitted"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"
    PAID = "paid", "Paid"


class Claim(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="claims")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="claims")
    amount = models.PositiveIntegerField(help_text="IDR")
    expense_date = models.DateField()
    description = models.CharField(max_length=200, blank=True)
    status = models.CharField(max_length=20, choices=ClaimStatus.choices, default=ClaimStatus.SUBMITTED)
    created_at = models.DateTimeField(auto_now_add=True)
    decided_by = models.ForeignKey(
        Employee, null=True, blank=True, on_delete=models.PROTECT, related_name="decided_claims"
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_note = models.CharField(max_length=200, blank=True)
    paid_by = models.ForeignKey(Employee, null=True, blank=True, on_delete=models.PROTECT, related_name="paid_claims")
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"Claim #{self.pk} {self.category.code} {self.amount} ({self.status})"
