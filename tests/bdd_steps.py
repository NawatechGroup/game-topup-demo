"""Shared Gherkin steps (pytest-bdd) for the game top-up store demo.

Reuse these in any .feature file. The full list, with examples, is in
docs/test-conventions.md. Add a new shared step here only when several
features need it; one-off steps belong next to the feature's test module.

Fixtures used here come from tests/conftest.py.
"""

import pytest
from django.test import Client
from pytest_bdd import given, parsers, then, when

from store import demo_data

ROLES = ("player", "other player", "ops agent", "finance officer")


# ---------- Given ----------


@given("the demo data is loaded")
def _demo_data(seed):
    """Games, products, partners, payment types and users from store/demo_data.py."""


@given(parsers.parse("I am logged in as the {role}"), target_fixture="actor")
def logged_in_as_role(clients, role):
    if role not in ROLES:
        pytest.fail(f"Unknown role '{role}'. Use one of: {', '.join(ROLES)}")
    return clients[role]


@given(parsers.parse('I am logged in as "{username}"'), target_fixture="actor")
def logged_in_as_user(seed, username):
    client = Client()
    if not client.login(username=username, password=demo_data.DEMO_PASSWORD):
        pytest.fail(f"Environment issue: test account '{username}' cannot log in (locked, missing or wrong password).")
    return client


@given("I am not logged in", target_fixture="actor")
def not_logged_in():
    return Client()


# ---------- When ----------


@when("I open the catalog", target_fixture="response")
def open_catalog(actor):
    return actor.get("/api/catalog")


@when("I open my profile", target_fixture="response")
def open_profile(actor):
    return actor.get("/api/me")


# ---------- Then ----------


@then(parsers.parse("the response status is {status:d}"))
def response_status(response, status):
    assert response.status_code == status, f"Expected HTTP {status}, got {response.status_code}: {response.content[:300]!r}"


@then(parsers.parse('the error code is "{code}"'))
def error_code(response, code):
    body = response.json()
    assert "error" in body, f"Expected an error, got: {body}"
    assert body["error"]["code"] == code


@then(parsers.parse('route "{channel}" accepts only "{methods}"'))
def route_accepts(response, channel, methods):
    channels = {c["code"]: c["payment_methods"] for c in response.json()["channels"]}
    assert channels[channel] == [m.strip() for m in methods.split(",")]
