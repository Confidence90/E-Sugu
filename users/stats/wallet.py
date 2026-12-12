"""Portefeuille du vendeur : soldes et historique de ses paiements (payments.Transaction)."""
from django.db.models import Avg, Sum
from django.utils import timezone

from .common import ON_HOLD, PAID, PAID_OUT, vendor_payments
from .dashboard import wallet

# Libellé côté vendeur de chaque étape d'un paiement.
STAGE_OF_STATUS = {
    **{s: 'paid_out' for s in PAID_OUT},
    **{s: 'on_hold' for s in ON_HOLD},
    'refunded': 'refunded',
    'failed': 'failed',
    'canceled': 'failed',
}
STAGE_LABELS = {
    'paid_out': 'Versé',
    'on_hold': 'En séquestre',
    'pending': 'Paiement en attente',
    'refunded': 'Remboursé',
    'failed': 'Échoué',
}


def _money(value):
    return float(value or 0)


def _row(t):
    stage = STAGE_OF_STATUS.get(t.status, 'pending')
    return {
        'id': t.id,
        'created_at': t.created_at,
        'order_number': t.order.order_number if t.order_id else None,
        'listing': t.listing.title if t.listing_id else '',
        'quantity': t.quantity,
        'amount': _money(t.total_amount if t.total_amount is not None else t.amount),
        'commission': _money(t.commission),
        'net_amount': _money(t.net_amount),
        'status': t.status,
        'stage': stage,
        'stage_label': STAGE_LABELS[stage],
    }


def build_wallet(user, page=1, page_size=20):
    payments = vendor_payments(user).select_related('order', 'listing').order_by('-created_at')
    month_start = timezone.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    paid = payments.filter(status__in=PAID)
    rate = paid.aggregate(rate=Avg('commission_rate'))['rate']

    count = payments.count()
    total_pages = max(1, -(-count // page_size))
    page = min(max(1, page), total_pages)
    start = (page - 1) * page_size
    return {
        'summary': {
            **{k: _money(v) for k, v in wallet(user).items()},
            'commission_this_month': _money(
                paid.filter(created_at__gte=month_start).aggregate(total=Sum('commission'))['total']
            ),
            # commission_rate est stocké en fraction (0.05) : on renvoie un pourcentage.
            'commission_rate': round(float(rate) * 100, 2) if rate is not None else 5.0,
            'refunded': _money(payments.filter(status='refunded').aggregate(total=Sum('net_amount'))['total']),
            'currency': 'XOF',
        },
        'results': [_row(t) for t in payments[start:start + page_size]],
        'count': count,
        'page': page,
        'page_size': page_size,
        'total_pages': total_pages,
    }
