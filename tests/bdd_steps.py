"""Shared Gherkin steps (pytest-bdd) for the HR Reimbursement demo.

Reuse these in any .feature file. The full list, with examples, is in
docs/test-conventions.md. Add a new shared step here only when several
features need it; one-off steps belong next to the feature's test module.

Fixtures used here come from tests/conftest.py.
"""

import datetime

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.utils import timezone
from pytest_bdd import given, parsers, then, when

from claims import demo_data, services
from claims.models import Category, Claim

ROLE_ALIASES = {
    "employee": "employee",
    "other employee": "other employee",
    "manager": "manager",
    "finance officer": "finance",
}


def _date(days_ago):
    return (timezone.localdate() - datetime.timedelta(days=days_ago)).isoformat()


def _claim_from(response):
    try:
        return response.json().get("claim")
    except ValueError:
        return None


# ---------- Given ----------


@given("the demo data is loaded")
def _demo_data(seed):
    """Categories, users and roles from claims/demo_data.py."""


@given(parsers.parse("I am logged in as the {role}"), target_fixture="actor")
def logged_in_as_role(clients, role):
    if role not in ROLE_ALIASES:
        pytest.fail(f"Unknown role '{role}'. Use one of: {', '.join(ROLE_ALIASES)}")
    return clients[ROLE_ALIASES[role]]


@given(parsers.parse('I am logged in as "{username}"'), target_fixture="actor")
def logged_in_as_user(seed, username):
    client = Client()
    if not client.login(username=username, password=demo_data.DEMO_PASSWORD):
        pytest.fail(f"Environment issue: test account '{username}' cannot log in (locked, missing or wrong password).")
    return client


@given("I am not logged in", target_fixture="actor")
def not_logged_in():
    return Client()


@given(parsers.parse('the "{category}" category has a limit of {amount:d}'))
def category_limit(seed, category, amount):
    Category.objects.filter(code=category).update(limit_amount=amount)


@given(parsers.parse('the "{category}" category is inactive'))
def category_inactive(seed, category):
    Category.objects.filter(code=category).update(is_active=False)


@given(parsers.parse('{username} has a submitted "{category}" claim of {amount:d}'), target_fixture="claim")
def existing_submitted_claim(seed, username, category, amount):
    user = get_user_model().objects.get(username=username)
    return services.submit_claim(user, category, amount, _date(1), "Created by a test step")


@given(parsers.parse('{username} has an approved "{category}" claim of {amount:d}'), target_fixture="claim")
def existing_approved_claim(seed, username, category, amount):
    user = get_user_model().objects.get(username=username)
    claim = services.submit_claim(user, category, amount, _date(1), "Created by a test step")
    return services.approve_claim(user.employee.manager.user, claim.pk, "Approved by a test step")


# ---------- When ----------


def _submit(actor, post_json, category, amount, expense_date, description="Created by a test step"):
    body = {"category": category, "amount": amount, "expense_date": expense_date, "description": description}
    return post_json(actor, "/api/claims", body)


@when(parsers.parse('I submit a "{category}" claim of {amount:d}'), target_fixture="response")
def submit_claim(actor, post_json, category, amount):
    return _submit(actor, post_json, category, amount, _date(1))


@when(parsers.parse('I submit a "{category}" claim of {amount:d} dated {days:d} days ago'), target_fixture="response")
def submit_claim_days_ago(actor, post_json, category, amount, days):
    return _submit(actor, post_json, category, amount, _date(days))


@when(parsers.parse('I submit a "{category}" claim of {amount:d} dated tomorrow'), target_fixture="response")
def submit_claim_tomorrow(actor, post_json, category, amount):
    return _submit(actor, post_json, category, amount, _date(-1))


@when("I approve the claim", target_fixture="response")
def approve(actor, post_json, claim):
    return post_json(actor, f"/api/claims/{claim.pk}/approve", {})


@when(parsers.parse('I approve the claim with note "{note}"'), target_fixture="response")
def approve_with_note(actor, post_json, claim, note):
    return post_json(actor, f"/api/claims/{claim.pk}/approve", {"note": note})


@when(parsers.parse('I reject the claim with note "{note}"'), target_fixture="response")
def reject_with_note(actor, post_json, claim, note):
    return post_json(actor, f"/api/claims/{claim.pk}/reject", {"note": note})


@when("I reject the claim without a note", target_fixture="response")
def reject_without_note(actor, post_json, claim):
    return post_json(actor, f"/api/claims/{claim.pk}/reject", {})


@when("I pay the claim", target_fixture="response")
def pay(actor, post_json, claim):
    return post_json(actor, f"/api/claims/{claim.pk}/pay")


@when("I open the claim", target_fixture="response")
def open_claim(actor, claim):
    return actor.get(f"/api/claims/{claim.pk}")


@when(parsers.parse('I list claims with scope "{scope}"'), target_fixture="response")
def list_claims(actor, scope):
    return actor.get(f"/api/claims?scope={scope}")


# ---------- Then ----------


@then(parsers.parse("the response status is {status:d}"))
def response_status(response, status):
    assert response.status_code == status, f"Expected HTTP {status}, got {response.status_code}: {response.content[:300]!r}"


@then(parsers.parse('the error code is "{code}"'))
def error_code(response, code):
    body = response.json()
    assert "error" in body, f"Expected an error, got: {body}"
    assert body["error"]["code"] == code


@then(parsers.parse('the claim status is "{status}"'))
def claim_status(response, status):
    claim = _claim_from(response)
    assert claim is not None, f"The response has no claim: {response.content[:300]!r}"
    assert claim["status"] == status


@then(parsers.parse('the stored claim status is "{status}"'))
def stored_claim_status(claim, status):
    claim.refresh_from_db()
    assert claim.status == status


@then(parsers.parse("the list has {count:d} claims"))
def list_count(response, count):
    assert len(response.json()["claims"]) == count


@then(parsers.parse("{count:d} claims are saved"))
def saved_count(count):
    assert Claim.objects.count() == count
