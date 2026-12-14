def test_1000_koin_is_in_the_catalog(player_client, seed):
    games = {g["code"]: g for g in player_client.get("/api/catalog").json()["games"]}

    assert {"code": "kk-1000", "name": "1000 Koin", "price": 90_000} in games["kart-kilat"]["products"]


def test_1000_koin_can_be_bought(player_client, post_json, seed):
    response = post_json(player_client, "/api/orders", {"products": ["1000 Koin"], "channel": "app", "payment_method": "pulsa"})

    order = response.json()["order"]
    assert (order["status"], order["price"], order["partner"]) == ("delivered", 90_000, "mitra-b")
    assert order["voucher_code"].startswith("KK-")


def test_1000_koin_with_hemat10_gets_9000_cashback(player_client, post_json, seed):
    body = {"products": ["kk-1000"], "channel": "web", "payment_method": "ewallet", "promo_code": "HEMAT10"}

    assert post_json(player_client, "/api/orders", body).json()["order"]["cashback"] == 9_000
