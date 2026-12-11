"""Suivi des vues d'une annonce."""
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from ..models import Listing, ListingView
import logging
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
logger = logging.getLogger(__name__)
from datetime import timedelta


# listings/views.py - Corrigez track_listing_view

@api_view(['POST'])
@permission_classes([AllowAny])
@csrf_exempt
def track_listing_view(request, listing_id):
    """Suivre une vue sur une annonce"""
    try:
        listing = Listing.objects.get(id=listing_id)
        
        # Récupérer les informations de la requête
        ip_address = get_client_ip(request)
        user_agent = request.META.get('HTTP_USER_AGENT', '')
        
        # 🔥 CORRECTION: Gérer les sessions de manière sécurisée
        session_key = None
        if hasattr(request, 'session') and request.session.session_key:
            session_key = request.session.session_key
        else:
            # Créer une session si elle n'existe pas
            if not request.session.session_key:
                request.session.create()
            session_key = request.session.session_key
        
        # Vérifier si c'est une vue unique
        user = request.user if request.user.is_authenticated else None
        
        # 🔥 CORRECTION: Vérifier si cette vue a déjà été comptabilisée récemment
        # (éviter les doublons pour la même IP/session dans un court délai)
        from datetime import timedelta
        recent_view = ListingView.objects.filter(
            listing=listing,
            ip_address=ip_address,
            viewed_at__gte=timezone.now() - timedelta(minutes=30)
        ).exists()
        
        if not recent_view:
            # Créer un enregistrement de vue détaillé
            ListingView.objects.create(
                listing=listing,
                user=user,
                ip_address=ip_address,
                user_agent=user_agent,
                session_key=session_key
            )
            
            # Incrémenter les compteurs dans le modèle Listing
            listing.increment_views(user)
        
        return Response({
            'status': 'success',
            'listing_id': listing.id,
            'views_count': listing.views_count,
            'unique_visitors': listing.unique_visitors
        }, status=status.HTTP_200_OK)
        
    except Listing.DoesNotExist:
        return Response({'error': 'Annonce non trouvée'}, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        logger.error(f"Erreur suivi vue: {str(e)}")
        return Response({'error': 'Erreur interne'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


def get_client_ip(request):
    """Récupérer l'adresse IP du client"""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip


# listings/views.py - Ajoutez cette vue de test

@api_view(['GET'])
@permission_classes([AllowAny])
def test_tracking_view(request, listing_id):
    """Vue de test pour vérifier le tracking"""
    try:
        listing = Listing.objects.get(id=listing_id)
        
        # Simuler une vue
        from listings.models import ListingView
        
        # Récupérer les informations de la requête
        ip_address = get_client_ip(request)
        user_agent = request.META.get('HTTP_USER_AGENT', '')
        session_key = request.session.session_key
        
        # Vérifier si c'est une vue unique
        user = request.user if request.user.is_authenticated else None
        
        # Créer un enregistrement de vue détaillé
        listing_view = ListingView.objects.create(
            listing=listing,
            user=user,
            ip_address=ip_address,
            user_agent=user_agent,
            session_key=session_key
        )
        
        # Incrémenter les compteurs dans le modèle Listing
        listing.increment_views(user)
        
        return Response({
            'status': 'success',
            'listing_id': listing.id,
            'listing_title': listing.title,
            'current_views': listing.views_count,
            'current_unique_visitors': listing.unique_visitors,
            'view_id': listing_view.id,
            'ip_address': ip_address
        }, status=status.HTTP_200_OK)
        
    except Listing.DoesNotExist:
        return Response({'error': 'Annonce non trouvée'}, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        logger.error(f"Erreur test tracking: {str(e)}")
        return Response({'error': 'Erreur interne'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
