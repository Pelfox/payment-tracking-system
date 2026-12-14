from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    name = models.CharField("Имя для отображения", max_length=150, blank=True)
    REQUIRED_FIELDS = ("email", "name")

    def __str__(self):
        return self.name or self.username

    class Meta(AbstractUser.Meta):
        # Сохраняем существующие учётные записи, связи групп и журнал администратора.
        db_table = "auth_user"
        swappable = "AUTH_USER_MODEL"
