"""Shared fixtures for every test, including the QA agent's tests in tests/qa_agent/.

Users (all dummy, password in store.demo_data.DEMO_PASSWORD):
    andi    player, balance Rp 50.000
    eka     player, balance Rp 0
    budi    ops (customer support and monitoring)
    citra   finance
    dewi    player whose account is locked (inactive)
    probe   synthetic-check account, left out of reports
"""

import json

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from store import demo_data
from store.models import Game, PaymentMethod, Partner, Product


@pytest.fixture(autouse=True)
def _fast_password_hashing(settings):
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@pytest.fixture
def seed(db):
    """Load the demo games, products, partners, payment types and users."""
    demo_data.load()


@pytest.fixture
def products(seed):
    """Products by code, e.g. products["nq-300"] (Nusantara Quest 300 Permata, Rp 70.000)."""
    return {p.code: p for p in Product.objects.select_related("game", "partner")}


@pytest.fixture
def games(seed):
    return {g.code: g for g in Game.objects.all()}


@pytest.fixture
def partners(seed):
    return {p.code: p for p in Partner.objects.all()}


@pytest.fixture
def payment_methods(seed):
    """Payment types by code: pulsa (max Rp 250.000), ewallet, va, balance."""
    return {m.code: m for m in PaymentMethod.objects.all()}


def _user(username):
    return get_user_model().objects.get(username=username)


@pytest.fixture
def player_user(seed):
    return _user("andi")


@pytest.fixture
def other_player_user(seed):
    return _user("eka")


@pytest.fixture
def ops_user(seed):
    return _user("budi")


@pytest.fixture
def finance_user(seed):
    return _user("citra")


@pytest.fixture
def locked_user(seed):
    return _user("dewi")


@pytest.fixture
def probe_user(seed):
    return _user("probe")


def _logged_in(user):
    client = Client()
    client.force_login(user)
    return client


@pytest.fixture
def player_client(player_user):
    return _logged_in(player_user)


@pytest.fixture
def other_player_client(other_player_user):
    return _logged_in(other_player_user)


@pytest.fixture
def ops_client(ops_user):
    return _logged_in(ops_user)


@pytest.fixture
def finance_client(finance_user):
    return _logged_in(finance_user)


@pytest.fixture
def clients(player_client, other_player_client, ops_client, finance_client):
    """Logged-in clients by role name, for steps like 'I am logged in as the ops agent'."""
    return {
        "player": player_client,
        "other player": other_player_client,
        "ops agent": ops_client,
        "finance officer": finance_client,
    }


@pytest.fixture
def post_json():
    """post_json(client, url, data) sends a JSON body and returns the response."""

    def _post(client, url, data=None):
        return client.post(url, data=json.dumps(data or {}), content_type="application/json")

    return _post
