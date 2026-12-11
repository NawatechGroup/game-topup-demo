from django.contrib import admin

from .models import Game, PaymentMethod, Partner, Product, Profile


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
