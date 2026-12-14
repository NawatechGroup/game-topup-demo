"""Orders with several items, per-item refunds by the player, and the refund SMS."""

import re

import pytest

from store import backoffice, orders
from store.models import Order, Profile, SmsMessage


def balance(username):
    return Profile.objects.get(user__username=username).balance


@pytest.fixture
def buy(player_client, post_json, seed):
    def _buy(products, payment_method="ewallet", promo_code=None, channel="app", client=None):
        body = {"products": products, "channel": channel, "payment_method": payment_method}
        if promo_code:
            body["promo_code"] = promo_code
        return post_json(client or player_client, "/api/orders", body)

    return _buy


@pytest.fixture
def two_items(player_user, seed):
    """300 Permata (Rp 70.000) + 550 Koin (Rp 50.000) with HEMAT10: cashback capped at Rp 10.000."""
    return orders.place_order(player_user, ["nq-300", "kk-550"], "app", "ewallet", "HEMAT10")


def test_one_order_with_several_items(buy):
    response = buy(["nq-300", "100 Koin"])

    order = response.json()["order"]
    assert response.status_code == 201
    assert order["price"] == 80_000
    assert [(i["product"], i["name"], i["price"]) for i in order["items"]] == [
        ("nq-300", "300 Permata", 70_000),
        ("kk-100", "100 Koin", 10_000),
    ]
    assert order["items"][0]["voucher_code"].startswith("NQ-")
    assert order["items"][1]["voucher_code"].startswith("KK-")


@pytest.mark.parametrize(
    "products,code",
    [
        ([], "no_items"),
        (["nq-60"] * 11, "too_many_items"),
        (["nq-300", "9000 Permata"], "unknown_product"),
        ([1, 2], "invalid_items"),
    ],
)
def test_bad_item_lists_are_refused(buy, products, code):
    response = buy(products)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == code
    assert Order.objects.count() == 0


def test_limits_apply_to_the_total(buy, player_user):
    assert buy(["nq-300", "am-500", "kk-550", "kk-550"], payment_method="pulsa").json()["error"]["code"] == "payment_limit_exceeded"
    Profile.objects.filter(user=player_user).update(balance=20_000)
    assert buy(["nq-60", "kk-100"], payment_method="balance").json()["error"]["code"] == "insufficient_balance"


def test_promo_minimum_and_cashback_count_the_whole_order(buy, other_player_client):
    # HEMAT10 needs Rp 50.000: Rp 47.000 of small items is not enough, Rp 57.000 is.
    small = ["nq-60", "am-50", "kk-100", "kk-100"]
    assert buy(small, promo_code="HEMAT10").json()["error"]["code"] == "promo_min_purchase"

    order = buy(small + ["kk-100"], promo_code="HEMAT10").json()["order"]

    assert (order["price"], order["cashback"]) == (57_000, 5_700)


def test_a_partner_outage_fails_the_whole_order(buy, partners):
    partners["mitra-c"].simulate_outage = True
    partners["mitra-c"].save()

    order = buy(["nq-60", "am-50"]).json()["order"]

    assert (order["status"], order["failure_reason"]) == ("failed", "partner_timeout")
    assert all(i["voucher_code"] == "" for i in order["items"])


def test_cashback_is_shared_by_price_rounded_half_up(two_items):
    shares = [i.cashback_share for i in two_items.items.all()]

    assert two_items.cashback == 10_000
    assert shares == [5_833, 4_167]  # 10.000 x 70/120 = 5.833,3 and 10.000 x 50/120 = 4.166,7


def test_player_refunds_one_item_on_the_order_page(player_client, two_items):
    before = balance("andi")
    item = two_items.items.get(name="300 Permata")
    page = player_client.get(f"/orders/{two_items.pk}").content.decode()
    assert f'action="/orders/{two_items.pk}/refund/{item.pk}"' in page

    response = player_client.post(f"/orders/{two_items.pk}/refund/{item.pk}", follow=True)

    html = response.content.decode()
    assert re.search(r'<ul id="refunds">\s*<li>300 Permata: Rp 64.167</li>', html)
    assert "Sudah direfund" in html
    assert balance("andi") == before + 64_167
    assert SmsMessage.objects.filter(phone="081200000001").latest("id").body == (
        "Refund Rp64.167 untuk 300 Permata berhasil diproses"
    )
    two_items.refresh_from_db()
    assert (two_items.status, two_items.refund_amount) == ("delivered", 64_167)


