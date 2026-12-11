"""Tableau de bord complet du vendeur (GET /api/users/vendor/stats/)."""
import logging
from datetime import timedelta

from django.db.models import Avg, Count, DecimalField, ExpressionWrapper, F, Q, Sum
from django.utils import timezone

from listings.models import ListingView
from reviews.models import Review
from reviews.serializers import ReviewSerializer
from transactions.models import Revenue, Transaction

from .common import (
    COMPLETED,
    PERIOD_DAYS,
    empty_visitor_stats,
    percentage_change,
    vendor_listings,
    vendor_orders,
    visitor_stats,
)

logger = logging.getLogger(__name__)

# Chiffre d'affaires d'une ligne de commande
LINE_TOTAL = ExpressionWrapper(
    F('orderitem__price') * F('orderitem__quantity'), output_field=DecimalField(max_digits=12, decimal_places=2)
)


def build_vendor_dashboard(user):
    today = timezone.now()
    current_start = today - timedelta(days=PERIOD_DAYS)
    previous_start = current_start - timedelta(days=PERIOD_DAYS)

    orders = vendor_orders(user)
    completed = orders.filter(status__in=COMPLETED)
    current = completed.filter(created_at__gte=current_start)
    previous = completed.filter(created_at__range=[previous_start, current_start])
    listings = vendor_listings(user)
    reviews = Review.objects.filter(reviewed=user)

    current_revenue = current.aggregate(total=Sum('total_price'))['total'] or 0
    previous_revenue = previous.aggregate(total=Sum('total_price'))['total'] or 0
    current_sales, previous_sales = current.count(), previous.count()
    average_rating = reviews.aggregate(avg=Avg('rating'))['avg'] or 0

    logger.info(
        "Stats vendeur %s : %s annonces, %s vues",
        user.email,
        listings.count(),
        ListingView.objects.filter(listing__user=user).count(),
    )

    return {
        'overview': {
            'revenue': {
                'current': current_revenue,
                'previous': previous_revenue,
                'change': percentage_change(current_revenue, previous_revenue),
                'currency': 'XOF',
            },
            'sales_count': {
                'current': current_sales,
                'previous': previous_sales,
                'change': percentage_change(current_sales, previous_sales),
            },
        },
        'products': product_counts(listings),
        'orders': order_counts(orders),
        'reviews': {
            'total': reviews.count(),
            'average_rating': average_rating,
            'rating_distribution': rating_distribution(reviews),
            'recent_reviews': ReviewSerializer(reviews.order_by('-created_at')[:5], many=True).data,
        },
        'performance': {
            'conversion_rate': conversion_rate(listings, orders),
            'average_delivery_time': average_delivery_days(orders),
            'customer_satisfaction': average_rating,
        },
        'wallet': wallet(user, orders),
        'charts': {
            'revenue_trend': daily_trend(completed, PERIOD_DAYS, today, revenue=True),
            'sales_trend': daily_trend(completed, PERIOD_DAYS, today, revenue=False),
            'top_products': top_products(listings),
        },
        'visitors': dashboard_visitors(listings, today),
        'popular_listings': popular_listings(listings),
        'category_analytics': category_stats(listings),
        'last_updated': today,
    }


def product_counts(listings):
    return {
        'total': listings.count(),
        'active': listings.filter(status='active').count(),
        'out_of_stock': listings.filter(status='out_of_stock').count(),
        'sold_out': listings.filter(Q(quantity_sold__gte=F('quantity')) | Q(quantity=0)).count(),
        'draft': listings.filter(status='expired').count(),
    }


def order_counts(orders):
    counts = {'total': orders.count()}
    for status in ('pending', 'confirmed', 'shipped', 'delivered', 'cancelled'):
        counts[status] = orders.filter(status=status).count()
    # Compatibilité avec l'ancien format de réponse
    counts['completed'] = orders.filter(status__in=COMPLETED).count()
    return counts


def rating_distribution(reviews):
    distribution = {5: 0, 4: 0, 3: 0, 2: 0, 1: 0}
    for row in reviews.values('rating').annotate(n=Count('id')):
        if row['rating'] in distribution:
            distribution[row['rating']] = row['n']
    return distribution


def conversion_rate(listings, orders):
    """Estimation : commandes / annonces (pas de suivi des vues par commande)."""
    total_listings = listings.count()
    if total_listings == 0:
        return 0
    return round((orders.count() / total_listings) * 100, 2)


def average_delivery_days(orders):
    delivered = orders.filter(delivered_at__isnull=False)
    days = [(o.delivered_at - o.created_at).days for o in delivered.only('created_at', 'delivered_at')]
    return round(sum(days) / len(days), 1) if days else 0


