"""The test-setup API (SEED_API=1 only), used by automated QA runs."""

import json

import pytest
from django.test import Client

from store.models import Order, Partner, Profile, PromoClaim


@pytest.fixture
def seed_api(settings, seed):
    settings.SEED_API = True


def post(client, url, data):
    return client.post(url, data=json.dumps(data), content_type="application/json")


@pytest.mark.parametrize("url", ["/api/test/orders", "/api/test/synthetic/run", "/api/test/outage"])
def test_off_unless_seed_api(client, seed, url):
    assert post(client, url, {}).status_code == 404


def test_get_is_not_allowed(client, seed_api):
    assert client.get("/api/test/orders").status_code == 405


def test_create_order_for_a_phone_and_sign_in(client, seed_api):
    response = post(client, "/api/test/orders", {"items": ["300 Permata", "100 Koin"], "promo": "HEMAT10", "phone": "089100000001"})

    assert response.status_code == 201
    order = Order.objects.get(pk=response.json()["order_id"])
    assert (order.price, order.cashback, order.status) == (80_000, 8_000, "delivered")
    assert order.player.phone == "089100000001"
    page = client.get(f"/orders/{order.pk}")  # the same client is now that player
    assert page.status_code == 200
    assert "<td>300 Permata</td>" in page.content.decode()


def test_signed_in_player_is_used_when_no_phone_is_given(seed_api):
    client = Client()
    first = post(client, "/api/test/orders", {"items": ["nq-60"], "phone": "089100000002"})

    second = post(client, "/api/test/orders", {"items": ["kk-100"]})

    assert second.json()["phone"] == "089100000002"
    assert Order.objects.get(pk=second.json()["order_id"]).player == Order.objects.get(pk=first.json()["order_id"]).player


def test_default_phone_without_session(client, seed_api):
    response = post(client, "/api/test/orders", {"items": ["nq-60"]})

    assert response.json()["phone"] == "081234567890"


def test_store_rules_still_apply(client, seed_api):
    response = post(client, "/api/test/orders", {"items": ["nq-60"], "promo": "LAMA50", "phone": "089100000003"})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "promo_expired"


def test_payment_and_route_can_be_chosen(client, seed_api):
    response = post(
        client, "/api/test/orders", {"items": ["kk-100"], "phone": "089100000004", "channel": "ussd", "payment_method": "pulsa"}
    )

    order = Order.objects.get(pk=response.json()["order_id"])
    assert (order.channel, order.payment_method.code) == ("ussd", "pulsa")


def test_staff_numbers_are_refused(client, seed_api):
    response = post(client, "/api/test/orders", {"items": ["nq-60"], "phone": "081200000003"})

    assert response.status_code == 403


def test_promo_claims_are_recorded(client, seed_api):
    post(client, "/api/test/orders", {"items": ["nq-300"], "promo": "HEMAT10", "phone": "089100000005"})

    assert PromoClaim.objects.filter(player=Profile.objects.get(phone="089100000005")).count() == 1


def test_synthetic_run_reports_failures(client, seed_api):
    ok = post(client, "/api/test/synthetic/run", {}).json()
    assert (ok["checked"], ok["failed"], ok["ok"], ok["alert_open"]) == (33, 0, True, False)

    assert post(client, "/api/test/outage", {"kind": "partner", "code": "mitra-b", "down": True}).status_code == 200
    down = post(client, "/api/test/synthetic/run", {}).json()

    assert (down["failed"], down["ok"], down["alert_open"]) == (11, False, True)
    assert {f["partner"] for f in down["failures"]} == {"mitra-b"}
    assert {f["detail"] for f in down["failures"]} == {"partner_timeout"}


def test_outage_switch_back(client, seed_api):
    post(client, "/api/test/outage", {"code": "mitra-a", "down": True})
    post(client, "/api/test/outage", {"code": "mitra-a", "down": False})

    assert Partner.objects.get(code="mitra-a").simulate_outage is False


@pytest.mark.parametrize(
    "body,status,code",
    [
        ({"kind": "router", "code": "x", "down": True}, 400, "invalid_kind"),
        ({"code": "mitra-a", "down": "yes"}, 400, "invalid_down"),
        ({"code": "mitra-z", "down": True}, 404, "not_found"),
    ],
)
def test_outage_validation(client, seed_api, body, status, code):
    response = post(client, "/api/test/outage", body)

    assert response.status_code == status
    assert response.json()["error"]["code"] == code
