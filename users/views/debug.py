"""Endpoints de debug et de test (à ne pas exposer en production)."""
from rest_framework.decorators import api_view, permission_classes
from django.utils import timezone
from rest_framework.permissions import IsAdminUser
from datetime import timedelta
from listings.models import Listing
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from ..models import *
from ..serializers import *
import logging
logger = logging.getLogger(__name__)


# users/views.py - Vérification des données utilisateur

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def debug_user_info(request):
    """Debug: Afficher les informations de l'utilisateur"""
    user = request.user
    
    user_data = {
        'id': user.id,
        'email': user.email,
        'username': user.username,
        'first_name': user.first_name,
        'last_name': user.last_name,
        'full_name': user.full_name,
        'phone': user.phone,
        'has_full_name_method': hasattr(user, 'get_full_name'),
        'has_full_name_field': hasattr(user, 'full_name'),
    }
    
    # Tester get_full_name si elle existe
    if hasattr(user, 'get_full_name') and callable(user.get_full_name):
        try:
            user_data['get_full_name_result'] = user.get_full_name()
        except Exception as e:
            user_data['get_full_name_error'] = str(e)
    
    return Response(user_data)


# Dans users/views.py - AJOUTEZ cette méthode

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def debug_visitor_stats(request):
    """Endpoint de débogage pour les statistiques visiteurs"""
    user = request.user
    
    from listings.models import ListingView, Listing
    from django.utils import timezone
    from datetime import timedelta
    
    vendor_listing_ids = Listing.objects.filter(user=user).values_list('id', flat=True)
    
    debug_info = {
        'vendor_listings_count': len(vendor_listing_ids),
        'vendor_listing_ids': list(vendor_listing_ids),
        'total_listing_views': ListingView.objects.filter(listing_id__in=vendor_listing_ids).count(),
        'unique_ips_total': ListingView.objects.filter(listing_id__in=vendor_listing_ids).values('ip_address').distinct().count(),
    }
    
    # Détails par annonce
    listing_details = []
    for listing_id in vendor_listing_ids:
        listing = Listing.objects.get(id=listing_id)
        views_count = ListingView.objects.filter(listing_id=listing_id).count()
        unique_ips = ListingView.objects.filter(listing_id=listing_id).values('ip_address').distinct().count()
        
        listing_details.append({
            'id': listing_id,
            'title': listing.title,
            'listing_views_count': listing.views_count,  # Depuis le modèle Listing
            'listing_unique_visitors': listing.unique_visitors,  # Depuis le modèle Listing
            'detailed_views_count': views_count,  # Depuis ListingView
            'detailed_unique_ips': unique_ips,  # Depuis ListingView
        })
    
    debug_info['listing_details'] = listing_details
    
    return Response(debug_info)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def test_visitor_data(request):
    """Endpoint de test pour vérifier les données visiteurs"""
    user = request.user
    
    from listings.models import ListingView, Listing
    from datetime import timedelta
    from django.utils import timezone
    
    vendor_listings = Listing.objects.filter(user=user)
    listing_ids = list(vendor_listings.values_list('id', flat=True))
    
    # Données des 7 derniers jours
    seven_days_ago = timezone.now() - timedelta(days=7)
    recent_views = ListingView.objects.filter(
        listing_id__in=listing_ids,
        viewed_at__gte=seven_days_ago
    )
    
    test_data = {
        'vendor_listings_count': len(listing_ids),
        'listing_ids': listing_ids,
        'recent_views_count': recent_views.count(),
        'recent_unique_visitors': recent_views.values('ip_address').distinct().count(),
        'views_by_listing': [],
        'recent_views_detailed': list(recent_views.values('listing_id', 'ip_address', 'viewed_at')[:10])
    }
    
    for listing in vendor_listings:
        listing_views = recent_views.filter(listing_id=listing.id)
        test_data['views_by_listing'].append({
            'listing_id': listing.id,
            'title': listing.title,
            'views_count': listing_views.count(),
            'unique_visitors': listing_views.values('ip_address').distinct().count()
        })
    
    return Response(test_data)


@api_view(['GET'])
@permission_classes([IsAdminUser])
def debug_user_relations(request):
    """Debug: Afficher toutes les relations du modèle User"""
    from django.db.models.fields.related import ForeignKey, ManyToManyField
    
    user_fields = []
    for field in User._meta.get_fields():
        field_info = {
            'name': field.name,
            'type': field.__class__.__name__,
            'related_model': getattr(field, 'related_model', None),
            'is_relation': field.is_relation,
        }
        user_fields.append(field_info)
    
    return Response({
        'user_relations': user_fields,
        'available_choices': [f.name for f in User._meta.get_fields() if f.is_relation]
    })


# Dans users/views.py
@api_view(['GET'])
@permission_classes([IsAdminUser])
def admin_test_endpoint(request):
    """Test endpoint pour vérifier les permissions admin"""
    return Response({
        'message': 'Accès admin autorisé',
        'user': {
            'id': request.user.id,
            'email': request.user.email,
            'is_staff': request.user.is_staff,
            'is_superuser': request.user.is_superuser,
            'role': request.user.role,
        },
        'has_permission': True
    })


# users/views.py - AJOUTEZ CETTE VUE POUR TEST
@api_view(['GET'])
@permission_classes([IsAdminUser])
def admin_test_raw_data(request):
    """Test: Retourne les données brutes pour débogage"""
    users = User.objects.all()[:5]  # 5 premiers
    
    raw_data = []
    for user in users:
        raw_data.append({
            'id': user.id,
            'email': user.email,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'role': user.role,
            'is_seller': user.is_seller,
            'is_active': user.is_active,
            'is_staff': user.is_staff,
            'is_superuser': user.is_superuser,
            'has_role_field': hasattr(user, 'role'),
            'role_value': user.role if hasattr(user, 'role') else 'NO FIELD',
        })
    
    return Response({
        'message': 'Données brutes des utilisateurs',
        'count': len(raw_data),
        'users': raw_data,
        'debug_info': {
            'model_fields': [f.name for f in User._meta.get_fields() if not f.is_relation],
            'role_choices': User.ROLE_CHOICES,
        }
    })
