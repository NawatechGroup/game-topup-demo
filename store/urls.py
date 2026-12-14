from django.urls import path

from . import api, test_api, views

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
    path("orders/<int:order_id>/items/<int:item_id>/refund", api.refund_item, name="refund_item"),
    path("finance/settlement", api.settlement, name="settlement"),
    path("ops/synthetic/latest", api.synthetic_latest, name="synthetic_latest"),
    path("ops/synthetic/run", api.synthetic_run, name="synthetic_run"),
    path("ops/alerts", api.alerts, name="alerts"),
    path("ops/alerts/<int:alert_id>/ack", api.alert_ack, name="alert_ack"),
    path("ops/outage", api.outage, name="outage"),
    # Test-setup API: SEED_API=1 only (store/test_api.py)
    path("test/orders", test_api.create_order, name="test_orders"),
    path("test/synthetic/run", test_api.synthetic_run, name="test_synthetic_run"),
    path("test/outage", test_api.outage, name="test_outage"),
]

urlpatterns = [
    path("", views.home, name="home"),
    path("login", views.player_login, name="login"),
    path("sms", views.sms_inbox, name="sms"),
    path("onboarding/<int:step>", views.onboarding, name="onboarding"),
    path("orders", views.my_orders, name="orders"),
    path("orders/export", views.export_orders, name="orders_export"),
    path("orders/<int:order_id>", views.order_detail, name="order_detail"),
    path("orders/<int:order_id>/refund/<int:item_id>", views.refund_item, name="refund_item"),
    path("ops/orders", views.ops_orders, name="ops_orders"),
    path("ops/synthetic", views.ops_synthetic, name="ops_synthetic"),
    path("finance/settlement", views.finance_settlement, name="finance_settlement"),
]
