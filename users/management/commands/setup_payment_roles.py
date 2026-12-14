from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

MANAGER_GROUP = "Менеджеры платежей"


class Command(BaseCommand):
    help = (
        "Создать группу менеджеров с правами просмотра, "
        "изменения и отмены любых платежей."
    )

    @transaction.atomic
    def handle(self, *args, **options):
        permissions = list(
            Permission.objects.filter(
                content_type__app_label="payments",
                content_type__model="payment",
                codename__in=("view_payment", "change_payment", "cancel_payment"),
            )
        )
        if len(permissions) != 3:
            raise CommandError("Сначала примените миграции: python manage.py migrate")
        group, _ = Group.objects.get_or_create(name=MANAGER_GROUP)
        group.permissions.add(*permissions)
        self.stdout.write(self.style.SUCCESS(f"Группа «{MANAGER_GROUP}» настроена."))
