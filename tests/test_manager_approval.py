import datetime

import pytest
from django.utils import timezone

from claims import services
from claims.models import ClaimStatus


@pytest.fixture
def submitted_claim(employee_user, categories):
    yesterday = timezone.localdate() - datetime.timedelta(days=1)
    return services.submit_claim(employee_user, "transport", 200_000, yesterday, "Taxi to client")


def test_manager_sees_team_claims(manager_client, submitted_claim):
    response = manager_client.get("/api/claims?scope=team")

    assert [c["id"] for c in response.json()["claims"]] == [submitted_claim.pk]


def test_team_scope_is_for_managers_only(employee_client, seed):
    response = employee_client.get("/api/claims?scope=team")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "not_manager"


def test_team_list_filters_by_status(manager_client, submitted_claim):
    response = manager_client.get("/api/claims?scope=team&status=approved")

    assert response.json()["claims"] == []


def test_unknown_status_filter_is_rejected(manager_client, seed):
    response = manager_client.get("/api/claims?scope=team&status=lost")

    assert response.status_code == 400


def test_manager_approves(manager_client, post_json, submitted_claim):
    response = post_json(manager_client, f"/api/claims/{submitted_claim.pk}/approve", {"note": "OK"})

    assert response.status_code == 200
    claim = response.json()["claim"]
    assert claim["status"] == "approved"
    assert claim["decided_by"] == "budi"
    assert claim["decision_note"] == "OK"
    assert claim["decided_at"] is not None


def test_manager_rejects_with_a_reason(manager_client, post_json, submitted_claim):
    response = post_json(manager_client, f"/api/claims/{submitted_claim.pk}/reject", {"note": "No receipt"})

    assert response.json()["claim"]["status"] == "rejected"


def test_reject_needs_a_reason(manager_client, post_json, submitted_claim):
    response = post_json(manager_client, f"/api/claims/{submitted_claim.pk}/reject", {"note": "  "})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "note_required"


def test_employee_cannot_approve_own_claim(employee_client, post_json, submitted_claim):
    response = post_json(employee_client, f"/api/claims/{submitted_claim.pk}/approve", {})

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "not_manager"


def test_other_people_cannot_see_or_approve(other_employee_client, post_json, submitted_claim):
    response = post_json(other_employee_client, f"/api/claims/{submitted_claim.pk}/approve", {})

    assert response.status_code == 404


def test_a_decided_claim_cannot_be_decided_again(manager_client, post_json, submitted_claim):
    post_json(manager_client, f"/api/claims/{submitted_claim.pk}/approve", {})

    response = post_json(manager_client, f"/api/claims/{submitted_claim.pk}/reject", {"note": "Changed my mind"})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "invalid_status"


def test_manager_can_view_team_claim_detail(manager_client, submitted_claim):
    response = manager_client.get(f"/api/claims/{submitted_claim.pk}")

    assert response.status_code == 200


def test_team_page_approves(manager_client, submitted_claim):
    page = manager_client.get("/team")
    assert b"Taxi to client" in page.content

    response = manager_client.post("/team", {"claim_id": submitted_claim.pk, "action": "approve"}, follow=True)

    assert f"Claim #{submitted_claim.pk} approved.".encode() in response.content
    submitted_claim.refresh_from_db()
    assert submitted_claim.status == ClaimStatus.APPROVED


def test_team_page_is_for_managers(employee_client, seed):
    assert employee_client.get("/team").status_code == 403
