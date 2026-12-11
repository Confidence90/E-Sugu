"""Analyses avancées pour l'administrateur (séries temporelles, géographie, produits, alertes)."""
from rest_framework import permissions
from rest_framework.response import Response
from ..models import Order
from .. import analytics
from listings.models import Listing
from rest_framework.decorators import api_view, permission_classes
from django.utils import timezone
from django.db import models
from datetime import timedelta
from users.models import User
from django.db.models import Count, Sum, Avg, Q
from django.db.models.functions import TruncMonth, TruncWeek, TruncDay


@api_view(['GET'])
@permission_classes([permissions.IsAdminUser])
def admin_time_series_stats(request):
    """Statistiques par période (jour, semaine, mois)"""

    
    # Paramètres
    period = request.GET.get('period', 'day')  # day, week, month
    days = int(request.GET.get('days', 30))
    
    # Sélectionner la fonction de troncation
    if period == 'week':
        trunc_func = TruncWeek
    elif period == 'month':
        trunc_func = TruncMonth
    else:
        trunc_func = TruncDay
    
    # Calculer la date de début
    end_date = timezone.now()
    start_date = end_date - timedelta(days=days)
    
    # Agréger par période
    time_series = Order.objects.filter(
        created_at__gte=start_date
    ).annotate(
        period=trunc_func('created_at')
    ).values('period').annotate(
        order_count=Count('id'),
        total_revenue=Sum('total_price'),
        avg_order_value=Avg('total_price'),
        unique_customers=Count('user', distinct=True)
    ).order_by('period')
    
    # Formater les données
    formatted_data = []
    for data in time_series:
        formatted_data.append({
            'period': data['period'].strftime('%Y-%m-%d'),
            'orders': data['order_count'],
            'revenue': float(data['total_revenue'] or 0),
            'avg_order_value': float(data['avg_order_value'] or 0),
            'unique_customers': data['unique_customers']
        })
    
    return Response({
        'period': period,
        'days': days,
        'start_date': start_date.strftime('%Y-%m-%d'),
        'end_date': end_date.strftime('%Y-%m-%d'),
        'data': formatted_data
    })


@api_view(['GET'])
@permission_classes([permissions.IsAdminUser])
def admin_performance_metrics(request):
    """Métriques de performance avancées"""
    
    orders = Order.objects.all()
    total_orders = orders.count()
    
    # Taux de conversion (si vous avez des données de vues)
    from listings.models import ListingView
    total_listing_views = ListingView.objects.count()
    conversion_rate = (total_orders / total_listing_views * 100) if total_listing_views > 0 else 0
    
    # Temps moyen de traitement
    completed_orders = orders.filter(status='delivered')
    avg_processing_time = None
    if completed_orders.exists():
        total_days = 0
        for order in completed_orders:
            if order.created_at and hasattr(order, 'delivered_at') and order.delivered_at:
                processing_days = (order.delivered_at - order.created_at).days
                total_days += processing_days
        avg_processing_time = total_days / completed_orders.count() if completed_orders.count() > 0 else 0
    
    # Valeur à vie du client (CLV) - estimation simple
    from django.db.models import Count, Avg
    customer_stats = Order.objects.values('user').annotate(
        order_count=Count('id'),
        total_spent=Sum('total_price')
    ).aggregate(
        avg_orders_per_customer=Avg('order_count'),
        avg_spent_per_customer=Avg('total_spent')
    )
    
    # Taux de répétition
    repeat_customers = User.objects.annotate(
        order_count=Count('orders')
    ).filter(order_count__gt=1).count()
    
    total_customers = User.objects.filter(orders__isnull=False).distinct().count()
    repeat_rate = (repeat_customers / total_customers * 100) if total_customers > 0 else 0
    
    return Response({
        'conversion_metrics': {
            'conversion_rate': round(conversion_rate, 2),
            'total_views': total_listing_views,
            'total_orders': total_orders,
        },
        'efficiency_metrics': {
            'avg_processing_time_days': round(avg_processing_time, 1) if avg_processing_time else None,
            'pending_orders': orders.filter(status='pending').count(),
            'processing_orders': orders.filter(status__in=['confirmed', 'ready_to_ship']).count(),
        },
        'customer_metrics': {
            'total_customers': total_customers,
            'repeat_customers': repeat_customers,
            'repeat_rate': round(repeat_rate, 2),
            'avg_orders_per_customer': round(customer_stats['avg_orders_per_customer'] or 0, 1),
            'avg_customer_lifetime_value': round(customer_stats['avg_spent_per_customer'] or 0, 2),
        }
    })


