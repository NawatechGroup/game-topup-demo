"""Synthetic transaction check: a probe account buys a top-up for every partner × route × payment type.

Run it with `python manage.py synthetic_check` (once, or `--every 300` for 24/7), or with the
"Jalankan sekarang" button on the ops page. A failing combination opens an alert; the alert closes
when a later run passes. If ALERT_WEBHOOK_URL is set, alerts are also POSTed there as JSON
(signed with ALERT_WEBHOOK_SECRET in the X-Signature-256 header when that is set).
"""

import hashlib
import hmac
import http.cookiejar
import json
import logging
import os
import time
import urllib.error
import urllib.request

from django.db import transaction
from django.test import Client
from django.utils import timezone

from . import demo_data
from .errors import StoreError
from .models import (
    CHANNEL_PAYMENT_METHODS,
    Alert,
    Channel,
    Partner,
    PaymentMethod,
    Product,
    Profile,
    Role,
    SyntheticOutcome,
    SyntheticResult,
    SyntheticRun,
)

logger = logging.getLogger(__name__)

PROBE_USERNAME = "probe"
PROBE_BALANCE = 10_000_000


class InProcessSession:
    """Calls the API inside this Django process, through the full request stack."""

    target = "in-process"

    def __init__(self, user):
        self.client = Client()
        self.client.force_login(user)

    def post(self, path, body):
        response = self.client.post(path, data=json.dumps(body), content_type="application/json")
        return response.status_code, response.json()


class HttpSession:
    """Calls a running server over HTTP, like a real customer would."""

    def __init__(self, base_url, username, password, timeout=10):
        self.target = base_url.rstrip("/")
        self.timeout = timeout
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        status, _ = self.post("/api/auth/login", {"username": username, "password": password})
        if status != 200:
            raise StoreError("probe_login_failed", f"Akun probe tidak bisa login ke {self.target} (HTTP {status}).")

    def post(self, path, body):
        request = urllib.request.Request(
            self.target + path,
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                return response.status, json.loads(response.read() or b"{}")
        except urllib.error.HTTPError as exc:
            try:
                return exc.code, json.loads(exc.read() or b"{}")
            except ValueError:
                return exc.code, {}


def _probe_profile():
    profile = Profile.objects.select_related("user").filter(user__username=PROBE_USERNAME).first()
    if profile is None:
        raise StoreError("probe_missing", "Akun probe belum ada. Jalankan `python manage.py seed_demo`.")
    Profile.objects.filter(pk=profile.pk).update(balance=PROBE_BALANCE)
    return profile


def _probe_product(partner):
    return Product.objects.filter(partner=partner, is_active=True).order_by("price").first()


def _label(result):
    return f"{result.partner.name} × {result.get_channel_display()} × {result.payment_method.name}"


def run_check(base_url=None, password=None):
    """Run one check. Returns the SyntheticRun with its results; opens or closes the alert."""
    probe = _probe_profile()
    if base_url:
        session = HttpSession(base_url, PROBE_USERNAME, password or os.environ.get("SYNTHETIC_PASSWORD", demo_data.DEMO_PASSWORD))
    else:
        session = InProcessSession(probe.user)

    run = SyntheticRun.objects.create(target=session.target)
    results = []
    methods = list(PaymentMethod.objects.filter(is_active=True))
    for partner in Partner.objects.all():
        product = _probe_product(partner)
        for channel in Channel:
            for method in methods:
                result = SyntheticResult(run=run, partner=partner, channel=channel, payment_method=method)
                if method.code not in CHANNEL_PAYMENT_METHODS[channel]:
                    result.outcome = SyntheticOutcome.NOT_SOLD
                elif product is None:
                    result.outcome, result.detail = SyntheticOutcome.FAILED, "no_active_product"
                else:
                    started = time.monotonic()
                    status, body = session.post(
                        "/api/orders", {"product": product.code, "channel": channel.value, "payment_method": method.code}
                    )
                    result.latency_ms = int((time.monotonic() - started) * 1000)
                    order = body.get("order") or {}
                    if status == 201 and order.get("status") == "delivered":
                        result.outcome = SyntheticOutcome.OK
                    else:
                        result.outcome = SyntheticOutcome.FAILED
                        result.detail = order.get("failure_reason") or (body.get("error") or {}).get("code") or f"http_{status}"
                results.append(result)
    SyntheticResult.objects.bulk_create(results)

    run.checked = sum(1 for r in results if r.outcome != SyntheticOutcome.NOT_SOLD)
    run.failed = sum(1 for r in results if r.outcome == SyntheticOutcome.FAILED)
    run.finished_at = timezone.now()
    run.save(update_fields=["checked", "failed", "finished_at"])
    _update_alert(run, [r for r in results if r.outcome == SyntheticOutcome.FAILED])
    return run


def open_alert():
    return Alert.objects.filter(source="synthetic_check", resolved_at__isnull=True).first()


def _update_alert(run, failures):
    now = timezone.now()
    with transaction.atomic():
        alert = open_alert()
        if failures:
            title = f"Synthetic check gagal: {len(failures)} kombinasi"
            detail = "\n".join(f"{_label(r)}: {r.detail}" for r in failures)
            if alert is None:
                alert = Alert.objects.create(title=title, detail=detail, last_seen_at=now)
                event = "synthetic_check.failed"
            else:
                alert.title, alert.detail, alert.last_seen_at = title, detail, now
                alert.times_seen += 1
                alert.save(update_fields=["title", "detail", "last_seen_at", "times_seen"])
                event = None  # still failing: don't notify again
        elif alert is not None:
            alert.resolved_at = now
            alert.save(update_fields=["resolved_at"])
            event = "synthetic_check.recovered"
        else:
            event = None
    if event:
        notify(event, alert)


def alert_json(alert):
    return {
        "id": alert.pk,
        "source": alert.source,
        "severity": alert.severity,
        "title": alert.title,
        "detail": alert.detail,
        "first_seen_at": alert.first_seen_at.isoformat(),
        "last_seen_at": alert.last_seen_at.isoformat(),
        "times_seen": alert.times_seen,
        "resolved_at": alert.resolved_at.isoformat() if alert.resolved_at else None,
        "acknowledged_by": alert.acknowledged_by.user.username if alert.acknowledged_by else None,
    }


def notify(event, alert):
    """POST the alert to ALERT_WEBHOOK_URL, if set. Never raises: the check must keep running."""
    url = os.environ.get("ALERT_WEBHOOK_URL")
    if not url:
        return False
    body = json.dumps({"event": event, "alert": alert_json(alert)}).encode()
    headers = {"Content-Type": "application/json"}
    secret = os.environ.get("ALERT_WEBHOOK_SECRET")
    if secret:
        headers["X-Signature-256"] = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=headers, method="POST"), timeout=5):
            return True
    except (urllib.error.URLError, OSError) as exc:
        logger.warning("Alert webhook failed: %s", exc)
        return False


