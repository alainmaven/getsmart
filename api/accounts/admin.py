from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("Cognito", {"fields": ("cognito_sub",)}),)
    list_display = UserAdmin.list_display + ("cognito_sub",)
    readonly_fields = ("cognito_sub",)
