from django.urls import path

from . import api

app_name = "claims"

api_urlpatterns = [
    path("auth/login", api.login_view, name="api_login"),
    path("auth/logout", api.logout_view, name="api_logout"),
    path("me", api.me, name="api_me"),
    path("categories", api.categories, name="api_categories"),
]