def latest_run():
    return SyntheticRun.objects.exclude(finished_at=None).first()


def matrix(run):
    """{payment code: {"name", "rows": [{"partner", "cells": [{"channel", "outcome", "detail"}]}]}} for the page and API."""
    if run is None:
        return {}
    data = {}
    for r in run.results.select_related("partner", "payment_method"):
        method = data.setdefault(r.payment_method.code, {"name": r.payment_method.name, "rows": {}})
        row = method["rows"].setdefault(r.partner.code, {"partner": r.partner.name, "cells": []})
        row["cells"].append({"channel": r.channel, "outcome": r.outcome, "detail": r.detail, "latency_ms": r.latency_ms})
    order = {c.value: i for i, c in enumerate(Channel)}
    for method in data.values():
        method["rows"] = list(method["rows"].values())
        for row in method["rows"]:
            row["cells"].sort(key=lambda c: order[c["channel"]])
    return data


def require_ops(user):
    if user.profile.role != Role.OPS:
        raise StoreError("not_ops", "Hanya ops yang bisa membuka monitoring.", status=403)


def set_outage(user, kind, code, down):
    """Demo switch: make a partner or payment type fail, or bring it back."""
    require_ops(user)
    model = {"partner": Partner, "payment_method": PaymentMethod}.get(kind)
    if model is None:
        raise StoreError("invalid_kind", "kind harus 'partner' atau 'payment_method'.")
    if not isinstance(down, bool):
        raise StoreError("invalid_down", "down harus true atau false.")
    updated = model.objects.filter(code=code).update(simulate_outage=down)
    if not updated:
        raise StoreError("not_found", f"'{code}' tidak ditemukan.", status=404)
    return model.objects.get(code=code)


def acknowledge(user, alert_id):
    require_ops(user)
    alert = Alert.objects.filter(pk=alert_id).first()
    if alert is None:
        raise StoreError("not_found", "Alert tidak ditemukan.", status=404)
    alert.acknowledged_by = user.profile
    alert.acknowledged_at = timezone.now()
    alert.save(update_fields=["acknowledged_by", "acknowledged_at"])
    return alert
