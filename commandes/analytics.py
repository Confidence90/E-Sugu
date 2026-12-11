"""Outils de calcul partagés par les vues de statistiques sur les commandes.

Une commande contient plusieurs lignes (OrderItem), chacune liée à une annonce et
donc à un vendeur : les classements par vendeur ou par produit se font sur les lignes.
"""
from django.db.models import Count, DecimalField, ExpressionWrapper, F, Sum

from .models import OrderItem

# Montant d'une ligne de commande
LINE_TOTAL = ExpressionWrapper(F('price') * F('quantity'), output_field=DecimalField(max_digits=12, decimal_places=2))


def items_of(orders):
    """Lignes de commande appartenant aux commandes données."""
    return OrderItem.objects.filter(order__in=orders)


def top_vendors(orders, fields=('listing__user__email',), limit=10):
    """Vendeurs classés par chiffre d'affaires sur les commandes données.

    Renvoie les champs demandés + order_count (commandes distinctes) et total_revenue.
    """
    return (
        items_of(orders)
        .exclude(listing__isnull=True)
        .values(*fields)
        .annotate(order_count=Count('order', distinct=True), total_revenue=Sum(LINE_TOTAL))
        .order_by('-total_revenue')[:limit]
    )


def top_products(orders, fields=('listing__id', 'listing__title'), limit=10):
    """Annonces classées par chiffre d'affaires : times_ordered, total_quantity, total_revenue."""
    return (
        items_of(orders)
        .exclude(listing__isnull=True)
        .values(*fields)
        .annotate(
            times_ordered=Count('order', distinct=True),
            total_quantity=Sum('quantity'),
            total_revenue=Sum(LINE_TOTAL),
        )
        .order_by('-total_revenue')[:limit]
    )
