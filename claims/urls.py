from django.urls import path

from . import api, views

app_name = "claims"

api_urlpatterns = [
    path("auth/login", api.login_view, name="api_login"),
    path("auth/logout", api.logout_view, name="api_logout"),
    path("me", api.me, name="api_me"),
    path("categories", api.categories, name="api_categories"),
    path("claims", api.claims, name="api_claims"),
    path("claims/<int:claim_id>", api.claim_detail, name="api_claim_detail"),
    path("claims/<int:claim_id>/approve", api.approve, name="api_claim_approve"),
    path("claims/<int:claim_id>/reject", api.reject, name="api_claim_reject"),
    path("claims/<int:claim_id>/pay", api.pay, name="api_claim_pay"),
]

urlpatterns = [
    path("", views.my_claims, name="my_claims"),
    path("team", views.team_claims, name="team_claims"),
    path("payments", views.payments, name="payments"),
]
