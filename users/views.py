from typing import ClassVar

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, TemplateView, UpdateView

from .forms import ProfileForm, RegistrationForm


class RegisterView(CreateView):
    form_class = RegistrationForm
    template_name = "users/auth_form.html"
    success_url = reverse_lazy("users:register_done")
    extra_context: ClassVar = {
        "title": "Регистрация",
        "button_label": "Зарегистрироваться",
    }
    http_method_names = ("get", "post", "head")


class RegisterDoneView(TemplateView):
    template_name = "users/auth_done.html"
    extra_context: ClassVar = {
        "title": "Регистрация завершена",
        "message": "Учётная запись создана. Теперь вы можете войти в систему.",
    }
    http_method_names = ("get", "head")


class ProfileView(LoginRequiredMixin, TemplateView):
    template_name = "users/profile.html"
    http_method_names = ("get", "head")


class ProfileUpdateView(LoginRequiredMixin, UpdateView):
    form_class = ProfileForm
    template_name = "users/auth_form.html"
    success_url = reverse_lazy("users:profile")
    extra_context: ClassVar = {
        "title": "Редактирование профиля",
        "button_label": "Сохранить",
    }
    http_method_names = ("get", "post", "head")

    def get_object(self, queryset=None):
        return self.request.user

    def form_valid(self, form):
        messages.success(self.request, "Профиль обновлён.")
        return super().form_valid(form)
