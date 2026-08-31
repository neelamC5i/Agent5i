from django.contrib import admin
from .models import (
    UserAccess,
    Notification,
    TokenUsageHistory,
    Credentials,
    ModelAccessRestriction,
    ConcurrencyPermission,
)
from django.contrib.auth.models import User
from django.contrib.auth.admin import UserAdmin as DefaultUserAdmin

admin.site.unregister(User)


class CustomUserAdmin(DefaultUserAdmin):
    ordered_fields = ['id', 'username', 'email']
    remaining_fields = [field.name for field in User._meta.get_fields()
                        if field.name not in ['id', 'username', 'email']
                        and not field.many_to_many
                        and not field.one_to_many]
    list_display = ordered_fields + remaining_fields + ['get_groups']
    list_filter = ('is_staff', 'is_superuser', 'is_active', 'date_joined')
    search_fields = ('username', 'email', 'first_name', 'last_name')

    # Add groups, user_permissions, is_staff, and is_superuser fields in fieldsets and add_fieldsets
    fieldsets = [
        fieldset for fieldset in DefaultUserAdmin.fieldsets
        if 'groups' not in fieldset[1]['fields'] and 'user_permissions' not in fieldset[1]['fields']
    ] + [
        (None, {'fields': ('groups', 'user_permissions', 'is_staff', 'is_superuser')}),
    ]

    add_fieldsets = [
        fieldset for fieldset in DefaultUserAdmin.add_fieldsets
        if 'groups' not in fieldset[1]['fields'] and 'user_permissions' not in fieldset[1]['fields']
    ] + [
        (None, {'fields': ('groups', 'user_permissions', 'is_staff', 'is_superuser')}),
    ]

    def get_groups(self, obj):
        return ", ".join([group.name for group in obj.groups.all()]) if obj.groups.exists() else "No Group"
    get_groups.short_description = 'Groups'

    def get_user_permissions(self, obj):
        return ", ".join([perm.name for perm in obj.user_permissions.all()]) if obj.user_permissions.exists() else "No Permissions"
    get_user_permissions.short_description = 'User Permissions'


class NotificationAdmin(admin.ModelAdmin):
    list_display = [field.name for field in Notification._meta.get_fields()]


class UserAccessAdmin(admin.ModelAdmin):
    list_display = [field.name for field in UserAccess._meta.get_fields()]


class TokenUsageHistoryAdmin(admin.ModelAdmin):
    list_display = [field.name for field in TokenUsageHistory._meta.get_fields()]


class CredentialsAdmin(admin.ModelAdmin):
    list_display = [field.name for field in Credentials._meta.get_fields()]


class ModelAccessRestrictionAdmin(admin.ModelAdmin):
    list_display = ['model_id']
    search_fields = ['model_id']
    filter_horizontal = ['allowed_groups', 'allowed_users']


class ConcurrencyPermissionAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'created_at']
    search_fields = ['user__username', 'user__email']
    autocomplete_fields = ['user']


admin.site.register(TokenUsageHistory, TokenUsageHistoryAdmin)
admin.site.register(User, CustomUserAdmin)
admin.site.register(UserAccess, UserAccessAdmin)
admin.site.register(Notification, NotificationAdmin)
admin.site.register(Credentials, CredentialsAdmin)
admin.site.register(ModelAccessRestriction, ModelAccessRestrictionAdmin)
admin.site.register(ConcurrencyPermission, ConcurrencyPermissionAdmin)
