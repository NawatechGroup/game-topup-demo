import pytest

from claims import demo_data
from claims.models import Category, Employee


def test_seed_creates_categories_with_limits(categories):
    assert {code: c.limit_amount for code, c in categories.items()} == {
        "meal": 150_000,
        "transport": 500_000,
        "accommodation": 1_500_000,
        "medical": 2_000_000,
    }


def test_seed_can_run_twice(seed):
    demo_data.load()

    assert Category.objects.count() == 4
    assert Employee.objects.count() == 5


def test_employees_report_to_the_manager(employee_user, manager_user):
    assert employee_user.employee.manager == manager_user.employee


def test_locked_account_is_inactive(locked_user):
    assert locked_user.is_active is False


@pytest.mark.parametrize("username,role", [("andi", "employee"), ("budi", "manager"), ("citra", "finance")])
def test_login_returns_the_role(client, seed, post_json, username, role):
    response = post_json(client, "/api/auth/login", {"username": username, "password": demo_data.DEMO_PASSWORD})

    assert response.status_code == 200
    assert response.json()["user"]["role"] == role


def test_login_fails_for_the_locked_account(client, seed, post_json):
    response = post_json(client, "/api/auth/login", {"username": "dewi", "password": demo_data.DEMO_PASSWORD})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_credentials"


def test_login_fails_with_a_wrong_password(client, seed, post_json):
    response = post_json(client, "/api/auth/login", {"username": "andi", "password": "wrong"})

    assert response.status_code == 401


def test_me_needs_login(client):
    response = client.get("/api/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


def test_me_shows_the_manager(employee_client):
    response = employee_client.get("/api/me")

    assert response.json()["user"] == {
        "username": "andi",
        "name": "Andi",
        "role": "employee",
        "department": "Platform",
        "manager": "budi",
    }


def test_categories_lists_active_categories(employee_client, categories):
    categories["medical"].is_active = False
    categories["medical"].save()

    response = employee_client.get("/api/categories")

    codes = [c["code"] for c in response.json()["categories"]]
    assert codes == ["accommodation", "meal", "transport"]
