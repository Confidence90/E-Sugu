"""Requêtes et calculs partagés par les différents rapports vendeur."""
from datetime import timedelta

from commandes.models import Order, OrderItem
from listings.models import Listing, ListingView

# Statuts considérés comme une vente réalisée (définis sur le modèle Order).
COMPLETED = Order.COMPLETED_STATUSES
PERIOD_DAYS = 30


def vendor_orders(user):
    """Commandes contenant au moins une annonce du vendeur.

    Une commande est reliée aux annonces via ses lignes (OrderItem) : on passe par
    une sous-requête pour ne pas dupliquer une commande qui contient plusieurs
    annonces du même vendeur (les sommes resteraient sinon faussées).
    """
    order_ids = OrderItem.objects.filter(listing__user=user).values('order_id')
    return Order.objects.filter(id__in=order_ids)


def vendor_listings(user):
    return Listing.objects.filter(user=user)


def percentage_change(current, previous):
    """Variation en % entre deux périodes (100 % si la période précédente est à zéro)."""
    if previous == 0:
        return 100 if current > 0 else 0
    return round(((current - previous) / previous) * 100, 2)


def empty_visitor_stats():
    return {
        'unique_visitors': {'current': 0, 'previous': 0, 'change': 0},
        'total_views': {'current': 0, 'previous': 0, 'change': 0},
        'views_today': 0,
        'avg_time_on_site': 0,
    }


def visitor_stats(listing_ids, today):
    """Vues et visiteurs uniques sur les 30 derniers jours, comparés aux 30 jours précédents."""
    current_start = today - timedelta(days=PERIOD_DAYS)
    previous_start = current_start - timedelta(days=PERIOD_DAYS)
    views = ListingView.objects.filter(listing_id__in=listing_ids)
    current_views = views.filter(viewed_at__gte=current_start)
    previous_views = views.filter(viewed_at__range=[previous_start, current_start])

    current_total = current_views.count()
    current_unique = current_views.values('ip_address').distinct().count()
    previous_total = previous_views.count()
    previous_unique = previous_views.values('ip_address').distinct().count()

    return {
        'unique_visitors': {
            'current': current_unique,
            'previous': previous_unique,
            'change': percentage_change(current_unique, previous_unique),
        },
        'total_views': {
            'current': current_total,
            'previous': previous_total,
            'change': percentage_change(current_total, previous_total),
        },
        'views_today': views.filter(viewed_at__date=today.date()).count(),
        'avg_time_on_site': 2.5,  # valeur fixe : pas encore de mesure réelle
    }
