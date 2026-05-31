from django.shortcuts import render, redirect
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.urls import reverse
from .forms import UserRegistrationForm, UserLoginForm, UserProfileForm
from django.core.mail import send_mail
from django.utils.crypto import get_random_string
from django.contrib.auth.forms import SetPasswordForm


def password_reset_request(request):
    """Запрос на восстановление пароля"""
    if request.method == 'POST':
        email = request.POST.get('email')
        try:
            user = User.objects.get(email=email)
            token = get_random_string(64)
            user.verification_token = token
            user.save()

            reset_url = request.build_absolute_uri(f'/users/reset-password/{token}/')
            send_mail(
                subject='Восстановление пароля',
                message=f'Перейдите по ссылке для сброса пароля: {reset_url}',
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=False,
            )
            messages.success(request, 'Ссылка для сброса пароля отправлена на ваш email')
            return redirect('users:login')
        except User.DoesNotExist:
            messages.error(request, 'Пользователь с таким email не найден')

    return render(request, 'users/password_reset.html')


def password_reset_confirm(request, token):
    """Установка нового пароля"""
    try:
        user = User.objects.get(verification_token=token)
    except User.DoesNotExist:
        messages.error(request, 'Неверная ссылка для сброса пароля')
        return redirect('users:login')

    if request.method == 'POST':
        form = SetPasswordForm(user, request.POST)
        if form.is_valid():
            form.save()
            user.verification_token = ''
            user.save()
            messages.success(request, 'Пароль успешно изменен!')
            return redirect('users:login')
    else:
        form = SetPasswordForm(user)

    return render(request, 'users/password_reset_confirm.html', {'form': form})


def register(request):
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST, request.FILES)
        if form.is_valid():
            user = form.save(commit=False)
            user.is_active = True
            user.save()
            messages.success(request, 'Регистрация успешна! Теперь вы можете войти.')
            return redirect('users:login')
    else:
        form = UserRegistrationForm()
    return render(request, 'users/register.html', {'form': form})


def user_login(request):
    if request.method == 'POST':
        form = UserLoginForm(request, data=request.POST)
        if form.is_valid():
            email = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(request, username=email, password=password)
            if user is not None:
                if user.is_blocked:
                    messages.error(request, 'Ваш аккаунт заблокирован')
                else:
                    login(request, user)
                    return redirect('index')
        messages.error(request, 'Неверный email или пароль')
    else:
        form = UserLoginForm()
    return render(request, 'users/login.html', {'form': form})


@login_required
def user_logout(request):
    logout(request)
    return redirect('index')


@login_required
def profile(request):
    if request.method == 'POST':
        form = UserProfileForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Профиль обновлен')
            return redirect('users:profile')
    else:
        form = UserProfileForm(instance=request.user)
    return render(request, 'users/profile.html', {'form': form})