def wallet(user, orders):
    transactions = Transaction.objects.filter(order__in=orders)
    return {
        'available_balance': transactions.filter(status='success').aggregate(total=Sum('net_amount'))['total'] or 0,
        'pending_payouts': orders.filter(status__in=COMPLETED)
        .exclude(transaction__status='success')
        .aggregate(total=Sum('total_price'))['total']
        or 0,
        'total_earnings': Revenue.objects.filter(seller=user).aggregate(total=Sum('amount'))['total'] or 0,
        'commission_paid': transactions.aggregate(total=Sum('commission'))['total'] or 0,
    }


def daily_trend(completed_orders, days, today, revenue):
    """Une valeur par jour sur `days` jours : chiffre d'affaires ou nombre de ventes."""
    start = today - timedelta(days=days)
    points = []
    for i in range(days):
        day = start + timedelta(days=i)
        day_orders = completed_orders.filter(created_at__range=[day, day + timedelta(days=1)])
        if revenue:
            value = float(day_orders.aggregate(total=Sum('total_price'))['total'] or 0)
            points.append({'date': day.strftime('%Y-%m-%d'), 'revenue': value})
        else:
            points.append({'date': day.strftime('%Y-%m-%d'), 'sales': day_orders.count()})
    return points


def top_products(listings, limit=5):
    products = listings.annotate(total_orders=Count('orderitem')).order_by('-total_orders')[:limit]
    return [
        {
            'id': p.id,
            'title': p.title,
            'price': float(p.price),
            'total_orders': p.total_orders,
            'available_quantity': p.available_quantity,
        }
        for p in products
    ]


def dashboard_visitors(listings, today):
    listing_ids = list(listings.values_list('id', flat=True))
    if not listing_ids:
        return empty_visitor_stats()
    try:
        return visitor_stats(listing_ids, today)
    except Exception as e:  # noqa: BLE001 - le tableau de bord doit rester affichable
        logger.error("Erreur stats visiteurs: %s", e)
        return empty_visitor_stats()


def popular_listings(listings, limit=5):
    popular = listings.annotate(
        total_views=Count('views', distinct=True),
        unique_visitors_count=Count('views__ip_address', distinct=True),
        completed_orders=Count('orderitem', filter=Q(orderitem__order__status__in=COMPLETED), distinct=True),
    ).order_by('-total_views')[:limit]
    return [
        {
            'id': listing.id,
            'title': listing.title,
            'price': float(listing.price),
            'total_views': listing.total_views,
            'unique_visitors': listing.unique_visitors_count,
            'conversion_rate': (
                round((listing.completed_orders / listing.views_count) * 100, 2) if listing.views_count > 0 else 0
            ),
            'status': listing.status,
        }
        for listing in popular
    ]


def category_stats(listings):
    """Ventes et vues regroupées par catégorie (calcul par annonce puis regroupement,
    pour éviter les doubles comptes dus aux jointures)."""
    sold = Q(orderitem__order__status__in=COMPLETED)
    per_listing = listings.annotate(
        sales=Count('orderitem', filter=sold),
        revenue=Sum(LINE_TOTAL, filter=sold),
    ).values('category__name', 'category__id', 'sales', 'revenue', 'views_count', 'unique_visitors')

    categories = {}
    for row in per_listing:
        cat = categories.setdefault(
            row['category__id'],
            {
                'category__name': row['category__name'],
                'category__id': row['category__id'],
                'total_sales': 0,
                'total_revenue': 0,
                'total_listings': 0,
                'listings_with_views': 0,
                'unique_visitors': 0,
            },
        )
        cat['total_sales'] += row['sales']
        cat['total_revenue'] += row['revenue'] or 0
        cat['total_listings'] += 1
        cat['listings_with_views'] += 1 if row['views_count'] > 0 else 0
        cat['unique_visitors'] += row['unique_visitors'] or 0

    rows = list(categories.values())
    top_selling = sorted((c for c in rows if c['total_sales'] > 0), key=lambda c: -c['total_sales'])[:10]
    most_viewed = [
        {
            'category__name': c['category__name'],
            'category__id': c['category__id'],
            'total_listings': c['total_listings'],
            'listings_with_views': c['listings_with_views'],
            'total_orders': c['total_sales'],
        }
        for c in sorted(rows, key=lambda c: -c['listings_with_views'])[:10]
    ]
    return {'top_selling_categories': top_selling, 'most_viewed_categories': most_viewed}
