from django.contrib import admin

from .models import Game, Order, OrderItem, PaymentMethod, Partner, Product, Profile, Promo, PromoClaim


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "phone", "balance", "is_synthetic")
    list_filter = ("role", "is_synthetic")


@admin.register(Partner)
class PartnerAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "simulate_outage")


@admin.register(Game)
class GameAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "currency_name")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("code", "game", "name", "price", "partner", "is_active")
    list_filter = ("game", "partner", "is_active")


@admin.register(PaymentMethod)
class PaymentMethodAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "max_amount", "is_active", "simulate_outage")


@admin.register(Promo)
class PromoAdmin(admin.ModelAdmin):
    list_display = ("code", "cashback_percent", "max_cashback", "min_purchase", "quota", "max_claims_per_player", "valid_from", "valid_until", "is_active")


@admin.register(PromoClaim)
class PromoClaimAdmin(admin.ModelAdmin):
    list_display = ("promo", "player", "order", "cashback", "created_at")


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    inlines = [OrderItemInline]
    list_display = ("pk", "player", "items_summary", "channel", "payment_method", "price", "cashback", "status", "created_at")
    list_filter = ("status", "channel", "payment_method")
