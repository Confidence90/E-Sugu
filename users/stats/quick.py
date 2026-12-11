"""Statistiques rapides du vendeur (GET /api/users/vendor/quick-stats/)."""
from django.db.models import Sum
from django.utils import timezone

from .common import COMPLETED, vendor_listings, vendor_orders, visitor_stats


def build_quick_stats(user):
    orders = vendor_orders(user)
    listings = vendor_listings(user)
    has_profile = hasattr(user, 'vendor_profile')

    return {
        'user_status': {
            'is_seller': user.is_seller,
            'has_vendor_profile': has_profile,
            'role': user.role,
            'shop_name': user.vendor_profile.shop_name if has_profile else None,
        },
        'orders': {
            'total': orders.count(),
            'pending': orders.filter(status='pending').count(),
            'confirmed': orders.filter(status='confirmed').count(),
            'completed': orders.filter(status__in=COMPLETED).count(),
            'cancelled': orders.filter(status='cancelled').count(),
        },
        'products': {
            'total': listings.count(),
            'active': listings.filter(status='active').count(),
            'out_of_stock': listings.filter(status='out_of_stock').count(),
            'draft': listings.filter(status='expired').count(),
        },
        'financial': {
            'total_revenue': float(orders.filter(status__in=COMPLETED).aggregate(total=Sum('total_price'))['total'] or 0),
            'currency': 'XOF',
        },
        'visitors': visitor_stats(listings.values_list('id', flat=True), timezone.now()),
    }
