from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin

from .forms import (
    AdminUserChangeForm,
    AdminUserCreationForm,
    UsuarioInlineForm,
)
from .models import Usuario


class UsuarioInline(admin.StackedInline):
    model = Usuario
    form = UsuarioInlineForm
    can_delete = False
    extra = 1


class UsuarioAdmin(UserAdmin):
    form = AdminUserChangeForm
    add_form = AdminUserCreationForm
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("username", "email", "password1", "password2"),
            },
        ),
    )
    inlines = (*UserAdmin.inlines, UsuarioInline)

admin.site.unregister(get_user_model())
admin.site.register(get_user_model(), UsuarioAdmin)
