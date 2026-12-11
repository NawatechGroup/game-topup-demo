import pytest

from store import demo_data
from store.models import PaymentMethod, Product, Profile


def test_seed_creates_the_catalog(products, payment_methods, partners):
    assert len(products) == 7
    assert products["nq-300"].price == 70_000
    assert products["nq-300"].partner.code == "mitra-a"
    assert payment_methods["pulsa"].max_amount == 250_000
    assert set(partners) == {"mitra-a", "mitra-b", "mitra-c"}


def test_seed_can_run_again_and_resets_demo_switches(seed, player_user):
    PaymentMethod.objects.filter(code="ewallet").update(simulate_outage=True)
    Profile.objects.filter(user=player_user).update(balance=1)

    demo_data.load()

    assert Product.objects.count() == 7
    assert PaymentMethod.objects.get(code="ewallet").simulate_outage is False
    assert Profile.objects.get(user=player_user).balance == 50_000


@pytest.mark.parametrize("username,role", [("andi", "player"), ("budi", "ops"), ("citra", "finance")])
def test_login_returns_the_role(client, seed, post_json, username, role):
    response = post_json(client, "/api/auth/login", {"username": username, "password": demo_data.DEMO_PASSWORD})

    assert response.status_code == 200
    assert response.json()["user"]["role"] == role


def test_login_fails_for_the_locked_account(client, seed, post_json):
    response = post_json(client, "/api/auth/login", {"username": "dewi", "password": demo_data.DEMO_PASSWORD})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_credentials"


def test_login_fails_with_a_wrong_password(client, seed, post_json):
    response = post_json(client, "/api/auth/login", {"username": "andi", "password": "wrong"})

    assert response.status_code == 401


def test_login_needs_json(client, seed):
    response = client.post("/api/auth/login", data="not json", content_type="application/json")

    assert response.json()["error"]["code"] == "invalid_json"


def test_me_needs_login(client):
    response = client.get("/api/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


def test_me_masks_the_phone_number(player_client):
    response = player_client.get("/api/me")

    assert response.json()["user"] == {
        "username": "andi",
        "name": "Andi",
        "role": "player",
        "phone": "0812****001",
        "balance": 50_000,
    }


def test_catalog_lists_active_products_only(player_client, products):
    products["nq-1500"].is_active = False
    products["nq-1500"].save()

    games = {g["code"]: g for g in player_client.get("/api/catalog").json()["games"]}

    assert [p["code"] for p in games["nusantara-quest"]["products"]] == ["nq-60", "nq-300"]


def test_catalog_lists_routes_with_their_payment_types(player_client, seed):
    channels = {c["code"]: c["payment_methods"] for c in player_client.get("/api/catalog").json()["channels"]}

    assert channels == {
        "app": ["pulsa", "ewallet", "va", "balance"],
        "web": ["pulsa", "ewallet", "va", "balance"],
        "ussd": ["pulsa"],
        "outlet": ["pulsa", "ewallet"],
    }


def test_inactive_payment_type_is_hidden(player_client, payment_methods):
    payment_methods["va"].is_active = False
    payment_methods["va"].save()

    body = player_client.get("/api/catalog").json()

    assert "va" not in [m["code"] for m in body["payment_methods"]]
    assert "va" not in {c["code"]: c["payment_methods"] for c in body["channels"]}["app"]


def test_home_page_shows_the_catalog(player_client, seed):
    response = player_client.get("/")

    assert response.status_code == 200
    assert b"Nusantara Quest" in response.content
    assert b"Rp 70.000" in response.content


def test_home_page_needs_login(client):
    response = client.get("/")

    assert response.status_code == 302
    assert "/accounts/login/" in response["Location"]
