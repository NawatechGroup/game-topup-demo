"""Shared Gherkin steps (pytest-bdd) for the game top-up store demo.

Reuse these in any .feature file. The full list, with examples, is in
docs/test-conventions.md. Add a new shared step here only when several
features need it; one-off steps belong next to the feature's test module.

Fixtures used here come from tests/conftest.py.
"""

import pytest
from django.test import Client
from pytest_bdd import given, parsers, then, when

from store import demo_data, orders, synthetic
from store.models import Order, PaymentMethod, Partner, Profile, Promo, PromoClaim, SyntheticResult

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


def _user(username):
    from django.contrib.auth import get_user_model

    return get_user_model().objects.get(username=username)


@given(parsers.parse('{username} has bought "{product}" via "{channel}" with "{method:w}"'), target_fixture="order")
def existing_order(seed, username, product, channel, method):
    return orders.place_order(_user(username), product, channel, method)


@given(
    parsers.parse('{username} has bought "{product}" via "{channel}" with "{method:w}" using promo "{code}"'),
    target_fixture="order",
)
def existing_order_with_promo(seed, username, product, channel, method, code):
    return orders.place_order(_user(username), product, channel, method, code)


@given(parsers.parse('promo "{code}" allows {count:d} claims per player'))
def promo_per_player(seed, code, count):
    Promo.objects.filter(code=code).update(max_claims_per_player=count)


@given(parsers.parse('promo "{code}" has a quota of {count:d}'))
def promo_quota(seed, code, count):
    Promo.objects.filter(code=code).update(quota=count)


# ---------- When ----------


@when(parsers.parse('I buy "{product}" via "{channel}" with "{method:w}"'), target_fixture="response")
def buy(actor, post_json, product, channel, method):
    return post_json(actor, "/api/orders", {"product": product, "channel": channel, "payment_method": method})


@when(parsers.parse('I buy "{product}" via "{channel}" with "{method:w}" using promo "{code}"'), target_fixture="response")
def buy_with_promo(actor, post_json, product, channel, method, code):
    body = {"product": product, "channel": channel, "payment_method": method, "promo_code": code}
    return post_json(actor, "/api/orders", body)


@when(parsers.parse('I refund the order with reason "{reason}"'), target_fixture="response")
def refund(actor, post_json, order, reason):
    return post_json(actor, f"/api/orders/{order.pk}/refund", {"reason": reason})


@when("I refund the order without a reason", target_fixture="response")
def refund_without_reason(actor, post_json, order):
    return post_json(actor, f"/api/orders/{order.pk}/refund", {})


@when("I open today's settlement", target_fixture="response")
def open_settlement(actor):
    return actor.get("/api/finance/settlement")


@given("the synthetic check runs", target_fixture="synthetic_run")
@when("the synthetic check runs", target_fixture="synthetic_run")
def synthetic_check_runs(seed):
    return synthetic.run_check()


@when("the synthetic check runs again", target_fixture="synthetic_run")
def synthetic_check_runs_again(seed):
    return synthetic.run_check()


@given(parsers.parse('partner "{partner}" is back up'))
@when(parsers.parse('partner "{partner}" is back up'))
def partner_up(seed, partner):
    Partner.objects.filter(code=partner).update(simulate_outage=False)


@when("I list the active promos", target_fixture="response")
def list_promos(actor):
    return actor.get("/api/promos")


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


@then(parsers.parse("the cashback is {amount:d}"))
def cashback_is(response, amount):
    assert _order_from(response)["cashback"] == amount


@then(parsers.parse('promo "{code}" has {count:d} claims'))
def promo_claims(code, count):
    assert PromoClaim.objects.filter(promo__code=code).count() == count


@then(parsers.parse("the refund amount is {amount:d}"))
def refund_amount(response, amount):
    assert _order_from(response)["refund_amount"] == amount


@then(parsers.parse('the settlement net for "{method}" is {amount:d}'))
def settlement_net(response, method, amount):
    rows = {r["payment_method"]: r for r in response.json()["rows"]}
    assert rows[method]["net"] == amount, rows[method]


@then(parsers.parse("the synthetic check finds {count:d} failures"))
def synthetic_failures(synthetic_run, count):
    assert synthetic_run.failed == count, f"{synthetic_run.failed} failed of {synthetic_run.checked}"


@then(parsers.parse('the synthetic result for "{partner}" via "{channel}" with "{method:w}" is "{outcome}"'))
def synthetic_result(synthetic_run, partner, channel, method, outcome):
    result = SyntheticResult.objects.get(
        run=synthetic_run, partner__code=partner, channel=channel, payment_method__code=method
    )
    assert result.outcome == outcome, f"{result.outcome} ({result.detail})"


@then("a synthetic check alert is open")
def alert_open():
    assert synthetic.open_alert() is not None, "No open alert"


@then("no synthetic check alert is open")
def no_alert_open():
    alert = synthetic.open_alert()
    assert alert is None, f"Open alert: {alert.title}"
