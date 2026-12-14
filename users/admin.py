from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from payments.admin import PaymentInline

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("id", "username", "name", "email", "is_staff", "is_active")
    list_display_links = ("id", "username")
    search_fields = ("username", "name", "email")
    ordering = ("username",)
    list_per_page = 20
    inlines = (PaymentInline,)
    fieldsets = (*UserAdmin.fieldsets, ("Отображение в системе", {"fields": ("name",)}))
    add_fieldsets = (
        *UserAdmin.add_fieldsets,
        ("Профиль", {"fields": ("name", "email")}),
    )
