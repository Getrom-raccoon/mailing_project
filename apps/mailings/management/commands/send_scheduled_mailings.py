from django.core.management.base import BaseCommand
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
from apps.mailings.models import Mailing, MailingAttempt


class Command(BaseCommand):
    help = 'Отправляет запланированные рассылки'

    def handle(self, *args, **options):
        self.stdout.write('Запуск отправки запланированных рассылок...')

        # Получаем активные рассылки, которые можно отправлять
        mailings = Mailing.objects.filter(
            is_active=True,
            start_time__lte=timezone.now(),
            end_time__gte=timezone.now()
        )

        success_count = 0
        for mailing in mailings:
            mailing.update_status()

            if mailing.status != 'started':
                continue

            recipients = mailing.recipients.all()
            for recipient in recipients:
                try:
                    send_mail(
                        subject=mailing.message.subject,
                        message=mailing.message.body,
                        from_email=settings.DEFAULT_FROM_EMAIL,
                        recipient_list=[recipient.email],
                        fail_silently=False,
                    )
                    MailingAttempt.objects.create(
                        mailing=mailing,
                        status='success',
                        server_response='Письмо успешно отправлено'
                    )
                except Exception as e:
                    MailingAttempt.objects.create(
                        mailing=mailing,
                        status='failed',
                        server_response=str(e)
                    )

            success_count += 1
            self.stdout.write(f'Рассылка #{mailing.id} обработана')

        self.stdout.write(self.style.SUCCESS(f'Готово! Обработано рассылок: {success_count}'))