def test_an_item_is_refunded_once(player_client, two_items):
    item = two_items.items.first()
    player_client.post(f"/orders/{two_items.pk}/refund/{item.pk}")

    response = player_client.post(f"/orders/{two_items.pk}/refund/{item.pk}")

    assert response.status_code == 409
    assert 'role="alert">Item sudah direfund<' in response.content.decode()


def test_refunding_every_item_refunds_the_order(player_client, two_items):
    for item in two_items.items.all():
        player_client.post(f"/orders/{two_items.pk}/refund/{item.pk}")

    two_items.refresh_from_db()
    assert two_items.status == "refunded"
    assert two_items.refund_amount == 120_000 - 10_000


def test_refund_api_for_one_item(player_client, post_json, two_items):
    item = two_items.items.get(name="550 Koin")
    url = f"/api/orders/{two_items.pk}/items/{item.pk}/refund"

    first = post_json(player_client, url)
    again = post_json(player_client, url)

    assert first.status_code == 200
    assert first.json()["refund"] == 45_833
    assert first.json()["order"]["refunds"] == [{"item_id": item.pk, "name": "550 Koin", "amount": 45_833}]
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "already_refunded"


@pytest.mark.parametrize("client_name", ["other_player_client", "ops_client"])
def test_only_the_buyer_refunds_an_item(request, post_json, two_items, client_name):
    item = two_items.items.first()

    response = post_json(request.getfixturevalue(client_name), f"/api/orders/{two_items.pk}/items/{item.pk}/refund")

    assert response.status_code == 404


def test_items_of_a_failed_order_cannot_be_refunded(player_client, post_json, player_user, payment_methods):
    payment_methods["va"].simulate_outage = True
    payment_methods["va"].save()
    failed = orders.place_order(player_user, ["kk-100"], "app", "va")

    response = post_json(player_client, f"/api/orders/{failed.pk}/items/{failed.items.get().pk}/refund")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "invalid_status"


def test_ops_refunds_what_is_left(player_client, ops_user, two_items):
    first = two_items.items.get(name="300 Permata")
    player_client.post(f"/orders/{two_items.pk}/refund/{first.pk}")

    order = backoffice.refund_order(ops_user, two_items.pk, "Voucher kedua tidak masuk")

    assert order.status == "refunded"
    assert order.refund_amount == 64_167 + 45_833
    assert order.items.get(name="550 Koin").refunded_by.user.username == "budi"


def test_settlement_counts_partial_refunds(finance_client, player_client, two_items):
    item = two_items.items.get(name="550 Koin")
    player_client.post(f"/orders/{two_items.pk}/refund/{item.pk}")

    row = {r["payment_method"]: r for r in finance_client.get("/api/finance/settlement").json()["rows"]}["ewallet"]

    assert (row["delivered"], row["gross"], row["cashback"], row["refunds"]) == (1, 120_000, 10_000, 45_833)
    assert row["net"] == 120_000 - 10_000 - 45_833


def test_order_detail_api_has_items_at_the_top_level(player_client, two_items):
    data = player_client.get(f"/api/orders/{two_items.pk}").json()

    assert [i["name"] for i in data["items"]] == ["300 Permata", "550 Koin"]
    assert data["refunds"] == []
    assert data["order"]["id"] == data["id"] == two_items.pk


def test_order_page_is_private(other_player_client, ops_client, two_items):
    assert other_player_client.get(f"/orders/{two_items.pk}").status_code == 404
    page = ops_client.get(f"/orders/{two_items.pk}").content.decode()
    assert "300 Permata" in page
    assert "Refund</button>" not in page  # ops refunds from the ops page, with a reason


def test_web_form_buys_several_items(player_client, seed):
    response = player_client.post(
        "/", {"product": ["kk-100", "am-50"], "channel": "web", "payment_method": "va"}, follow=True
    )

    html = response.content.decode()
    assert "<td>100 Koin</td>" in html and "<td>50 Kristal</td>" in html
    assert "Total: <strong>Rp 22.000</strong>" in html


def test_web_form_asks_for_an_item(player_client, seed):
    response = player_client.post("/", {"channel": "web", "payment_method": "va"})

    assert response.status_code == 400
    assert 'role="alert">Pilih minimal satu paket.<' in response.content.decode()


def test_orders_page_lists_my_orders(player_client, two_items):
    html = player_client.get("/orders").content.decode()

    assert f"Pesanan #{two_items.pk}" in html
