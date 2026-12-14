import pytest


@pytest.mark.parametrize("path", ["/health", "/healthz"])
def test_health_returns_ok(client, path):
    response = client.get(path)

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_needs_no_login_and_only_answers_get(client):
    assert client.post("/health").status_code == 405


def test_login_page_renders(client):
    response = client.get("/accounts/login/")

    assert response.status_code == 200
    assert b"Login" in response.content


def test_demo_flags_default(settings):
    # Demo mode is on unless DEMO_MODE=0; the test-setup API is off unless SEED_API=1.
    assert settings.DEMO_MODE is True
    assert settings.SEED_API is False
