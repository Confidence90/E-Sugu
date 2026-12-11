"""Tableau de bord administrateur : statistiques globales, commandes récentes, meilleurs vendeurs."""
from rest_framework.decorators import api_view, permission_classes
from django.utils import timezone
from rest_framework.permissions import IsAdminUser
from datetime import timedelta
from commandes.models import Order
from listings.models import Listing
from payments.models import Transaction
from commandes import analytics
from django.db.models import Sum, Count, Avg
from rest_framework.response import Response
from rest_framework import status
from ..models import *
from ..serializers import *
import logging
logger = logging.getLogger(__name__)


# users/views.py - AJOUTEZ CES VUES MANQUANTES

@api_view(['GET'])
@permission_classes([IsAdminUser])
def admin_dashboard_stats(request):
    """Statistiques complètes pour le dashboard admin"""
    from django.utils import timezone
    from datetime import timedelta
    from listings.models import Listing
    from commandes.models import Order
    
    today = timezone.now()
    last_30_days = today - timedelta(days=30)
    
    # Utilisateurs
    total_users = User.objects.count()
    active_users = User.objects.filter(is_active=True).count()
    sellers_count = User.objects.filter(role='seller', is_active=True).count()
    new_users_today = User.objects.filter(created_at__date=today.date()).count()
    
    # Produits
    products_count = Listing.objects.filter(status='active').count()
    
    # Commandes et revenus
    recent_orders_count = Order.objects.filter(created_at__gte=last_30_days).count()
    # Paiements aboutis (payments.Transaction, créés par le paiement Stripe).
    total_revenue = Transaction.objects.filter(
        status__in=Order.PAID_TRANSACTION_STATUSES,
        created_at__gte=last_30_days
    ).aggregate(total=Sum('total_amount'))['total'] or 0
    
    # Distribution par rôle
    role_distribution = {
        'buyer': User.objects.filter(role='buyer').count(),
        'seller': User.objects.filter(role='seller').count(),
        'admin': User.objects.filter(role='admin').count(),
    }
    
    stats = {
        'total_users': total_users,
        'active_users': active_users,
        'sellers_count': sellers_count,
        'new_users_today': new_users_today,
        'products_count': products_count,
        'recent_orders_count': recent_orders_count,
        'total_revenue': float(total_revenue),
        'role_distribution': role_distribution,
    }
    
    return Response(stats)


# users/views.py - AJOUTEZ CETTE VUE
@api_view(['GET'])
@permission_classes([IsAdminUser])
def admin_recent_orders(request):
    """Commandes récentes pour le dashboard admin"""
    try:
        from commandes.models import Order
        from commandes.serializers import OrderSerializer
        
        # Récupérer les 10 dernières commandes
        recent_orders = Order.objects.select_related('user').prefetch_related(
            'items__listing'
        ).order_by('-created_at')[:10]
        
        # Transformer les données pour le frontend
        orders_data = []
        for order in recent_orders:
            listing = order.first_listing()
            customer_name = "Client sans nom"
            if order.user.get_full_name():
                customer_name = order.user.get_full_name()
            elif order.user.first_name:
                customer_name = order.user.first_name
            else:
                customer_name = order.user.email.split('@')[0]
            
            orders_data.append({
                'id': f"#{order.id}",
                'customer': customer_name,
                'product': listing.title if listing else "Produit supprimé",
                'amount': f"€{order.total_price:.2f}",
                'status': order.get_status_display(),
                'date': format_relative_time(order.created_at)
            })
        
        return Response(orders_data)
        
    except Exception as e:
        logger.error(f"❌ Erreur dans admin_recent_orders: {str(e)}")
        return Response(
            {'error': 'Erreur lors du chargement des commandes récentes'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


# users/views.py - CORRECTION de admin_top_vendors
@api_view(['GET'])
@permission_classes([IsAdminUser])
def admin_top_vendors(request):
    """Top vendeurs pour le dashboard - VERSION CORRIGÉE"""
    try:
        from django.db.models import Count, Sum, Avg
        from reviews.models import Review
        
        # Ventes par vendeur, calculées sur les lignes de commande (OrderItem).
        sales = {
            row['listing__user']: row
            for row in analytics.top_vendors(Order.objects.all(), fields=('listing__user',), limit=None)
        }
        vendors = User.objects.filter(
            id__in=sales.keys(), role='seller', is_active=True
        ).annotate(avg_rating=Avg('received_reviews__rating'))
        for vendor in vendors:
            vendor.total_orders = sales[vendor.id]['order_count']
            vendor.total_sales = sales[vendor.id]['total_revenue']
        top_vendors = sorted(vendors, key=lambda v: v.total_sales or 0, reverse=True)[:5]
        
        vendors_data = []
        for vendor in top_vendors:
            vendor_name = "Vendeur sans nom"
            
            # CORRECTION: Gestion sécurisée du nom
            if hasattr(vendor, 'vendor_profile') and vendor.vendor_profile:
                vendor_name = vendor.vendor_profile.shop_name
            elif vendor.get_full_name():
                vendor_name = vendor.get_full_name()
            else:
                vendor_name = vendor.email.split('@')[0]
            
            vendors_data.append({
                'name': vendor_name,
                'sales': float(vendor.total_sales or 0),
                'orders': vendor.total_orders or 0,
                'rating': round(vendor.avg_rating or 4.5, 1)
            })
        
        return Response(vendors_data)
        
    except Exception as e:
        logger.error(f"❌ Erreur dans admin_top_vendors: {str(e)}")
        return Response(
            {'error': 'Erreur lors du chargement des top vendeurs'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


def format_relative_time(date):
    """Formater la date en temps relatif"""
    from django.utils import timezone
    from django.utils.timesince import timesince
    
    now = timezone.now()
    if date.date() == now.date():
        return f"Il y a {timesince(date, now).split(',')[0]}"
    return date.strftime('%d/%m/%Y')


def get_vendor_display_name(vendor):
    """Get the best display name for a vendor"""
    if hasattr(vendor, 'vendor_profile') and vendor.vendor_profile.shop_name:
        return vendor.vendor_profile.shop_name
    elif vendor.get_full_name():
        return vendor.get_full_name()
    else:
        return vendor.email.split('@')[0]  # Use username part of email
