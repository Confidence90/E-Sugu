"""Vues de l'application notifications, regroupées par domaine.

Chaque sous-module contient un groupe cohérent de vues ; ce fichier les
ré-exporte pour que `from .views import ...` (urls.py) continue de fonctionner.
"""
from .user import (  # noqa: F401
    NotificationView,
    NotificationDetailView,
)
from .admin import (  # noqa: F401
    AdminNotificationPagination,
    AdminNotificationView,
    AdminNotificationDetailView,
    AdminNotificationBulkView,
    AdminSendNotificationView,
    AdminNotificationStatsView,
)

__all__ = [
    'NotificationView',
    'NotificationDetailView',
    'AdminNotificationPagination',
    'AdminNotificationView',
    'AdminNotificationDetailView',
    'AdminNotificationBulkView',
    'AdminSendNotificationView',
    'AdminNotificationStatsView',
]
