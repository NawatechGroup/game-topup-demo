"""Web pages. They use the same rules as the API."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from . import orders as order_rules
from . import promos as promo_rules
from .catalog import catalog
from .errors import StoreError
from .models import OrderStatus, Role


def no_access(request):
    return render(request, "store/no_access.html", status=403)


@login_required
def home(request):
    profile = getattr(request.user, "profile", None)
    if profile is None:
        return no_access(request)
    if profile.role == Role.PLAYER and request.method == "POST":
        try:
            order = order_rules.place_order(
                request.user,
                request.POST.get("product"),
                request.POST.get("channel"),
                request.POST.get("payment_method"),
                request.POST.get("promo_code", "").strip() or None,
            )
        except StoreError as exc:
            messages.error(request, exc.message)
        else:
            if order.status == OrderStatus.DELIVERED:
                text = f"Top-up berhasil. Kode voucher: {order.voucher_code}"
                if order.cashback:
                    text += f". Cashback {promo_rules.rupiah(order.cashback)} masuk ke saldo toko"
                messages.success(request, text + ".")
            else:
                messages.error(request, f"Top-up gagal. {order_rules.FAILURE_MESSAGES[order.failure_reason]}")
            return redirect("store:home")
    context = {"catalog": catalog()}
    if profile.role == Role.PLAYER:
        context["orders"] = order_rules.orders_for(request.user, "mine")[:20]
        context["promos"] = promo_rules.active_promos()
    return render(request, "store/home.html", context)
