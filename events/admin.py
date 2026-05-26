from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User, Event, EventLog, Notification


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ['username', 'role', 'is_active', 'date_joined']
    list_filter = ['role', 'is_active']
    fieldsets = BaseUserAdmin.fieldsets + (
        ('角色信息', {'fields': ('role',)}),
    )


class EventLogInline(admin.TabularInline):
    model = EventLog
    extra = 0
    readonly_fields = ['operator', 'from_status', 'to_status', 'note', 'created_at']


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ['title', 'event_type', 'urgency', 'area', 'status', 'location', 'reporter', 'handler', 'reported_at']
    list_filter = ['event_type', 'urgency', 'status', 'reported_at']
    search_fields = ['title', 'location', 'area', 'description']
    readonly_fields = ['reported_at', 'reporter']
    inlines = [EventLogInline]


@admin.register(EventLog)
class EventLogAdmin(admin.ModelAdmin):
    list_display = ['event', 'operator', 'from_status', 'to_status', 'created_at']
    list_filter = ['to_status', 'created_at']
    readonly_fields = ['event', 'operator', 'from_status', 'to_status', 'note', 'created_at']


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ['recipient', 'event', 'message', 'is_read', 'created_at']
    list_filter = ['is_read', 'created_at']
    readonly_fields = ['recipient', 'event', 'message', 'created_at']
