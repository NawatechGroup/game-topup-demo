import hashlib
import hmac
import json

import pytest
from django.core.management import call_command

from store import demo_data, synthetic
from store.errors import StoreError
from store.models import Alert, Order, Partner, PaymentMethod, Product, Profile, SyntheticResult

SOLD_PER_PARTNER = 4 + 4 + 1 + 2  # app, web, ussd (pulsa only), outlet (pulsa, e-wallet)


def outcome(run, partner, channel, method):
    return SyntheticResult.objects.get(run=run, partner__code=partner, channel=channel, payment_method__code=method).outcome


def test_all_combinations_pass(seed):
    run = synthetic.run_check()

    assert run.target == "in-process"
    assert (run.checked, run.failed, run.ok) == (3 * SOLD_PER_PARTNER, 0, True)
    assert run.results.count() == 3 * 4 * 4
    assert outcome(run, "mitra-a", "ussd", "ewallet") == "na"
    assert outcome(run, "mitra-a", "ussd", "pulsa") == "ok"
    assert Alert.objects.count() == 0


def test_probe_buys_the_cheapest_product_per_partner(seed):
    synthetic.run_check()

    bought = set(Order.objects.filter(player__user__username="probe").values_list("items__product__code", flat=True))
    assert bought == {"nq-60", "kk-100", "am-50"}


def test_probe_balance_is_topped_up_before_each_run(seed):
    Profile.objects.filter(user__username="probe").update(balance=0)

    run = synthetic.run_check()

    assert outcome(run, "mitra-b", "app", "balance") == "ok"


def test_partner_outage_opens_one_alert(partners):
    partners["mitra-b"].simulate_outage = True
    partners["mitra-b"].save()

    run = synthetic.run_check()

    assert run.failed == SOLD_PER_PARTNER
    assert outcome(run, "mitra-b", "outlet", "pulsa") == "failed"
    assert outcome(run, "mitra-a", "outlet", "pulsa") == "ok"
    alert = synthetic.open_alert()
    assert alert.title == f"Synthetic check gagal: {SOLD_PER_PARTNER} kombinasi"
    assert "Mitra B × USSD × Pulsa: partner_timeout" in alert.detail


def test_payment_outage_fails_that_payment_type_everywhere(payment_methods):
    payment_methods["pulsa"].simulate_outage = True
    payment_methods["pulsa"].save()

    run = synthetic.run_check()

    assert run.failed == 3 * 4
    assert set(run.results.filter(outcome="failed").values_list("detail", flat=True)) == {"payment_timeout"}


def test_alert_repeats_then_closes_when_fixed(partners):
    partners["mitra-c"].simulate_outage = True
    partners["mitra-c"].save()
    synthetic.run_check()
    synthetic.run_check()

    assert Alert.objects.count() == 1
    assert synthetic.open_alert().times_seen == 2

    partners["mitra-c"].simulate_outage = False
    partners["mitra-c"].save()
    run = synthetic.run_check()

    assert run.ok
    assert synthetic.open_alert() is None
    assert Alert.objects.get().resolved_at is not None


def test_partner_without_active_products_fails(seed):
    Product.objects.filter(partner__code="mitra-a").update(is_active=False)

    run = synthetic.run_check()

    assert SyntheticResult.objects.filter(run=run, partner__code="mitra-a", outcome="failed", detail="no_active_product").count() == SOLD_PER_PARTNER


def test_missing_probe_account(db):
    with pytest.raises(StoreError) as exc:
        synthetic.run_check()

    assert exc.value.code == "probe_missing"


@pytest.fixture
def webhook(monkeypatch):
    sent = []

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(request, timeout):
        sent.append({"url": request.full_url, "body": request.data, "headers": dict(request.header_items())})
        return Response()

    monkeypatch.setenv("ALERT_WEBHOOK_URL", "https://hooks.example.test/alerts")
    monkeypatch.setenv("ALERT_WEBHOOK_SECRET", "test-secret")
    monkeypatch.setattr(synthetic.urllib.request, "urlopen", fake_urlopen)
    return sent


def test_webhook_gets_failed_once_and_recovered_once(webhook, partners):
    partners["mitra-a"].simulate_outage = True
    partners["mitra-a"].save()
    synthetic.run_check()
    synthetic.run_check()
    partners["mitra-a"].simulate_outage = False
    partners["mitra-a"].save()
    synthetic.run_check()

    events = [json.loads(s["body"])["event"] for s in webhook]
    assert events == ["synthetic_check.failed", "synthetic_check.recovered"]
    first = webhook[0]
    expected = "sha256=" + hmac.new(b"test-secret", first["body"], hashlib.sha256).hexdigest()
    assert first["headers"]["X-signature-256"] == expected


