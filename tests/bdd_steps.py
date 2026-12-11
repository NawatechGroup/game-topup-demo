"""Shared Gherkin steps (pytest-bdd) for the game top-up store demo.

Reuse these in any .feature file. The full list, with examples, is in
docs/test-conventions.md. Add a new shared step here only when several
features need it; one-off steps belong next to the feature's test module.

Fixtures used here come from tests/conftest.py.
"""

import pytest
from django.test import Client
from pytest_bdd import given, parsers, then, when

from store import demo_data, orders
from store.models import Order, PaymentMethod, Partner, Profile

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


@given(parsers.parse('the "{method}" payment type is down'))
def payment_down(seed, method):
    PaymentMethod.objects.filter(code=method).update(simulate_outage=True)


@given(parsers.parse('partner "{partner}" is down'))
def partner_down(seed, partner):
    Partner.objects.filter(code=partner).update(simulate_outage=True)


@given(parsers.parse("{username} has a store balance of {amount:d}"))
def set_balance(seed, username, amount):
    Profile.objects.filter(user__username=username).update(balance=amount)


@given(parsers.parse('{username} has bought "{product}" via "{channel}" with "{method}"'), target_fixture="order")
def existing_order(seed, username, product, channel, method):
    from django.contrib.auth import get_user_model

    user = get_user_model().objects.get(username=username)
    return orders.place_order(user, product, channel, method)


# ---------- When ----------


@when(parsers.parse('I buy "{product}" via "{channel}" with "{method}"'), target_fixture="response")
def buy(actor, post_json, product, channel, method):
    return post_json(actor, "/api/orders", {"product": product, "channel": channel, "payment_method": method})


@when("I open the order", target_fixture="response")
def open_order(actor, order):
    return actor.get(f"/api/orders/{order.pk}")


@when(parsers.parse('I list orders with scope "{scope}"'), target_fixture="response")
def list_orders(actor, scope):
    return actor.get(f"/api/orders?scope={scope}")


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


def _order_from(response):
    try:
        return response.json().get("order")
    except ValueError:
        return None


@then(parsers.parse('the order status is "{status}"'))
def order_status(response, status):
    order = _order_from(response)
    assert order is not None, f"The response has no order: {response.content[:300]!r}"
    assert order["status"] == status, f"Expected {status}, got {order['status']} ({order.get('failure_reason')})"


@then(parsers.parse('the failure reason is "{reason}"'))
def failure_reason(response, reason):
    assert _order_from(response)["failure_reason"] == reason


@then("a voucher code is given")
def voucher_given(response):
    assert _order_from(response)["voucher_code"], "No voucher code in the order"


@then(parsers.parse("{username} has a store balance of {amount:d}"))
def balance_is(username, amount):
    assert Profile.objects.get(user__username=username).balance == amount


@then(parsers.parse("the list has {count:d} orders"))
def list_count(response, count):
    assert len(response.json()["orders"]) == count


@then(parsers.parse("{count:d} orders are saved"))
def saved_count(count):
    assert Order.objects.count() == count
