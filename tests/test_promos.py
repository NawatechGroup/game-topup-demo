import datetime

import pytest
from django.utils import timezone

from store.models import Profile, Promo, PromoClaim


@pytest.fixture
def buy(player_client, post_json, seed):
    def _buy(product="nq-300", promo_code="HEMAT10", payment_method="ewallet", client=None):
        body = {"product": product, "channel": "app", "payment_method": payment_method, "promo_code": promo_code}
        return post_json(client or player_client, "/api/orders", body)

    return _buy


def balance(username):
    return Profile.objects.get(user__username=username).balance


def test_promo_gives_cashback_to_the_balance(buy):
    response = buy()

    order = response.json()["order"]
    assert order["status"] == "delivered"
    assert order["promo_code"] == "HEMAT10"
    assert order["cashback"] == 7_000
    assert balance("andi") == 50_000 + 7_000
    assert PromoClaim.objects.count() == 1


def test_cashback_is_capped(buy):
    assert buy(product="nq-1500").json()["order"]["cashback"] == 10_000


def test_promo_code_is_not_case_sensitive(buy):
    assert buy(promo_code=" hemat10 ").json()["order"]["promo_code"] == "HEMAT10"


def test_exact_minimum_purchase_is_enough(buy):
    assert buy(product="kk-550").json()["order"]["cashback"] == 5_000


def test_order_without_promo_has_no_cashback(buy):
    order = buy(promo_code=None).json()["order"]

    assert (order["promo_code"], order["cashback"]) == (None, 0)


@pytest.mark.parametrize(
    "product,promo_code,code",
    [
        ("nq-300", "GRATIS", "unknown_promo"),
        ("nq-300", "LAMA50", "promo_expired"),
        ("nq-60", "HEMAT10", "promo_min_purchase"),
    ],
)
def test_promo_rules_refuse_the_order(buy, product, promo_code, code):
    response = buy(product=product, promo_code=promo_code)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == code
    assert balance("andi") == 50_000


def test_promo_not_started_yet(buy, seed):
    Promo.objects.filter(code="HEMAT10").update(valid_from=timezone.localdate() + datetime.timedelta(days=1))

    assert buy().json()["error"]["code"] == "promo_not_started"


def test_promo_last_day_is_valid(buy, seed):
    Promo.objects.filter(code="HEMAT10").update(valid_until=timezone.localdate())

    assert buy().status_code == 201


def test_inactive_promo_is_unknown(buy, seed):
    Promo.objects.filter(code="HEMAT10").update(is_active=False)

    assert buy().json()["error"]["code"] == "unknown_promo"


def test_quota_runs_out(buy, other_player_client, seed):
    # KILAT20 has a quota of 3 claims for everyone.
    assert buy(product="kk-100", promo_code="KILAT20").status_code == 201
    assert buy(product="kk-100", promo_code="KILAT20", client=other_player_client).status_code == 201
    assert buy(product="kk-550", promo_code="KILAT20", client=other_player_client).status_code == 201

    response = buy(product="kk-100", promo_code="KILAT20")

    assert response.json()["error"]["code"] == "promo_quota_exhausted"


def test_failed_order_uses_no_promo(buy, partners):
    partners["mitra-a"].simulate_outage = True
    partners["mitra-a"].save()

    order = buy().json()["order"]

    assert order["status"] == "failed"
    assert order["cashback"] == 0
    assert PromoClaim.objects.count() == 0
    assert balance("andi") == 50_000


def test_promo_list_shows_only_valid_promos(player_client, seed):
    codes = [p["code"] for p in player_client.get("/api/promos").json()["promos"]]

    assert codes == ["HEMAT10", "KILAT20"]


def test_web_form_applies_the_promo(player_client, seed):
    response = player_client.post(
        "/", {"product": "nq-300", "channel": "app", "payment_method": "ewallet", "promo_code": "HEMAT10"}, follow=True
    )

    assert "Cashback Rp 7.000 masuk ke saldo toko.".encode() in response.content
    assert "Promo HEMAT10: cashback Rp 7.000 ke saldo toko".encode() in response.content
