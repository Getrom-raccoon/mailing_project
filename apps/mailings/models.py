from django.db import models
from django.utils import timezone
from apps.mail_messages.models import Message


class Mailing(models.Model):
    STATUS_CHOICES = [
        ('created', 'Создана'),
        ('started', 'Запущена'),
        ('completed', 'Завершена'),
    ]

    start_time = models.DateTimeField(verbose_name='Дата и время начала')
    end_time = models.DateTimeField(verbose_name='Дата и время окончания')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='created', verbose_name='Статус')
    message = models.ForeignKey('mail_messages.Message', on_delete=models.CASCADE, verbose_name='Сообщение',
                                related_name='mailings')
    recipients = models.ManyToManyField('clients.Client', verbose_name='Получатели', related_name='mailings')
    owner = models.ForeignKey('users.User', on_delete=models.SET_NULL, null=True, blank=True,
                              verbose_name='Владелец', related_name='mailings')
    is_active = models.BooleanField(default=True, verbose_name='Активна')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата создания')

    class Meta:
        verbose_name = 'Рассылка'
        verbose_name_plural = 'Рассылки'
        permissions = [
            ('can_disable_mailing', 'Может отключать рассылки'),
        ]

    def __str__(self):
        return f"Рассылка #{self.id}"

    def update_status(self):
        now = timezone.now()
        if now > self.end_time:
            new_status = 'completed'
        elif now >= self.start_time:
            new_status = 'started'
        else:
            new_status = 'created'

        if self.status != new_status:
            self.status = new_status
            self.save(update_fields=['status'])
        return self.status

    def can_send(self):
        now = timezone.now()
        return self.start_time <= now <= self.end_time and self.is_active


class MailingAttempt(models.Model):
    STATUS_CHOICES = [
        ('success', 'Успешно'),
        ('failed', 'Не успешно'),
    ]

    mailing = models.ForeignKey(Mailing, on_delete=models.CASCADE, verbose_name='Рассылка',
                                related_name='attempts')
    attempt_time = models.DateTimeField(auto_now_add=True, verbose_name='Дата и время попытки')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, verbose_name='Статус')
    server_response = models.TextField(blank=True, null=True, verbose_name='Ответ сервера')

    class Meta:
        verbose_name = 'Попытка отправки'
        verbose_name_plural = 'Попытки отправки'

    def __str__(self):
        return f"Попытка #{self.id} - {self.get_status_display()}"