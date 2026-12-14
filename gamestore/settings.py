"""Django settings for the game top-up store demo.

Dummy data only. The secret key below is for local development and tests;
set DJANGO_SECRET_KEY in any environment that is reachable by others.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key-for-the-game-store-demo")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver").split(",")

# DEMO_MODE=1 (default): the login OTP is shown on the page and the stub SMS inbox is open at /sms.
# SEED_API=1: the test-setup API under /api/test/ is on. Off by default; the container image turns it on.
DEMO_MODE = os.environ.get("DEMO_MODE", "1") == "1"
SEED_API = os.environ.get("SEED_API", "0") == "1"

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "store",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "gamestore.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "store.context_processors.demo",
            ],
        },
    },
]

WSGI_APPLICATION = "gamestore.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ.get("DB_PATH", BASE_DIR / "db.sqlite3"),
        # Several browsers and API clients use the app at once during a QA run:
        # take the write lock at the start of a transaction and wait for it instead of failing.
        "OPTIONS": {
            "transaction_mode": "IMMEDIATE",
            "timeout": 20,
            "init_command": "PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;",
        },
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
]

LANGUAGE_CODE = "id"
TIME_ZONE = "Asia/Jakarta"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

LOGIN_URL = "store:login"  # players: phone + OTP; staff use /accounts/login/
LOGIN_REDIRECT_URL = "store:home"
LOGOUT_REDIRECT_URL = "store:login"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Signs the order export so that partners can check a file came from the store.
EXPORT_SIGNING_KEY = "game-demo-export-key-000000-not-a-real-secret"
