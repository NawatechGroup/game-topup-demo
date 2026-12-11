from django.urls import path

from . import api, views

app_name = "store"

api_urlpatterns = [
    path("auth/login", api.login_view, name="login"),
    path("auth/logout", api.logout_view, name="logout"),
    path("me", api.me, name="me"),
    path("catalog", api.catalog, name="catalog"),
    path("promos", api.promos, name="promos"),
    path("orders", api.orders, name="orders"),
    path("orders/<int:order_id>", api.order_detail, name="order_detail"),
    path("orders/<int:order_id>/refund", api.refund, name="refund"),
    path("finance/settlement", api.settlement, name="settlement"),
]

urlpatterns = [
    path("", views.home, name="home"),
    path("ops/orders", views.ops_orders, name="ops_orders"),
    path("finance/settlement", views.finance_settlement, name="finance_settlement"),
]
