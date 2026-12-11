"""Shared fixtures for every test, including the QA agent's tests in tests/qa_agent/.

Users (all dummy, password in claims.demo_data.DEMO_PASSWORD):
    andi, eka   employees, managed by budi
    budi        manager
    citra       finance
    dewi        employee whose account is locked (inactive)
"""

import json

import pytest
from django.test import Client

from claims import demo_data
from claims.models import Category


@pytest.fixture(autouse=True)
def _fast_password_hashing(settings):
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@pytest.fixture
def seed(db):
    """Load the demo categories and users into the test database."""
    demo_data.load()


@pytest.fixture
def categories(seed):
    """Categories by code: meal 150,000; transport 500,000; accommodation 1,500,000; medical 2,000,000."""
    return {c.code: c for c in Category.objects.all()}


def _user(username):
    from django.contrib.auth import get_user_model

    return get_user_model().objects.get(username=username)


@pytest.fixture
def employee_user(seed):
    return _user("andi")


@pytest.fixture
def other_employee_user(seed):
    return _user("eka")


@pytest.fixture
def manager_user(seed):
    return _user("budi")


@pytest.fixture
def finance_user(seed):
    return _user("citra")


@pytest.fixture
def locked_user(seed):
    return _user("dewi")


def _logged_in(user):
    client = Client()
    client.force_login(user)
    return client


@pytest.fixture
def employee_client(employee_user):
    return _logged_in(employee_user)


@pytest.fixture
def other_employee_client(other_employee_user):
    return _logged_in(other_employee_user)


@pytest.fixture
def manager_client(manager_user):
    return _logged_in(manager_user)


@pytest.fixture
def finance_client(finance_user):
    return _logged_in(finance_user)


@pytest.fixture
def clients(employee_client, other_employee_client, manager_client, finance_client):
    """Logged-in clients by role name, for steps like 'I am logged in as the manager'."""
    return {
        "employee": employee_client,
        "other employee": other_employee_client,
        "manager": manager_client,
        "finance": finance_client,
    }


@pytest.fixture
def post_json():
    """post_json(client, url, data) sends a JSON body and returns the response."""

    def _post(client, url, data=None):
        return client.post(url, data=json.dumps(data or {}), content_type="application/json")

    return _post
