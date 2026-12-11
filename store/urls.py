from django.urls import path

from . import api, views

app_name = "store"

api_urlpatterns = [
    path("auth/login", api.login_view, name="login"),
    path("auth/logout", api.logout_view, name="logout"),
    path("me", api.me, name="me"),
    path("catalog", api.catalog, name="catalog"),
]

urlpatterns = [
    path("", views.home, name="home"),
]
