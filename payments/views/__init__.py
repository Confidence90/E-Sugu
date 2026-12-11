"""Vues de l'application payments, regroupées par domaine.

Chaque sous-module contient un groupe cohérent de vues ; ce fichier les
ré-exporte pour que `from .views import ...` (urls.py) continue de fonctionner.
"""
from .transactions import (  # noqa: F401
    TransactionView,
    TransactionDetailView,
    RefundView,
    PaymentSummaryView,
)
from .confirmation import (  # noqa: F401
    PaymentConfirmationView,
    VerifyCartClearedView,
    ClearCartAfterPaymentView,
    PaymentCleanupView,
)

__all__ = [
    'TransactionView',
    'TransactionDetailView',
    'RefundView',
    'PaymentSummaryView',
    'PaymentConfirmationView',
    'VerifyCartClearedView',
    'ClearCartAfterPaymentView',
    'PaymentCleanupView',
]
