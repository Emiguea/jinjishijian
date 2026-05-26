from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import F, ExpressionWrapper, DurationField, Subquery, OuterRef
from django.utils.dateparse import parse_date
from django_q.tasks import async_task

from .models import Event, EventLog, Notification
from .forms import RegisterForm, EventForm, EventNoteForm
from .decorators import role_required


def login_view(request):
    if request.user.is_authenticated:
        return redirect('event_list')
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect('event_list')
        messages.error(request, '用户名或密码错误')
    return render(request, 'events/login.html')


def register_view(request):
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('event_list')
    else:
        form = RegisterForm()
    return render(request, 'events/register.html', {'form': form})


def logout_view(request):
    logout(request)
    return redirect('login')


@login_required
def event_list(request):
    if request.user.role in ('admin', 'handler') or request.user.is_superuser:
        events = Event.objects.select_related('reporter', 'handler').all()
    else:
        events = Event.objects.filter(reporter=request.user).select_related('reporter', 'handler')

    event_type = request.GET.get('event_type')
    if event_type:
        events = events.filter(event_type=event_type)

    urgency = request.GET.get('urgency')
    if urgency:
        events = events.filter(urgency=urgency)

    date_from = request.GET.get('date_from')
    if date_from:
        parsed = parse_date(date_from)
        if parsed:
            events = events.filter(reported_at__date__gte=parsed)

    date_to = request.GET.get('date_to')
    if date_to:
        parsed = parse_date(date_to)
        if parsed:
            events = events.filter(reported_at__date__lte=parsed)

    sort = request.GET.get('sort')
    if sort == 'handle_time':
        resolved_time = EventLog.objects.filter(
            event=OuterRef('pk'), to_status='resolved'
        ).order_by('-created_at').values('created_at')[:1]

        events = events.annotate(
            resolved_at=Subquery(resolved_time)
        ).annotate(
            handle_duration=ExpressionWrapper(
                F('resolved_at') - F('reported_at'),
                output_field=DurationField()
            )
        ).order_by(F('handle_duration').asc(nulls_last=True))

    return render(request, 'events/event_list.html', {'events': events})


@login_required
@role_required('reporter', 'admin')
def event_create(request):
    if request.method == 'POST':
        form = EventForm(request.POST)
        if form.is_valid():
            event = form.save(commit=False)
            event.reporter = request.user
            event.save()
            messages.success(request, '事件上报成功')
            return redirect('event_list')
    else:
        form = EventForm()
    return render(request, 'events/event_create.html', {'form': form})


@login_required
def event_detail(request, pk):
    event = get_object_or_404(Event.objects.select_related('reporter', 'handler'), pk=pk)
    user = request.user

    if user.role == 'reporter' and event.reporter != user and not user.is_superuser:
        raise PermissionDenied

    logs = event.logs.select_related('operator').all()
    note_form = None

    can_update = (
        user.is_superuser
        or user.role == 'admin'
        or (user.role == 'handler' and event.handler == user)
    )
    if can_update and event.status != 'resolved':
        note_form = EventNoteForm(current_status=event.status)

    return render(request, 'events/event_detail.html', {
        'event': event,
        'logs': logs,
        'note_form': note_form,
    })


@login_required
@role_required('handler', 'admin')
def event_accept(request, pk):
    with transaction.atomic():
        event = get_object_or_404(Event.objects.select_for_update(), pk=pk)

        if event.status != 'pending':
            messages.warning(request, '该事件已被接单')
            return redirect('event_detail', pk=pk)

        event.status = 'processing'
        event.handler = request.user
        event.save()

        EventLog.objects.create(
            event=event,
            operator=request.user,
            from_status='pending',
            to_status='processing',
            note=f'{request.user.username} 接单处理',
        )

    async_task('events.tasks.notify_event_accepted', event.id, request.user.username)
    messages.success(request, '接单成功，请及时处理')
    return redirect('event_detail', pk=pk)


@login_required
@role_required('handler', 'admin')
def event_update(request, pk):
    event = get_object_or_404(Event, pk=pk)
    user = request.user

    if event.status == 'resolved':
        messages.warning(request, '该事件已解决，无法更新')
        return redirect('event_detail', pk=pk)

    if not user.is_superuser and user.role != 'admin' and event.handler != user:
        messages.error(request, '只有该事件的接单处理员才能更新进度')
        return redirect('event_detail', pk=pk)

    if request.method == 'POST':
        form = EventNoteForm(request.POST, current_status=event.status)
        if form.is_valid():
            old_status = event.status
            new_status = form.cleaned_data['new_status']
            note = form.cleaned_data['note']

            event.status = new_status
            event.save()

            EventLog.objects.create(
                event=event,
                operator=user,
                from_status=old_status,
                to_status=new_status,
                note=note,
            )

            async_task('events.tasks.notify_status_change', event.id, user.id, old_status, new_status)
            messages.success(request, '事件状态已更新')
            return redirect('event_detail', pk=pk)
    else:
        form = EventNoteForm(current_status=event.status)

    return render(request, 'events/event_detail.html', {
        'event': event,
        'logs': event.logs.select_related('operator').all(),
        'note_form': form,
    })


@login_required
def notification_list(request):
    notifications = Notification.objects.filter(
        recipient=request.user
    ).select_related('event').order_by('-created_at')
    return render(request, 'events/notification_list.html', {
        'notifications': notifications,
    })


@login_required
def notification_mark_read(request, pk):
    notification = get_object_or_404(Notification, pk=pk, recipient=request.user)
    notification.is_read = True
    notification.save(update_fields=['is_read'])
    return redirect('notification_list')


@login_required
def notification_mark_all_read(request):
    Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
    return redirect('notification_list')
