from django import forms
from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordChangeForm,
    PasswordResetForm,
    SetPasswordForm,
    UserCreationForm,
)

from .models import User


class StyledFormMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"


class UserDetailsMixin(StyledFormMixin):
    def clean_name(self):
        name = " ".join(self.cleaned_data["name"].split())
        if not name:
            raise forms.ValidationError("Укажите имя для отображения.")
        return name

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        existing = User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk)
        if existing.exists():
            raise forms.ValidationError(
                "Этот адрес электронной почты уже используется."
            )
        return email


class RegistrationForm(UserDetailsMixin, UserCreationForm):
    name = forms.CharField(label="Имя для отображения", max_length=150)
    email = forms.EmailField(label="Электронная почта", required=True)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "name", "email")


class ProfileForm(UserDetailsMixin, forms.ModelForm):
    name = forms.CharField(label="Имя для отображения", max_length=150)
    email = forms.EmailField(label="Электронная почта", required=True)

    class Meta:
        model = User
        fields = ("name", "email")


class LoginForm(StyledFormMixin, AuthenticationForm):
    pass


class StyledPasswordChangeForm(StyledFormMixin, PasswordChangeForm):
    pass


class StyledPasswordResetForm(StyledFormMixin, PasswordResetForm):
    pass


class StyledSetPasswordForm(StyledFormMixin, SetPasswordForm):
    pass
