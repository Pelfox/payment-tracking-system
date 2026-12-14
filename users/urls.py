from django.conf import settings
from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import forms, views

app_name = "users"

urlpatterns = [
    path("register/", views.RegisterView.as_view(), name="register"),
    path("register-done/", views.RegisterDoneView.as_view(), name="register_done"),
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="users/auth_form.html",
            authentication_form=forms.LoginForm,
            extra_context={
                "title": "Вход",
                "button_label": "Войти",
                "site_name": settings.SITE_NAME,
            },
        ),
        name="login",
    ),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("profile/", views.ProfileView.as_view(), name="profile"),
    path("profile/edit/", views.ProfileUpdateView.as_view(), name="profile_edit"),
    path(
        "password-change/",
        auth_views.PasswordChangeView.as_view(
            template_name="users/auth_form.html",
            form_class=forms.StyledPasswordChangeForm,
            success_url=reverse_lazy("users:password_change_done"),
            extra_context={"title": "Смена пароля", "button_label": "Изменить пароль"},
        ),
        name="password_change",
    ),
    path(
        "password-change/done/",
        auth_views.PasswordChangeDoneView.as_view(
            template_name="users/auth_done.html",
            extra_context={
                "title": "Пароль изменён",
                "message": "Новый пароль сохранён.",
            },
        ),
        name="password_change_done",
    ),
    path(
        "password-reset/",
        auth_views.PasswordResetView.as_view(
            template_name="users/auth_form.html",
            form_class=forms.StyledPasswordResetForm,
            email_template_name="users/password_reset_email.txt",
            subject_template_name="users/password_reset_subject.txt",
            success_url=reverse_lazy("users:password_reset_done"),
            extra_context={
                "title": "Восстановление пароля",
                "button_label": "Получить ссылку",
            },
        ),
        name="password_reset",
    ),
    path(
        "password-reset/done/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="users/auth_done.html",
            extra_context={
                "title": "Запрос принят",
                "message": (
                    "Если учётная запись с этим адресом существует, "
                    "письмо со ссылкой для сброса пароля сформировано."
                ),
            },
        ),
        name="password_reset_done",
    ),
    path(
        "reset/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="users/password_reset_confirm.html",
            form_class=forms.StyledSetPasswordForm,
            success_url=reverse_lazy("users:password_reset_complete"),
            extra_context={"title": "Новый пароль", "button_label": "Сохранить пароль"},
        ),
        name="password_reset_confirm",
    ),
    path(
        "reset/done/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="users/auth_done.html",
            extra_context={
                "title": "Пароль восстановлен",
                "message": "Теперь вы можете войти с новым паролем.",
            },
        ),
        name="password_reset_complete",
    ),
]
