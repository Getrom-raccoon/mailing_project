from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic import ListView, DetailView, CreateView, UpdateView, DeleteView
from django.urls import reverse_lazy
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.mail import send_mail
from django.conf import settings
from django.core.cache import cache
from .models import Mailing, MailingAttempt
from apps.clients.models import Client
from apps.mail_messages.models import Message


def index(request):
    """Главная страница со статистикой"""
    cache_key = 'index_stats'
    stats = cache.get(cache_key)

    if stats is None:
        stats = {
            'total_mailings': Mailing.objects.count(),
            'active_mailings': Mailing.objects.filter(is_active=True).count(),
            'total_clients': Client.objects.count(),
        }
        cache.set(cache_key, stats, 300)

    return render(request, 'index.html', stats)


class MailingListView(LoginRequiredMixin, ListView):
    model = Mailing
    template_name = 'mailings/mailing_list.html'
    context_object_name = 'mailings'

    def get_queryset(self):
        user = self.request.user
        if user.has_perm('mailings.can_view_all_mailings'):
            return Mailing.objects.all()
        return Mailing.objects.filter(owner=user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = 'Рассылки'
        return context


class MailingDetailView(LoginRequiredMixin, UserPassesTestMixin, DetailView):
    model = Mailing
    template_name = 'mailings/mailing_detail.html'
    context_object_name = 'mailing'

    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        obj.update_status()
        return obj

    def test_func(self):
        mailing = self.get_object()
        user = self.request.user
        return mailing.owner == user or user.has_perm('mailings.can_view_all_mailings')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        attempts = self.object.attempts.all()
        context['total_attempts'] = attempts.count()
        context['success_attempts'] = attempts.filter(status='success').count()
        context['failed_attempts'] = attempts.filter(status='failed').count()
        context['title'] = f'Рассылка #{self.object.id}'
        return context


class MailingCreateView(LoginRequiredMixin, CreateView):
    model = Mailing
    template_name = 'mailings/mailing_form.html'
    fields = ['start_time', 'end_time', 'message', 'recipients']

    def form_valid(self, form):
        form.instance.owner = self.request.user
        messages.success(self.request, 'Рассылка успешно создана')
        response = super().form_valid(form)
        cache.delete('index_stats')
        return response

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields['message'].queryset = Message.objects.filter(owner=self.request.user)
        form.fields['recipients'].queryset = Client.objects.filter(owner=self.request.user)
        return form

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = 'Создание рассылки'
        return form

    def get_success_url(self):
        return reverse_lazy('mailings:detail', kwargs={'pk': self.object.pk})


class MailingUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Mailing
    template_name = 'mailings/mailing_form.html'
    fields = ['start_time', 'end_time', 'message', 'recipients', 'is_active']

    def test_func(self):
        mailing = self.get_object()
        return mailing.owner == self.request.user

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields['message'].queryset = Message.objects.filter(owner=self.request.user)
        form.fields['recipients'].queryset = Client.objects.filter(owner=self.request.user)
        return form

    def get_success_url(self):
        messages.success(self.request, 'Рассылка успешно обновлена')
        return reverse_lazy('mailings:detail', kwargs={'pk': self.object.pk})

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = 'Редактирование рассылки'
        return context


class MailingDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Mailing
    template_name = 'mailings/mailing_confirm_delete.html'
    success_url = reverse_lazy('mailings:list')

    def test_func(self):
        mailing = self.get_object()
        return mailing.owner == self.request.user

    def form_valid(self, form):
        messages.success(self.request, 'Рассылка успешно удалена')
        cache.delete('index_stats')
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = 'Удаление рассылки'
        return context


@login_required
def send_mailing_now(request, pk):
    mailing = get_object_or_404(Mailing, pk=pk)

    if mailing.owner != request.user and not request.user.has_perm('mailings.can_disable_mailing'):
        messages.error(request, 'У вас нет прав для отправки этой рассылки')
        return redirect('mailings:list')

    mailing.update_status()

    if not mailing.can_send():
        messages.error(request, 'Рассылка не может быть отправлена в данный момент')
        return redirect('mailings:detail', pk=pk)

    recipients = mailing.recipients.all()

    if not recipients.exists():
        messages.warning(request, 'Нет получателей для этой рассылки')
        return redirect('mailings:detail', pk=pk)

    success_count = 0
    failed_count = 0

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
            success_count += 1
        except Exception as e:
            MailingAttempt.objects.create(
                mailing=mailing,
                status='failed',
                server_response=str(e)
            )
            failed_count += 1

    messages.success(request, f'Отправка завершена! Успешно: {success_count}, Ошибок: {failed_count}')
    cache.delete('index_stats')

    return redirect('mailings:detail', pk=pk)