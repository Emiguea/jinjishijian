from .models import Notification, Event


def notify_event_accepted(event_id, handler_username):
    try:
        event = Event.objects.select_related('reporter').get(pk=event_id)
    except Event.DoesNotExist:
        return

    Notification.objects.create(
        recipient=event.reporter,
        event=event,
        message=f'您上报的事件「{event.title}」已被 {handler_username} 接单处理。',
    )


def notify_status_change(event_id, operator_id, old_status, new_status):
    try:
        event = Event.objects.select_related('reporter', 'handler').get(pk=event_id)
    except Event.DoesNotExist:
        return

    status_display = dict(Event.STATUS_CHOICES)
    message = f'事件「{event.title}」状态已从「{status_display[old_status]}」变更为「{status_display[new_status]}」。'

    recipients = set()
    if event.reporter_id and event.reporter_id != operator_id:
        recipients.add(event.reporter_id)
    if event.handler_id and event.handler_id != operator_id:
        recipients.add(event.handler_id)

    notifications = [
        Notification(recipient_id=uid, event=event, message=message)
        for uid in recipients
    ]
    if notifications:
        Notification.objects.bulk_create(notifications)