def test_webhook_errors_do_not_stop_the_check(monkeypatch, partners):
    def broken(*args, **kwargs):
        raise OSError("network down")

    monkeypatch.setenv("ALERT_WEBHOOK_URL", "https://hooks.example.test/alerts")
    monkeypatch.setattr(synthetic.urllib.request, "urlopen", broken)
    partners["mitra-a"].simulate_outage = True
    partners["mitra-a"].save()

    run = synthetic.run_check()

    assert run.failed == SOLD_PER_PARTNER


def _url(live_server):
    # 127.0.0.1 avoids a slow IPv6 lookup of "localhost" on some machines.
    return live_server.url.replace("localhost", "127.0.0.1")


def test_check_over_http_against_a_running_server(live_server, transactional_db):
    demo_data.load()
    Partner.objects.filter(code="mitra-c").update(simulate_outage=True)

    run = synthetic.run_check(base_url=_url(live_server))

    assert run.target == _url(live_server)
    assert run.failed == SOLD_PER_PARTNER
    assert outcome(run, "mitra-a", "web", "va") == "ok"


def test_http_check_reports_a_probe_that_cannot_log_in(live_server, transactional_db):
    demo_data.load()

    with pytest.raises(StoreError) as exc:
        synthetic.run_check(base_url=_url(live_server), password="wrong")

    assert exc.value.code == "probe_login_failed"


def test_command_passes(seed, capsys):
    call_command("synthetic_check")

    assert f"{3 * SOLD_PER_PARTNER} checked, 0 failed" in capsys.readouterr().out


def test_command_exits_1_on_failures(payment_methods, capsys):
    payment_methods["va"].simulate_outage = True
    payment_methods["va"].save()

    with pytest.raises(SystemExit) as exc:
        call_command("synthetic_check")

    assert exc.value.code == 1
    assert "FAILED Mitra A × Aplikasi × Virtual account: payment_timeout" in capsys.readouterr().out


def test_api_runs_and_shows_the_matrix(ops_client, post_json, seed):
    assert post_json(ops_client, "/api/ops/synthetic/run").status_code == 201

    body = ops_client.get("/api/ops/synthetic/latest").json()

    assert body["run"]["ok"] is True
    assert body["open_alert"] is None
    pulsa = body["matrix"]["pulsa"]["rows"]
    assert [r["partner"] for r in pulsa] == ["Mitra A", "Mitra B", "Mitra C"]
    assert [c["channel"] for c in pulsa[0]["cells"]] == ["app", "web", "ussd", "outlet"]


def test_api_outage_switch_and_alert_ack(ops_client, post_json, seed):
    switched = post_json(ops_client, "/api/ops/outage", {"kind": "partner", "code": "mitra-b", "down": True})
    assert switched.json() == {"kind": "partner", "code": "mitra-b", "down": True}
    post_json(ops_client, "/api/ops/synthetic/run")

    alerts = ops_client.get("/api/ops/alerts?open=1").json()["alerts"]
    acked = post_json(ops_client, f"/api/ops/alerts/{alerts[0]['id']}/ack")

    assert len(alerts) == 1
    assert acked.json()["alert"]["acknowledged_by"] == "budi"


@pytest.mark.parametrize(
    "body,status,code",
    [
        ({"kind": "server", "code": "mitra-a", "down": True}, 400, "invalid_kind"),
        ({"kind": "partner", "code": "mitra-a", "down": "yes"}, 400, "invalid_down"),
        ({"kind": "payment_method", "code": "crypto", "down": True}, 404, "not_found"),
    ],
)
def test_api_outage_switch_validates_input(ops_client, post_json, seed, body, status, code):
    response = post_json(ops_client, "/api/ops/outage", body)

    assert (response.status_code, response.json()["error"]["code"]) == (status, code)


@pytest.mark.parametrize("client_name", ["player_client", "finance_client"])
def test_monitoring_is_for_ops_only(request, post_json, seed, client_name):
    client = request.getfixturevalue(client_name)

    assert client.get("/api/ops/synthetic/latest").status_code == 403
    assert post_json(client, "/api/ops/outage", {"kind": "partner", "code": "mitra-a", "down": True}).status_code == 403
    assert client.get("/ops/synthetic").status_code == 403
    assert PaymentMethod.objects.filter(simulate_outage=True).count() == 0


def test_ops_page_simulates_an_outage_and_shows_the_alert(ops_client, seed):
    ops_client.post("/ops/synthetic", {"action": "outage", "kind": "payment_method", "code": "ewallet", "down": "1"})

    response = ops_client.post("/ops/synthetic", {"action": "run"}, follow=True)

    assert "Synthetic check gagal: 9 kombinasi".encode() in response.content
    assert "✕ Gagal".encode() in response.content
    assert b"Pulihkan" in response.content


def test_ops_orders_page_hides_synthetic_orders_by_default(ops_client, seed):
    synthetic.run_check()

    assert b"synthetic</span>" not in ops_client.get("/ops/orders").content
    assert b"synthetic</span>" in ops_client.get("/ops/orders?synthetic=1").content
