"""Rapport de ventes sur une période (GET /api/users/vendor/sales-report/)."""
from datetime import timedelta

from django.db.models import Avg, Count, DecimalField, ExpressionWrapper, F, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from .common import COMPLETED, PERIOD_DAYS, vendor_listings, vendor_orders


def build_sales_report(user, start_date=None, end_date=None):
    """start_date / end_date : chaînes AAAA-MM-JJ ; par défaut les 30 derniers jours."""
    if start_date and end_date:
        # Dates incluses : une commande passée le jour de fin compte aussi.
        orders = vendor_orders(user).filter(created_at__date__range=[start_date, end_date])
    else:
        end_dt = timezone.now()
        start_dt = end_dt - timedelta(days=PERIOD_DAYS)
        start_date, end_date = start_dt.isoformat(), end_dt.isoformat()
        orders = vendor_orders(user).filter(created_at__range=[start_dt, end_dt])
    completed = orders.filter(status__in=COMPLETED)

    return {
        'period': {'start': start_date, 'end': end_date},
        'summary': {
            'total_orders': orders.count(),
            'completed_orders': completed.count(),
            'total_revenue': completed.aggregate(total=Sum('total_price'))['total'] or 0,
            'average_order_value': completed.aggregate(avg=Avg('total_price'))['avg'] or 0,
        },
        'orders_by_status': list(orders.values('status').annotate(count=Count('id')).order_by('status')),
        'top_products': top_products(user, orders),
        'daily_breakdown': list(
            completed.annotate(date=TruncDate('created_at'))
            .values('date')
            .annotate(orders=Count('id'), revenue=Sum('total_price'))
            .order_by('date')
        ),
    }


def top_products(user, orders, limit=10):
    line_total = ExpressionWrapper(
        F('orderitem__price') * F('orderitem__quantity'), output_field=DecimalField(max_digits=12, decimal_places=2)
    )
    products = (
        vendor_listings(user)
        .filter(orderitem__order__in=orders)
        .annotate(units_sold=Sum('orderitem__quantity'), revenue=Sum(line_total))
        .order_by('-revenue')[:limit]
    )
    return [
        {
            'id': p.id,
            'title': p.title,
            'units_sold': p.units_sold,
            'revenue': float(p.revenue or 0),
            'price': float(p.price),
        }
        for p in products
    ]
