"""Notifications du vendeur et alertes de rupture de stock."""
from rest_framework.decorators import api_view, permission_classes
from listings.models import Listing
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from ..models import *
from ..serializers import *
import logging
from .admin_dashboard import format_relative_time
logger = logging.getLogger(__name__)


# users/views.py - CORRECTION de vendor_notifications
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def vendor_notifications(request):
    """Récupérer les notifications spécifiques au vendeur"""
    user = request.user
    
    # Vérifier si c'est un vendeur
    if not (user.is_seller or hasattr(user, 'vendor_profile')):
        return Response(
            {'error': 'Accès réservé aux vendeurs'},
            status=status.HTTP_403_FORBIDDEN
        )
    
    # Récupérer les notifications
    from notifications.models import Notification
    notifications = Notification.objects.filter(user=user).order_by('-created_at')
    
    # Pagination
    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 50))
    start_index = (page - 1) * page_size
    end_index = start_index + page_size
    
    paginated_notifications = notifications[start_index:end_index]
    
    # Serializer personnalisé pour les notifications vendeur
    notifications_data = []
    for notif in paginated_notifications:
        notifications_data.append({
            'id': notif.id,
            'type': notif.type,
            'content': notif.content,
            'is_read': notif.is_read,
            'created_at': notif.created_at,
            'time_ago': format_relative_time(notif.created_at)
        })
    
    # Statistiques
    unread_count = Notification.objects.filter(user=user, is_read=False).count()
    out_of_stock_count = Notification.objects.filter(
        user=user,
        type='listing',
        content__icontains='épuisé'
    ).count()
    
    # 🔥 CORRECTION: Retourner un format plus standard
    return Response({
        'count': notifications.count(),
        'next': None if end_index >= notifications.count() else page + 1,
        'previous': None if page <= 1 else page - 1,
        'results': notifications_data,
        'stats': {
            'total': notifications.count(),
            'unread': unread_count,
            'out_of_stock_alerts': out_of_stock_count
        }
    })


# users/views.py

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def mark_all_notifications_read(request):
    """Marquer toutes les notifications comme lues"""
    from notifications.models import Notification
    
    updated = Notification.objects.filter(
        user=request.user,
        is_read=False
    ).update(is_read=True)
    
    return Response({
        'message': f'{updated} notification(s) marquée(s) comme lue(s)',
        'count': updated
    })   


# users/views.py

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def out_of_stock_alerts(request):
    """Récupérer uniquement les alertes d'épuisement de stock"""
    user = request.user
    
    if not (user.is_seller or hasattr(user, 'vendor_profile')):
        return Response(
            {'error': 'Accès réservé aux vendeurs'},
            status=status.HTTP_403_FORBIDDEN
        )
    
    from notifications.models import Notification
    from listings.models import Listing
    
    # Récupérer les alertes d'épuisement
    out_of_stock_alerts = Notification.objects.filter(
        user=user,
        type='listing',
        content__icontains='épuisé'
    ).order_by('-created_at')
    
    # Récupérer les produits épuisés actuels
    out_of_stock_products = Listing.objects.filter(
        user=user,
        status='out_of_stock'
    ).select_related('category')
    
    alerts_data = []
    for alert in out_of_stock_alerts:
        alerts_data.append({
            'id': alert.id,
            'content': alert.content,
            'is_read': alert.is_read,
            'created_at': alert.created_at,
            'time_ago': format_relative_time(alert.created_at)
        })
    
    products_data = []
    for product in out_of_stock_products:
        products_data.append({
            'id': product.id,
            'title': product.title,
            'category': product.category.name if product.category else 'Non catégorisé',
            'price': float(product.price),
            'available_quantity': product.available_quantity,
            'status': product.status,
            'last_viewed': product.last_viewed
        })
    
    return Response({
        'alerts': alerts_data,
        'out_of_stock_products': products_data,
        'total_alerts': len(alerts_data),
        'total_out_of_stock': len(products_data)
    })
