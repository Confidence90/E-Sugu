"""Commandes passées depuis une annonce."""
from rest_framework import viewsets, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action, permission_classes
from rest_framework.response import Response
from commandes.models import Order
from commandes.serializers import OrderSerializer
from django.db import models
import logging
logger = logging.getLogger(__name__)


# 🔥 NOUVEAU : ViewSet pour les commandes
class OrderViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = OrderSerializer
    http_method_names = ['get', 'post', 'head', 'options']

    def get_queryset(self):
        # Les utilisateurs voient seulement leurs commandes (acheteur) ou leurs ventes (vendeur)
        user = self.request.user
        return Order.objects.filter(
            models.Q(user=user) | models.Q(id__in=Order.objects.for_seller(user).values('id'))
        ).prefetch_related('items__listing')
    
    def create(self, request, *args, **kwargs):
        # Utiliser l'endpoint spécifique dans ListingViewSet pour créer des commandes
        return Response(
            {'error': 'Utilisez l\'endpoint /api/listings/{id}/create_order/'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def confirm(self, request, pk=None):
        """Confirmer une commande (pour le vendeur)"""
        order = self.get_object()
        
        # Vérifier que l'utilisateur est le vendeur
        if request.user not in order.sellers():
            return Response(
                {'error': 'Seul le vendeur peut confirmer cette commande.'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        if order.confirm_order():
            return Response({'message': 'Commande confirmée avec succès'})
        else:
            return Response(
                {'error': 'Impossible de confirmer la commande'},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def cancel(self, request, pk=None):
        """Annuler une commande"""
        order = self.get_object()
        
        # Vérifier que l'utilisateur est l'acheteur ou le vendeur
        if order.user != request.user and request.user not in order.sellers():
            return Response(
                {'error': 'Vous ne pouvez pas annuler cette commande.'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        if order.cancel_order():
            return Response({'message': 'Commande annulée avec succès'})
        else:
            return Response(
                {'error': 'Impossible d\'annuler la commande'},
                status=status.HTTP_400_BAD_REQUEST
            )
