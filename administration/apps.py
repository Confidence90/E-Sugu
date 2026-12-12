# administration/apps.py
from django.apps import AppConfig


class AdministrationConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'administration'

    def ready(self):
        from . import security  # noqa: F401  (branche les signaux d'authentification)
