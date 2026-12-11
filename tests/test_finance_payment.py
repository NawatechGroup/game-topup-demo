import datetime

import pytest
from django.utils import timezone

from claims import services
from claims.models import ClaimStatus


@pytest.fixture
def approved_claim(employee_user, manager_user, categories):
    yesterday = timezone.localdate() - datetime.timedelta(days=1)
    claim = services.submit_claim(employee_user, "meal", 90_000, yesterday, "Client dinner")
    return services.approve_claim(manager_user, claim.pk, "OK")


def test_finance_pays_an_approved_claim(finance_client, post_json, approved_claim):
    response = post_json(finance_client, f"/api/claims/{approved_claim.pk}/pay")

    assert response.status_code == 200
    claim = response.json()["claim"]
    assert claim["status"] == "paid"
    assert claim["paid_by"] == "citra"
    assert claim["paid_at"] is not None


def test_only_approved_claims_can_be_paid(finance_client, post_json, employee_user, categories):
    yesterday = timezone.localdate() - datetime.timedelta(days=1)
    claim = services.submit_claim(employee_user, "meal", 50_000, yesterday)

    response = post_json(finance_client, f"/api/claims/{claim.pk}/pay")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "invalid_status"


def test_a_claim_cannot_be_paid_twice(finance_client, post_json, approved_claim):
    post_json(finance_client, f"/api/claims/{approved_claim.pk}/pay")

    response = post_json(finance_client, f"/api/claims/{approved_claim.pk}/pay")

    assert response.status_code == 409


@pytest.mark.parametrize("client_name", ["employee_client", "manager_client"])
def test_only_finance_can_pay(request, post_json, approved_claim, client_name):
    client = request.getfixturevalue(client_name)

    response = post_json(client, f"/api/claims/{approved_claim.pk}/pay")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "not_finance"


def test_finance_lists_all_approved_claims(finance_client, approved_claim):
    response = finance_client.get("/api/claims?scope=all&status=approved")

    assert [c["id"] for c in response.json()["claims"]] == [approved_claim.pk]


def test_scope_all_is_for_finance_only(employee_client, seed):
    response = employee_client.get("/api/claims?scope=all")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "not_finance"


def test_payments_page_pays(finance_client, approved_claim):
    page = finance_client.get("/payments")
    assert b"IDR 90,000" in page.content

    response = finance_client.post("/payments", {"claim_id": approved_claim.pk}, follow=True)

    assert f"Claim #{approved_claim.pk} paid.".encode() in response.content
    approved_claim.refresh_from_db()
    assert approved_claim.status == ClaimStatus.PAID


def test_payments_page_is_for_finance(manager_client, seed):
    assert manager_client.get("/payments").status_code == 403
