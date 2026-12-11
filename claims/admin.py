from django.contrib import admin

from .models import Category, Employee


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "department", "manager")
    list_filter = ("role", "department")


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "limit_amount", "is_active")
    list_filter = ("is_active",)