@api_view(['GET'])
@permission_classes([permissions.IsAdminUser])
def admin_geographic_analysis(request):
    """Analyse des commandes par région/pays"""
    
    # Commandes par pays
    orders_by_country = Order.objects.exclude(
        shipping_country__isnull=True
    ).exclude(
        shipping_country=''
    ).values('shipping_country').annotate(
        order_count=Count('id'),
        total_revenue=Sum('total_price'),
        avg_order_value=Avg('total_price')
    ).order_by('-total_revenue')
    
    # Top villes (si vous avez les données)
    from users.models import User
    customers_by_location = User.objects.filter(
        orders__isnull=False,
        location__isnull=False
    ).exclude(location='').values('location').annotate(
        customer_count=Count('id', distinct=True),
        order_count=Count('orders'),
        total_spent=Sum('orders__total_price')
    ).order_by('-total_spent')[:10]
    
    return Response({
        'by_country': [
            {
                'country': item['shipping_country'],
                'orders': item['order_count'],
                'revenue': float(item['total_revenue'] or 0),
                'avg_order_value': float(item['avg_order_value'] or 0)
            }
            for item in orders_by_country
        ],
        'by_location': [
            {
                'location': item['location'],
                'customers': item['customer_count'],
                'orders': item['order_count'],
                'total_spent': float(item['total_spent'] or 0)
            }
            for item in customers_by_location
        ]
    })


@api_view(['GET'])
@permission_classes([permissions.IsAdminUser])
def admin_product_analysis(request):
    """Analyse détaillée des produits"""
    
    from listings.models import Listing
    
    # Produits les plus vendus avec plus de détails
    items = analytics.items_of(Order.objects.all())
    top_products = items.values(
        'listing__id',
        'listing__title',
        'listing__category__name',
        'listing__price',
        'listing__user__email'
    ).annotate(
        total_quantity=Sum('quantity'),
        total_orders=Count('order', distinct=True),
        total_revenue=Sum(analytics.LINE_TOTAL),
        unique_customers=Count('order__user', distinct=True)
    ).order_by('-total_revenue')[:20]
    
    # Analyse des catégories
    category_analysis = items.values(
        'listing__category__name'
    ).annotate(
        product_count=Count('listing__id', distinct=True),
        order_count=Count('order', distinct=True),
        total_quantity=Sum('quantity'),
        total_revenue=Sum(analytics.LINE_TOTAL),
        avg_order_value=Avg(analytics.LINE_TOTAL)
    ).order_by('-total_revenue')
    
    # ✅ CORRECTION : Utilisez les champs qui existent réellement
    # Taux d'épuisement des stocks - Utilisez 'quantity' et 'quantity_sold' au lieu de 'available_quantity'
    out_of_stock_products = Listing.objects.filter(
        status='out_of_stock'
    ).count()
    
    # Calculer les produits avec stock faible (moins de 20% du stock initial)
    # Nous devons le faire manuellement car pas de champ available_quantity
    all_listings = Listing.objects.all()
    low_stock_count = 0
    for listing in all_listings:
        # Calculer la quantité disponible
        available = listing.quantity - listing.quantity_sold if hasattr(listing, 'quantity') and hasattr(listing, 'quantity_sold') else 0
        
        # Si moins de 20% du stock initial reste
        if listing.quantity > 0 and available <= (listing.quantity * 0.2):
            low_stock_count += 1
    
    # Alternative plus simple : utiliser la logique existante du modèle
    low_stock_products = Listing.objects.filter(
        quantity__gt=0  # Si vous avez un stock
    ).annotate(
        remaining=models.F('quantity') - models.F('quantity_sold')
    ).filter(
        remaining__lte=3,
        remaining__gt=0
    ).count()
    
    # Calculer le pourcentage de santé des stocks
    total_products = Listing.objects.count()
    if total_products > 0:
        # Produits avec stock suffisant (plus de 3 unités restantes)
        healthy_stock_count = Listing.objects.annotate(
            remaining=models.F('quantity') - models.F('quantity_sold')
        ).filter(
            remaining__gt=3
        ).count()
        stock_health_percentage = round((healthy_stock_count / total_products) * 100, 2)
    else:
        stock_health_percentage = 0
    
    return Response({
        'top_products': [
            {
                'id': item['listing__id'],
                'title': item['listing__title'],
                'category': item['listing__category__name'],
                'price': float(item['listing__price'] or 0),
                'seller': item['listing__user__email'],
                'total_quantity_sold': item['total_quantity'],
                'total_orders': item['total_orders'],
                'total_revenue': float(item['total_revenue'] or 0),
                'unique_customers': item['unique_customers'],
                'conversion_rate': round((item['total_orders'] / item['unique_customers'] * 100), 2) if item['unique_customers'] > 0 else 0
            }
            for item in top_products
        ],
        'category_analysis': [
            {
                'category': item['listing__category__name'],
                'products': item['product_count'],
                'orders': item['order_count'],
                'quantity_sold': item['total_quantity'],
                'revenue': float(item['total_revenue'] or 0),
                'avg_order_value': float(item['avg_order_value'] or 0),
                'market_share': round((item['total_revenue'] or 0) / sum(cat['total_revenue'] or 0 for cat in category_analysis) * 100, 2) if sum(cat['total_revenue'] or 0 for cat in category_analysis) > 0 else 0
            }
            for item in category_analysis
        ],
        'inventory_health': {
            'out_of_stock': out_of_stock_products,
            'low_stock': low_stock_count,
            'total_products': total_products,
            'stock_health_percentage': stock_health_percentage,
            'using_fields': {
                'quantity_field': 'quantity' if hasattr(Listing(), 'quantity') else 'N/A',
                'quantity_sold_field': 'quantity_sold' if hasattr(Listing(), 'quantity_sold') else 'N/A',
                'available_calculation': 'quantity - quantity_sold'
            }
        }
    })


