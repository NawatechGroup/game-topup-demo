import pytest


@pytest.fixture
def bought(player_client, post_json, seed):
    body = {"product": "nq-300", "channel": "app", "payment_method": "ewallet"}
    assert post_json(player_client, "/api/orders", body).status_code == 201


def lines(response):
    return response.content.decode().splitlines()


def test_export_lists_the_players_items(player_client, bought):
    response = player_client.get("/orders/export")

    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/csv")
    assert response["X-Export-Signature"].count(".") == 2
    assert lines(response)[0] == "pesanan,paket,harga"
    assert lines(response)[1].endswith(",300 Permata,70000")


@pytest.mark.parametrize("q, rows", [("Permata", 1), ("Koin", 0)])
def test_export_filters_by_name(player_client, bought, q, rows):
    assert len(lines(player_client.get("/orders/export", {"q": q}))) == 1 + rows
