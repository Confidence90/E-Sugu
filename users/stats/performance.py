"""Indicateurs de performance détaillés (GET /api/users/vendor/performance/)."""
from datetime import timedelta

from django.db.models import Avg, Count, Sum
from django.utils import timezone

from reviews.models import Review
from transactions.models import Transaction

from .common import COMPLETED, vendor_listings, vendor_orders


def comparison_periods(today):
    """Début de chaque période comparée."""
    month_start = today.replace(day=1)
    quarter_start = today.replace(month=((today.month - 1) // 3) * 3 + 1, day=1)
    return {
        'current_month': month_start,
        'last_month': (month_start - timedelta(days=1)).replace(day=1),
        'current_quarter': quarter_start,
        'last_quarter': (quarter_start - timedelta(days=1)).replace(day=1),
    }


def period_end(name, start, today):
    # Les périodes "current_*" vont jusqu'à aujourd'hui ; les autres couvrent ~1 mois.
    return today if name.startswith('current') else start + timedelta(days=32)


def build_performance_report(user, today=None):
    today = today or timezone.now()
    periods = comparison_periods(today)
    orders = vendor_orders(user)
    return {
        'sales_performance': sales_performance(orders, periods, today),
        'product_performance': product_performance(user),
        'customer_metrics': customer_metrics(user, orders),
        'financial_metrics': financial_metrics(orders, periods, today),
    }


def sales_performance(orders, periods, today):
    data = {}
    for name, start in periods.items():
        period_orders = orders.filter(created_at__range=[start, period_end(name, start, today)], status__in=COMPLETED)
        data[name] = {
            'total_orders': period_orders.count(),
            'total_revenue': period_orders.aggregate(total=Sum('total_price'))['total'] or 0,
            'average_order_value': period_orders.aggregate(avg=Avg('total_price'))['avg'] or 0,
            'unique_customers': period_orders.values('user').distinct().count(),
        }
    return data


def product_performance(user):
    products = vendor_listings(user)
    total_views = products.aggregate(total=Sum('views_count'))['total'] or 0
    total_order_lines = products.aggregate(n=Count('orderitem'))['n']

    with_sales = products.filter(quantity_sold__gt=0)
    count = products.count()
    avg_inventory = (products.aggregate(total=Sum('quantity'))['total'] or 0) / count if count else 0
    total_sold = with_sales.aggregate(total=Sum('quantity_sold'))['total'] or 0

    return {
        'total_products': count,
        'products_with_sales': products.filter(orderitem__isnull=False).distinct().count(),
        'conversion_rate': round((total_order_lines / total_views) * 100, 2) if total_views > 0 else 0,
        'inventory_turnover': round(total_sold / avg_inventory, 2) if with_sales.exists() and avg_inventory > 0 else 0,
    }


def customer_metrics(user, orders):
    reviews = Review.objects.filter(listing__user=user)
    total_reviews = reviews.count()
    replied = reviews.exclude(seller_reply__isnull=True).exclude(seller_reply='').count()
    negative = reviews.filter(rating__lte=2).count()
    repeat_customers = (
        orders.filter(status__in=COMPLETED).values('user').annotate(n=Count('id')).filter(n__gt=1).count()
    )
    return {
        'repeat_customers': repeat_customers,
        'customer_satisfaction': reviews.aggregate(avg=Avg('rating'))['avg'] or 0,
        'response_rate': round(replied / total_reviews * 100, 2) if total_reviews else 0,
        'negative_feedback_rate': round(negative / total_reviews * 100, 2) if total_reviews else 0,
    }


def financial_metrics(orders, periods, today):
    data = {}
    for name, start in periods.items():
        totals = Transaction.objects.filter(
            order__in=orders, created_at__range=[start, period_end(name, start, today)], status='success'
        ).aggregate(gross=Sum('amount'), net=Sum('net_amount'), commission=Sum('commission'))
        gross, net = totals['gross'] or 0, totals['net'] or 0
        data[name] = {
            'gross_revenue': gross,
            'net_revenue': net,
            'commission_paid': totals['commission'] or 0,
            'profit_margin': round((net / gross) * 100, 2) if gross > 0 else 0,
        }
    return data