@api_view(['GET'])
@permission_classes([permissions.IsAdminUser])
def admin_alerts(request):
    """Alertes importantes pour l'admin"""
    
    from datetime import datetime, timedelta
    
    alerts = []
    
    # Commandes en attente depuis longtemps
    long_pending_orders = Order.objects.filter(
        status='pending',
        created_at__lte=timezone.now() - timedelta(hours=24)
    ).count()
    
    if long_pending_orders > 0:
        alerts.append({
            'type': 'warning',
            'title': 'Commandes en attente',
            'message': f'{long_pending_orders} commande(s) en attente depuis plus de 24h',
            'priority': 'high',
            'action_url': '/admin/commandes/order/?status=pending'
        })
    
    # Stocks épuisés
    from listings.models import Listing
    out_of_stock = Listing.objects.filter(status='out_of_stock').count()
    
    if out_of_stock > 0:
        alerts.append({
            'type': 'danger',
            'title': 'Stocks épuisés',
            'message': f'{out_of_stock} produit(s) épuisé(s)',
            'priority': 'medium',
            'action_url': '/admin/listings/listing/?status=out_of_stock'
        })
    
    # Avis négatifs récents
    from reviews.models import Review
    recent_negative_reviews = Review.objects.filter(
        rating__lte=2,
        created_at__gte=timezone.now() - timedelta(days=7)
    ).count()
    
    if recent_negative_reviews > 0:
        alerts.append({
            'type': 'danger',
            'title': 'Avis négatifs',
            'message': f'{recent_negative_reviews} avis négatif(s) cette semaine',
            'priority': 'high',
            'action_url': '/admin/reviews/review/?rating__lte=2'
        })
    
    # Vendeurs inactifs
    from django.db.models import Count
    inactive_vendors = User.objects.filter(
        role='seller',
        listings__isnull=False
    ).annotate(
        recent_orders=Count('listings__orderitem__order', distinct=True, filter=Q(listings__orderitem__order__created_at__gte=timezone.now() - timedelta(days=30)))
    ).filter(recent_orders=0).count()
    
    if inactive_vendors > 0:
        alerts.append({
            'type': 'info',
            'title': 'Vendeurs inactifs',
            'message': f'{inactive_vendors} vendeur(s) sans vente depuis 30 jours',
            'priority': 'low',
            'action_url': '/admin/users/user/?role=seller'
        })
    
    return Response({
        'alerts': alerts,
        'total_alerts': len(alerts),
        'high_priority_alerts': len([a for a in alerts if a['priority'] == 'high']),
        'last_updated': timezone.now().isoformat()
    })


@api_view(['GET'])
@permission_classes([permissions.IsAdminUser])
def admin_comprehensive_dashboard(request):
    """Dashboard complet avec toutes les métriques"""
    
    # Appeler toutes les fonctions et combiner les résultats
    from commandes.views import (
        admin_time_series_stats,
        admin_performance_metrics,
        admin_geographic_analysis,
        admin_product_analysis,
        admin_alerts
    )
    
    # Simuler des appels (en production, vous extrairiez la logique)
    response = {
        'summary': {
            'total_orders': Order.objects.count(),
            'total_revenue': float(Order.objects.aggregate(total=Sum('total_price'))['total'] or 0),
            'total_customers': User.objects.filter(orders__isnull=False).distinct().count(),
            'total_sellers': User.objects.filter(role='seller').count(),
            'avg_order_value': float(Order.objects.aggregate(avg=Avg('total_price'))['avg'] or 0),
        },
        'time_period': {
            'today': timezone.now().strftime('%Y-%m-%d'),
            'last_30_days': (timezone.now() - timedelta(days=30)).strftime('%Y-%m-%d')
        },
        'modules': {
            'sales_overview': True,
            'customer_analytics': True,
            'product_analysis': True,
            'geographic_insights': True,
            'alerts': True,
            'performance_metrics': True
        }
    }
    
    return Response(response)
