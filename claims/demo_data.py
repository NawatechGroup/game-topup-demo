"""Dummy data for the demo and the tests. No real people or amounts."""

DEMO_PASSWORD = "demo-pass-123"

CATEGORIES = [
    # code, name, limit per claim (IDR)
    ("meal", "Meal", 150_000),
    ("transport", "Transport", 500_000),
    ("accommodation", "Accommodation", 1_500_000),
    ("medical", "Medical", 2_000_000),
]

USERS = [
    # username, first name, role, department, manager username, active
    ("budi", "Budi", "manager", "Platform", None, True),
    ("citra", "Citra", "finance", "Finance", None, True),
    ("andi", "Andi", "employee", "Platform", "budi", True),
    ("eka", "Eka", "employee", "Platform", "budi", True),
    # Locked account: shows how the QA agent reports an environment issue.
    ("dewi", "Dewi", "employee", "Platform", "budi", False),
]


def load(stdout=None):
    """Create or update the demo categories and users. Safe to run twice."""
    from django.contrib.auth import get_user_model

    from .models import Category, Employee

    User = get_user_model()
    for code, name, limit in CATEGORIES:
        Category.objects.update_or_create(code=code, defaults={"name": name, "limit_amount": limit, "is_active": True})

    profiles = {}
    for username, first_name, role, department, _manager, active in USERS:
        user, _ = User.objects.get_or_create(username=username)
        user.first_name = first_name
        user.email = f"{username}@example.com"
        user.is_active = active
        user.set_password(DEMO_PASSWORD)
        user.save()
        profile, _ = Employee.objects.update_or_create(user=user, defaults={"role": role, "department": department})
        profiles[username] = profile

    for username, *_rest, manager, _active in USERS:
        profiles[username].manager = profiles.get(manager) if manager else None
        profiles[username].save()

    if stdout is not None:
        stdout.write(f"Loaded {len(CATEGORIES)} categories and {len(USERS)} users (password: {DEMO_PASSWORD}).")
