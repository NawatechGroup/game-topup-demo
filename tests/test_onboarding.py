import re

import pytest


@pytest.mark.parametrize("step", [1, 2, 3])
def test_each_step_shows_progress_and_lanjut(client, step):
    html = client.get(f"/onboarding/{step}").content.decode()

    assert f"Langkah {step} dari 4" in html
    assert re.search(rf'<form method="get" action="/onboarding/{step + 1}"><button class="next" id="next-step" type="submit">Lanjut</button>', html)


def test_last_step_leads_to_login(client):
    html = client.get("/onboarding/4").content.decode()

    assert "Langkah 4 dari 4" in html
    assert "Lanjut" not in html
    assert 'href="/login">Mulai top-up</a>' in html


@pytest.mark.parametrize("step", [0, 5])
def test_unknown_step_is_404(client, step):
    assert client.get(f"/onboarding/{step}").status_code == 404


def test_login_page_links_to_onboarding(client, seed):
    assert 'href="/onboarding/1"' in client.get("/login").content.decode()


def test_payment_step_shows_the_swipe_hint(client):
    html = client.get("/onboarding/3").content.decode()

    assert "Geser ke kiri untuk lanjut" in html
    assert 'class="card onboarding step-3"' in html


def test_other_steps_have_no_swipe_hint(client):
    assert "Geser ke kiri" not in client.get("/onboarding/2").content.decode()
