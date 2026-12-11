import pytest

from store import orders
from store.models import Order, Promo, PromoClaim


@pytest.fixture
def buy(player_client, post_json, seed):
    def _buy(client=None, product="nq-300"):
        body = {"product": product, "channel": "app", "payment_method": "ewallet", "promo_code": "HEMAT10"}
        return post_json(client or player_client, "/api/orders", body)

    return _buy


def test_first_claim_is_accepted(buy):
    response = buy()

    assert response.status_code == 201
    assert response.json()["order"]["cashback"] == 7_000


def test_player_over_the_limit_is_refused(buy, player_user, products):
    promo = Promo.objects.get(code="HEMAT10")
    for _ in range(3):
        order = orders.place_order(player_user, "nq-300", "app", "ewallet")
        PromoClaim.objects.create(promo=promo, player=player_user.profile, order=order, cashback=7_000)

    response = buy()

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "promo_limit_reached"
    assert "1x per player" in response.json()["error"]["message"]


def test_other_players_can_still_claim(buy, other_player_client):
    buy()

    assert buy(client=other_player_client).status_code == 201


def test_refused_claim_saves_no_order(buy, player_user, products):
    promo = Promo.objects.get(code="HEMAT10")
    for _ in range(3):
        order = orders.place_order(player_user, "nq-300", "app", "ewallet")
        PromoClaim.objects.create(promo=promo, player=player_user.profile, order=order, cashback=7_000)
    before = Order.objects.count()

    buy()

    assert Order.objects.count() == before
