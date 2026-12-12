"""Statistiques, rapports de ventes et performances du tableau de bord vendeur.

Les calculs sont dans users/stats/ ; ces vues vérifient l'accès et renvoient le résultat.
"""
import logging

from django.http import JsonResponse
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ..stats import (
    build_performance_report,
    build_quick_stats,
    build_sales_report,
    build_vendor_dashboard,
    build_wallet,
)

logger = logging.getLogger(__name__)

SELLERS_ONLY = {'error': 'Accès réservé aux vendeurs'}


class VendorStatsView(APIView):
    """Toutes les statistiques du tableau de bord vendeur."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not request.user.is_seller:
            return Response(SELLERS_ONLY, status=status.HTTP_403_FORBIDDEN)
        return Response(build_vendor_dashboard(request.user))


class VendorSalesReportView(APIView):
    """Rapport de ventes ; paramètres optionnels ?start_date=AAAA-MM-JJ&end_date=AAAA-MM-JJ."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not request.user.is_seller:
            return Response(SELLERS_ONLY, status=status.HTTP_403_FORBIDDEN)
        return Response(
            build_sales_report(request.user, request.GET.get('start_date'), request.GET.get('end_date'))
        )


class VendorPerformanceView(APIView):
    """Indicateurs de performance détaillés (mois et trimestre, en cours et précédent)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not request.user.is_seller:
            return Response(SELLERS_ONLY, status=status.HTTP_403_FORBIDDEN)
        return Response(build_performance_report(request.user))


class VendorWalletView(APIView):
    """Portefeuille : soldes (versé, en séquestre, commissions) et historique paginé (?page=)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not request.user.is_seller:
            return Response(SELLERS_ONLY, status=status.HTTP_403_FORBIDDEN)
        try:
            page = int(request.GET.get('page', 1))
        except ValueError:
            page = 1
        return Response(build_wallet(request.user, page=page))


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def vendor_quick_stats(request):
    """Statistiques rapides, accessibles aussi à un utilisateur ayant un profil vendeur."""
    user = request.user
    if not user.is_seller and not hasattr(user, 'vendor_profile'):
        return JsonResponse(
            {
                'error': 'Accès réservé aux vendeurs',
                'detail': "Créez d'abord un profil vendeur pour accéder aux statistiques.",
                'solution': 'POST /api/users/vendor/create-profile/ avec {"shop_name": "Votre boutique"}',
            },
            status=403,
        )
    try:
        return JsonResponse(build_quick_stats(user))
    except Exception as e:  # noqa: BLE001
        logger.exception("Erreur statistiques rapides vendeur")
        return JsonResponse({'error': str(e)}, status=500)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def track_dashboard_view(request):
    """Tracker la vue du dashboard vendeur"""
    user = request.user
    
    try:
        # Incrémenter un compteur de vues dashboard
        # Vous pouvez créer un modèle DashboardView si nécessaire
        from django.core.cache import cache
        cache_key = f"vendor_dashboard_views_{user.id}"
        current_views = cache.get(cache_key, 0)
        cache.set(cache_key, current_views + 1, 60*60*24) # Cache pour 24h
        
        logger.info(f"📊 Dashboard view tracked for vendor {user.email}")
        
        return Response({
            'message': 'Dashboard view tracked',
            'total_dashboard_views': current_views + 1
        })
        
    except Exception as e:
        logger.error(f"Error tracking dashboard view: {str(e)}")
        return Response({'error': str(e)}, status=500)
