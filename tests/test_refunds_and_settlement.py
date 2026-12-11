import datetime

import pytest
from django.utils import timezone

from store import orders
from store.models import Order, Profile


def balance(username):
    return Profile.objects.get(user__username=username).balance


@pytest.fixture
def delivered(player_user, seed):
    return orders.place_order(player_user, "nq-300", "app", "ewallet", "HEMAT10")


def test_ops_refunds_price_minus_cashback(ops_client, post_json, delivered):
    before = balance("andi")

    response = post_json(ops_client, f"/api/orders/{delivered.pk}/refund", {"reason": "Voucher tidak masuk"})

    order = response.json()["order"]
    assert response.status_code == 200
    assert order["status"] == "refunded"
    assert order["refund_amount"] == 70_000 - 7_000
    assert order["refunded_by"] == "budi"
    assert balance("andi") == before + 63_000


def test_refund_needs_a_reason(ops_client, post_json, delivered):
    response = post_json(ops_client, f"/api/orders/{delivered.pk}/refund", {"reason": "  "})

    assert response.json()["error"]["code"] == "reason_required"


def test_refund_reason_has_a_length_limit(ops_client, post_json, delivered):
    response = post_json(ops_client, f"/api/orders/{delivered.pk}/refund", {"reason": "x" * 201})

    assert response.json()["error"]["code"] == "reason_too_long"


def test_an_order_is_refunded_once(ops_client, post_json, delivered):
    post_json(ops_client, f"/api/orders/{delivered.pk}/refund", {"reason": "Dobel bayar"})

    response = post_json(ops_client, f"/api/orders/{delivered.pk}/refund", {"reason": "Lagi"})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "invalid_status"


def test_failed_orders_cannot_be_refunded(ops_client, post_json, player_user, payment_methods):
    payment_methods["pulsa"].simulate_outage = True
    payment_methods["pulsa"].save()
    failed = orders.place_order(player_user, "kk-100", "app", "pulsa")

    response = post_json(ops_client, f"/api/orders/{failed.pk}/refund", {"reason": "Tes"})

    assert response.status_code == 409


@pytest.mark.parametrize("client_name", ["player_client", "finance_client"])
def test_only_ops_can_refund(request, post_json, delivered, client_name):
    response = post_json(request.getfixturevalue(client_name), f"/api/orders/{delivered.pk}/refund", {"reason": "Tes"})

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "not_ops"


def test_refund_of_a_missing_order(ops_client, post_json, seed):
    assert post_json(ops_client, "/api/orders/999/refund", {"reason": "Tes"}).status_code == 404


def test_settlement_adds_up_per_payment_type(finance_client, player_user, other_player_user, ops_user, probe_user, payment_methods):
    orders.place_order(player_user, "nq-300", "app", "ewallet", "HEMAT10")  # 70.000, cashback 7.000
    refunded = orders.place_order(other_player_user, "kk-550", "web", "ewallet")  # 50.000, refunded
    orders.place_order(player_user, "kk-100", "ussd", "pulsa")  # 10.000
    orders.place_order(probe_user, "kk-100", "app", "pulsa")  # synthetic: left out
    payment_methods["va"].simulate_outage = True
    payment_methods["va"].save()
    orders.place_order(player_user, "am-50", "app", "va")  # failed
    from store import backoffice

    backoffice.refund_order(ops_user, refunded.pk, "Salah akun")

    report = finance_client.get("/api/finance/settlement").json()

    rows = {r["payment_method"]: r for r in report["rows"]}
    assert rows["ewallet"] == {
        "payment_method": "ewallet", "name": "E-wallet",
        "delivered": 1, "refunded": 1, "failed": 0,
        "gross": 120_000, "cashback": 7_000, "refunds": 50_000, "net": 63_000,
    }
    assert (rows["pulsa"]["delivered"], rows["pulsa"]["net"]) == (1, 10_000)
    assert (rows["va"]["failed"], rows["va"]["gross"]) == (1, 0)
    assert report["total"]["net"] == 73_000
    assert report["date"] == timezone.localdate().isoformat()


def test_settlement_for_another_day_is_empty(finance_client, player_user):
    orders.place_order(player_user, "kk-100", "app", "pulsa")
    yesterday = (timezone.localdate() - datetime.timedelta(days=1)).isoformat()

    report = finance_client.get(f"/api/finance/settlement?date={yesterday}").json()

    assert report["total"]["delivered"] == 0


def test_settlement_needs_a_valid_date(finance_client, seed):
    response = finance_client.get("/api/finance/settlement?date=11-12-2026")

    assert response.json()["error"]["code"] == "invalid_date"


def test_settlement_is_for_finance_only(ops_client, seed):
    response = ops_client.get("/api/finance/settlement")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "not_finance"


def test_ops_page_refunds(ops_client, delivered):
    page = ops_client.get("/ops/orders")
    assert b"Semua transaksi" in page.content

    response = ops_client.post("/ops/orders", {"order_id": delivered.pk, "reason": "Voucher tidak masuk"}, follow=True)

    assert f"Order #{delivered.pk} di-refund Rp 63.000 ke saldo toko.".encode() in response.content
    assert Order.objects.get(pk=delivered.pk).status == "refunded"


def test_ops_page_filters_by_status(ops_client, delivered):
    assert b"Voucher" not in ops_client.get("/ops/orders?status=refunded").content
    assert f">{delivered.pk}<".encode() in ops_client.get("/ops/orders?status=delivered").content


def test_settlement_page(finance_client, delivered):
    response = finance_client.get("/finance/settlement")

    assert b"Settlement harian" in response.content
    assert b"Rp 63.000" in response.content


@pytest.mark.parametrize("client_name,url", [("player_client", "/ops/orders"), ("ops_client", "/finance/settlement")])
def test_backoffice_pages_check_the_role(request, seed, client_name, url):
    assert request.getfixturevalue(client_name).get(url).status_code == 403
