"""Однократная подготовка базы, созданной до появления users.User.

До первого migrate с новой моделью выполните:
python manage.py migrate users 0001 --settings=config.legacy_auth_settings
Затем python manage.py migrate. Существующая таблица auth_user сохраняется.
Для новой базы достаточно обычного migrate.
"""

from . import settings

globals().update(
    {name: getattr(settings, name) for name in dir(settings) if name.isupper()}
)

AUTH_USER_MODEL = "auth.User"
