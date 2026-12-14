import pytest

from store.models import Order, Profile


@pytest.fixture
def buy(player_client, post_json, seed):
    def _buy(product="nq-300", channel="app", payment_method="ewallet", client=None):
        body = {"product": product, "channel": channel, "payment_method": payment_method}
        return post_json(client or player_client, "/api/orders", body)

    return _buy


def balance(username):
    return Profile.objects.get(user__username=username).balance


def test_buy_with_ewallet_delivers_a_voucher(buy):
    response = buy()

    assert response.status_code == 201
    order = response.json()["order"]
    assert order["status"] == "delivered"
    assert order["price"] == 70_000
    assert order["partner"] == "mitra-a"
    assert order["voucher_code"].startswith("NQ-")
    assert order["delivered_at"] is not None


def test_buy_with_balance_takes_the_price_from_the_balance(buy):
    response = buy(product="nq-60", payment_method="balance")

    assert response.json()["order"]["status"] == "delivered"
    assert balance("andi") == 50_000 - 15_000


def test_exact_balance_is_enough(buy, player_user):
    Profile.objects.filter(user=player_user).update(balance=15_000)

    assert buy(product="nq-60", payment_method="balance").status_code == 201
    assert balance("andi") == 0


@pytest.mark.parametrize(
    "overrides,code",
    [
        ({"product": "nq-99999"}, "unknown_product"),
        ({"channel": "fax"}, "invalid_channel"),
        ({"payment_method": "crypto"}, "unknown_payment_method"),
        ({"channel": "ussd", "payment_method": "ewallet"}, "payment_not_available_on_channel"),
        ({"channel": "outlet", "payment_method": "balance"}, "payment_not_available_on_channel"),
        ({"product": "nq-1500", "payment_method": "pulsa"}, "payment_limit_exceeded"),
        ({"product": "nq-300", "payment_method": "balance"}, "insufficient_balance"),
    ],
)
def test_buy_refuses_invalid_orders(buy, overrides, code):
    response = buy(**overrides)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == code
    assert Order.objects.count() == 0


def test_pulsa_up_to_the_limit_is_accepted(buy, products):
    products["nq-1500"].price = 250_000
    products["nq-1500"].save()

    assert buy(product="nq-1500", payment_method="pulsa").json()["order"]["status"] == "delivered"


def test_inactive_product_cannot_be_bought(buy, products):
    products["kk-100"].is_active = False
    products["kk-100"].save()

    assert buy(product="kk-100").json()["error"]["code"] == "unknown_product"


def test_only_players_can_buy(buy, ops_client):
    response = buy(client=ops_client)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "not_player"


def test_payment_outage_fails_the_order_and_keeps_the_balance(buy, payment_methods):
    payment_methods["balance"].simulate_outage = True
    payment_methods["balance"].save()

    response = buy(product="nq-60", payment_method="balance")

    order = response.json()["order"]
    assert response.status_code == 201
    assert order["status"] == "failed"
    assert order["failure_reason"] == "payment_timeout"
    assert order["voucher_code"] == ""
    assert balance("andi") == 50_000


def test_partner_outage_fails_the_order(buy, partners):
    partners["mitra-b"].simulate_outage = True
    partners["mitra-b"].save()

    failed = buy(product="kk-100").json()["order"]
    other_partner = buy(product="nq-60").json()["order"]

    assert (failed["status"], failed["failure_reason"]) == ("failed", "partner_timeout")
    assert other_partner["status"] == "delivered"


def test_buy_needs_login(client, seed, post_json):
    response = post_json(client, "/api/orders", {"product": "nq-60", "channel": "app", "payment_method": "pulsa"})

    assert response.status_code == 401


def test_buy_needs_json(player_client, seed):
    response = player_client.post("/api/orders", data="[]", content_type="application/json")

    assert response.json()["error"]["code"] == "invalid_json"


def test_list_shows_only_my_orders(buy, other_player_client):
    buy()
    buy(client=other_player_client, product="kk-100", payment_method="pulsa")

    orders = other_player_client.get("/api/orders").json()["orders"]

    assert [o["player"] for o in orders] == ["eka"]


def test_ops_and_finance_list_all_orders(buy, ops_client, finance_client, payment_methods):
    buy()
    payment_methods["ewallet"].simulate_outage = True
    payment_methods["ewallet"].save()
    buy()

    assert len(ops_client.get("/api/orders?scope=all").json()["orders"]) == 2
    failed = finance_client.get("/api/orders?scope=all&status=failed").json()["orders"]
    assert [o["status"] for o in failed] == ["failed"]


@pytest.mark.parametrize("query,status,code", [("scope=all", 403, "not_staff"), ("scope=x", 400, "invalid_scope"), ("status=lost", 400, "invalid_status_filter")])
def test_list_refuses_bad_filters(player_client, seed, query, status, code):
    response = player_client.get(f"/api/orders?{query}")

    assert response.status_code == status
    assert response.json()["error"]["code"] == code


def test_order_detail_is_hidden_from_other_players(buy, other_player_client, ops_client):
    order_id = buy().json()["order"]["id"]

    assert other_player_client.get(f"/api/orders/{order_id}").status_code == 404
    assert ops_client.get(f"/api/orders/{order_id}").status_code == 200


def test_web_form_buys_and_shows_the_voucher(player_client, seed):
    response = player_client.post(
        "/", {"product": "kk-100", "channel": "web", "payment_method": "va"}, follow=True
    )

    assert b"Top-up berhasil. Kode voucher: KK-" in response.content
    assert response.redirect_chain[-1][0].startswith("/orders/")
    assert b"<td>100 Koin</td>" in response.content
    assert b"Berhasil" in response.content


def test_web_form_shows_rule_errors(player_client, seed):
    response = player_client.post("/", {"product": "nq-1500", "channel": "app", "payment_method": "pulsa"})

    assert "maksimal Rp 250.000 per transaksi".encode() in response.content


def test_web_form_shows_outages(player_client, partners):
    partners["mitra-c"].simulate_outage = True
    partners["mitra-c"].save()

    response = player_client.post("/", {"product": "am-50", "channel": "app", "payment_method": "pulsa"}, follow=True)

    assert b"Top-up gagal. Mitra tidak merespons (timeout)." in response.content


def test_staff_do_not_see_the_top_up_form(ops_client, seed):
    response = ops_client.get("/")

    assert b"Top-up game" not in response.content


def test_shop_page_explains_the_pulsa_limit_is_for_the_total(player_client, seed):
    html = player_client.get("/").content.decode()

    assert "Pulsa maksimal Rp 250.000 per transaksi (total semua paket)." in html
