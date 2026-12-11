import datetime

import pytest
from django.utils import timezone

from claims.models import Claim


def days_ago(n):
    return (timezone.localdate() - datetime.timedelta(days=n)).isoformat()


@pytest.fixture
def submit(employee_client, post_json, categories):
    def _submit(**overrides):
        body = {"category": "meal", "amount": 75_000, "expense_date": days_ago(1), "description": "Team lunch"}
        body.update(overrides)
        return post_json(employee_client, "/api/claims", body)

    return _submit


def test_submit_a_valid_claim(submit):
    response = submit()

    assert response.status_code == 201
    claim = response.json()["claim"]
    assert claim["status"] == "submitted"
    assert claim["employee"] == "andi"
    assert claim["category"] == "meal"
    assert claim["amount"] == 75_000


def test_claim_is_saved(submit):
    submit()

    assert Claim.objects.count() == 1


@pytest.mark.parametrize(
    "overrides,code",
    [
        ({"amount": 0}, "invalid_amount"),
        ({"amount": -5_000}, "invalid_amount"),
        ({"amount": "75000"}, "invalid_amount"),
        ({"amount": 12.5}, "invalid_amount"),
        ({"category": "travel-abroad"}, "unknown_category"),
        ({"expense_date": "01/12/2026"}, "invalid_date"),
        ({"expense_date": days_ago(-1)}, "future_date"),
        ({"expense_date": days_ago(91)}, "expense_too_old"),
        ({"description": "x" * 201}, "description_too_long"),
    ],
)
def test_submit_rejects_bad_input(submit, overrides, code):
    response = submit(**overrides)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == code
    assert Claim.objects.count() == 0


def test_expense_exactly_90_days_old_is_accepted(submit):
    assert submit(expense_date=days_ago(90)).status_code == 201


def test_submit_needs_login(client, seed, post_json):
    response = post_json(client, "/api/claims", {"category": "meal", "amount": 1, "expense_date": days_ago(1)})

    assert response.status_code == 401


def test_list_shows_only_my_claims(submit, other_employee_client, post_json):
    submit()
    post_json(other_employee_client, "/api/claims", {"category": "meal", "amount": 10_000, "expense_date": days_ago(1)})

    response = other_employee_client.get("/api/claims")

    claims = response.json()["claims"]
    assert [c["employee"] for c in claims] == ["eka"]


def test_list_rejects_unknown_scope(employee_client, seed):
    response = employee_client.get("/api/claims?scope=everything")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_scope"


def test_detail_hides_other_peoples_claims(submit, other_employee_client):
    claim_id = submit().json()["claim"]["id"]

    response = other_employee_client.get(f"/api/claims/{claim_id}")

    assert response.status_code == 404


def test_detail_shows_my_claim(submit, employee_client):
    claim_id = submit().json()["claim"]["id"]

    response = employee_client.get(f"/api/claims/{claim_id}")

    assert response.json()["claim"]["id"] == claim_id


def test_web_page_lists_and_submits(employee_client, categories):
    page = employee_client.get("/")
    assert page.status_code == 200
    assert b"No claims yet." in page.content

    response = employee_client.post(
        "/", {"category": "transport", "amount": "120000", "expense_date": days_ago(2), "description": "Taxi"}, follow=True
    )

    assert b"Claim submitted." in response.content
    assert b"IDR 120,000" in response.content


def test_web_page_shows_rule_errors(employee_client, categories):
    response = employee_client.post("/", {"category": "meal", "amount": "0", "expense_date": days_ago(1)})

    assert b"Amount must be more than 0." in response.content


def test_web_page_needs_login(client):
    response = client.get("/")

    assert response.status_code == 302
    assert "/accounts/login/" in response["Location"]
