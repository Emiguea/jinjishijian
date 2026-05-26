from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models


class User(AbstractUser):
    ROLE_CHOICES = [
        ('reporter', '上报员'),
        ('handler', '处理员'),
        ('admin', '管理员'),
    ]
    role = models.CharField('角色', max_length=20, choices=ROLE_CHOICES, default='reporter')

    class Meta:
        verbose_name = '用户'
        verbose_name_plural = '用户'


class Event(models.Model):
    TYPE_CHOICES = [
        ('fire', '火灾'),
        ('flood', '洪涝'),
        ('earthquake', '地震'),
        ('traffic', '交通事故'),
        ('chemical', '化学泄漏'),
        ('other', '其他'),
    ]

    STATUS_CHOICES = [
        ('pending', '待处理'),
        ('processing', '处理中'),
        ('resolved', '已解决'),
    ]

    URGENCY_CHOICES = [
        ('low', '低'),
        ('medium', '中'),
        ('high', '高'),
        ('critical', '紧急'),
    ]

    title = models.CharField('事件标题', max_length=200)
    event_type = models.CharField('事件类型', max_length=20, choices=TYPE_CHOICES)
    location = models.CharField('事件地点', max_length=300)
    description = models.TextField('事件描述')
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='pending')
    reported_at = models.DateTimeField('上报时间', auto_now_add=True)
    reporter = models.ForeignKey(
        User, on_delete=models.CASCADE, verbose_name='上报人', related_name='reported_events'
    )
    handler = models.ForeignKey(
        User, on_delete=models.SET_NULL, verbose_name='处理员',
        related_name='handled_events', null=True, blank=True
    )
    urgency = models.CharField('紧急程度', max_length=20, choices=URGENCY_CHOICES, default='medium')
    area = models.CharField('区域分类', max_length=100, blank=True, default='')

    class Meta:
        verbose_name = '紧急事件'
        verbose_name_plural = '紧急事件'
        ordering = ['-reported_at']
        permissions = [
            ('can_handle_event', '可以接单处理事件'),
        ]

    ALLOWED_TRANSITIONS = {
        'pending': ('processing',),
        'processing': ('resolved',),
        'resolved': (),
    }

    def __str__(self):
        return self.title

    def clean(self):
        super().clean()
        if not self.pk:
            return
        old_status = Event.objects.values_list('status', flat=True).get(pk=self.pk)
        if old_status == self.status:
            return
        allowed = self.ALLOWED_TRANSITIONS.get(old_status, ())
        if self.status not in allowed:
            raise ValidationError(
                {'status': f'状态不允许从「{self.get_old_status_display(old_status)}」变更为「{self.get_status_display()}」'}
            )

    def get_old_status_display(self, old_status):
        return dict(self.STATUS_CHOICES).get(old_status, old_status)

    def save(self, *args, **kwargs):
        if self.pk:
            old_status = Event.objects.values_list('status', flat=True).get(pk=self.pk)
            if old_status != self.status:
                allowed = self.ALLOWED_TRANSITIONS.get(old_status, ())
                if self.status not in allowed:
                    raise ValidationError(
                        {'status': f'状态不允许从「{dict(self.STATUS_CHOICES)[old_status]}」变更为「{dict(self.STATUS_CHOICES)[self.status]}」'}
                    )
        super().save(*args, **kwargs)


class EventLog(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, verbose_name='事件', related_name='logs')
    operator = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name='操作人')
    from_status = models.CharField('原状态', max_length=20, choices=Event.STATUS_CHOICES)
    to_status = models.CharField('新状态', max_length=20, choices=Event.STATUS_CHOICES)
    note = models.TextField('备注说明', blank=True, default='')
    created_at = models.DateTimeField('操作时间', auto_now_add=True)

    class Meta:
        verbose_name = '事件操作日志'
        verbose_name_plural = '事件操作日志'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.event.title}: {self.get_from_status_display()} → {self.get_to_status_display()}'


class Notification(models.Model):
    recipient = models.ForeignKey(
        User, on_delete=models.CASCADE, verbose_name='接收人', related_name='notifications'
    )
    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, verbose_name='关联事件', related_name='notifications'
    )
    message = models.TextField('通知内容')
    is_read = models.BooleanField('已读', default=False)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        verbose_name = '通知'
        verbose_name_plural = '通知'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.recipient.username}: {self.message[:30]}'
