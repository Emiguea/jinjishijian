from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType

from events.models import Event, EventLog


class Command(BaseCommand):
    help = '创建权限组并分配权限'

    def handle(self, *args, **options):
        event_ct = ContentType.objects.get_for_model(Event)
        log_ct = ContentType.objects.get_for_model(EventLog)

        reporters_group, _ = Group.objects.get_or_create(name='上报员')
        handlers_group, _ = Group.objects.get_or_create(name='处理员')
        admins_group, _ = Group.objects.get_or_create(name='管理员')

        add_event = Permission.objects.get(codename='add_event', content_type=event_ct)
        view_event = Permission.objects.get(codename='view_event', content_type=event_ct)
        change_event = Permission.objects.get(codename='change_event', content_type=event_ct)
        can_handle = Permission.objects.get(codename='can_handle_event', content_type=event_ct)
        view_log = Permission.objects.get(codename='view_eventlog', content_type=log_ct)
        add_log = Permission.objects.get(codename='add_eventlog', content_type=log_ct)

        reporters_group.permissions.set([add_event, view_event])
        handlers_group.permissions.set([view_event, change_event, can_handle, view_log, add_log])
        admins_group.permissions.set(Permission.objects.all())

        self.stdout.write(self.style.SUCCESS('权限组创建完成'))
