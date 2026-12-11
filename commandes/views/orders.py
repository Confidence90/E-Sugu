"""Commandes : consultation, création, actions groupées, export, vues acheteur/vendeur."""
from rest_framework import viewsets, permissions, status
from rest_framework.views import APIView
from rest_framework.response import Response
from ..models import Order, OrderItem
from ..serializers import OrderSerializer
from paniers.models import Panier  # ton modèle de panier renommé
from decimal import Decimal
from payments.models import Transaction  # Import the Transaction model
from notifications.models import Notification  # Import the Notification model
import csv
from rest_framework.decorators import permission_classes, action
from datetime import datetime
from django.http import HttpResponse
from django.db import transaction as db_transaction
import logging
logger = logging.getLogger(__name__)


class OrderViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = OrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = Order.objects.filter(user=self.request.user)
        
        # Filtrage par statut
        status = self.request.query_params.get('status')
        if status:
            queryset = queryset.filter(status=status)
        
        # Filtrage par pays
        country = self.request.query_params.get('country')
        if country:
            queryset = queryset.filter(shipping_country__icontains=country)
        
        # Filtrage par date
        date_from = self.request.query_params.get('date_from')
        date_to = self.request.query_params.get('date_to')
        if date_from:
            queryset = queryset.filter(created_at__gte=date_from)
        if date_to:
            queryset = queryset.filter(created_at__lte=date_to)
        
        # Recherche par numéro de commande
        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(order_number__icontains=search)
        
        return queryset


class CreateOrderView(APIView):
    """POST : créer une commande à partir du panier. GET : prévisualiser cette commande."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        user = request.user
        try:
            panier = Panier.objects.get(user=user)
        except Panier.DoesNotExist:
            return Response({'error': 'Panier non trouvé'}, status=status.HTTP_400_BAD_REQUEST)

        if not panier.items.exists():
            return Response({'error': 'Votre panier est vide.'}, status=status.HTTP_400_BAD_REQUEST)

        # Validation du panier (stock disponible) avant création de commande
        can_create, validation_message = panier.can_create_order()
        if not can_create:
            return Response({'error': validation_message}, status=status.HTTP_400_BAD_REQUEST)

        payment_method = request.data.get('payment_method', 'momo')
        try:
            with db_transaction.atomic():
                order = Order.objects.create(
                    user=user,
                    status='pending',
                    shipping_country=request.data.get('shipping_country', ''),
                    shipping_method=request.data.get('shipping_method', ''),
                    shipping_address=request.data.get('shipping_address', ''),
                )
                for panier_item in panier.items.select_related('listing__user'):
                    listing = panier_item.listing
                    OrderItem.objects.create(
                        order=order, listing=listing, quantity=panier_item.quantity, price=listing.price
                    )
                    # Une transaction de paiement par article, comme le paiement Stripe (app payments).
                    # Commission et montant net sont calculés par Transaction.save().
                    # Le stock sera décompté au paiement, pas ici.
                    Transaction.objects.create(
                        order=order,
                        listing=listing,
                        user=user,
                        seller=listing.user,
                        quantity=panier_item.quantity,
                        amount=listing.price,
                        payment_method=payment_method,
                        status='pending',
                    )
                    Notification.objects.create(
                        user=listing.user,
                        type='order',
                        content=f'Nouvelle commande pour "{listing.title}" - Quantité: {panier_item.quantity} - Commande #{order.order_number}'
                    )
                order.update_total()
                panier.items.all().delete()  # vider le panier (sans supprimer le panier lui-même)
        except Exception as e:
            logger.error(f"Erreur création commande depuis le panier: {e}", exc_info=True)
            return Response({'error': 'Erreur lors de la création de la commande'}, status=status.HTTP_400_BAD_REQUEST)

        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)

    def get(self, request):
        """
        Prévisualiser la commande à partir du panier
        """
        user = request.user
        
        try:
            panier = Panier.objects.get(user=user)
        except Panier.DoesNotExist:
            return Response({'error': 'Panier non trouvé'}, status=status.HTTP_400_BAD_REQUEST)

        if not panier.items.exists():
            return Response({'error': 'Votre panier est vide'}, status=status.HTTP_400_BAD_REQUEST)

        # Calculer le total et préparer les données de prévisualisation
        items_preview = []
        total = Decimal('0.00')
        
        for panier_item in panier.items.all():
            item_total = panier_item.listing.price * panier_item.quantity
            total += item_total
            
            items_preview.append({
                'listing_title': panier_item.listing.title,
                'quantity': panier_item.quantity,
                'unit_price': float(panier_item.listing.price),
                'item_total': float(item_total),
                'is_available': panier_item.is_available(),
                'available_quantity': panier_item.listing.available_quantity
            })

        can_create, validation_message = panier.can_create_order()

        return Response({
            'can_create_order': can_create,
            'validation_message': validation_message,
            'total_price': float(total),
            'item_count': panier.items.count(),
            'items_preview': items_preview,
            'shipping_country': request.data.get('shipping_country', ''),
            'shipping_method': request.data.get('shipping_method', '')
        })


# Nouvelle view pour les actions groupées
class BulkOrderActionView(APIView):
    """Actions groupées de l'acheteur sur ses propres commandes."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        order_ids = request.data.get('order_ids', [])
        action = request.data.get('action')
        
        orders = Order.objects.filter(id__in=order_ids, user=request.user)
        
        if action == 'mark_packaged':
            updated = orders.update(is_packaged=True)
        elif action == 'update_status':
            # L'acheteur ne peut qu'annuler : les autres statuts (expédiée, livrée...) relèvent
            # du vendeur, de l'admin ou de la confirmation de réception (séquestre).
            if request.data.get('status') != 'cancelled':
                return Response(
                    {'error': "Seule l'annulation (status='cancelled') est autorisée."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            updated = sum(1 for order in orders if order.cancel_order())
        else:
            return Response({'error': 'Action invalide'}, status=status.HTTP_400_BAD_REQUEST)
        
        return Response({'updated': updated})


class ExportOrdersView(APIView):
        permission_classes = [permissions.IsAuthenticated]

        def get(self, request):
            # Récupérer les paramètres de filtrage
            status = request.GET.get('status')
            date_from = request.GET.get('date_from')
            date_to = request.GET.get('date_to')
            
            # Filtrer les commandes
            # L'administrateur exporte toutes les commandes, les autres leurs propres achats.
            orders = Order.objects.all() if request.user.is_staff else Order.objects.filter(user=request.user)
            if status:
                orders = orders.filter(status=status)
            if date_from:
                orders = orders.filter(created_at__gte=date_from)
            if date_to:
                orders = orders.filter(created_at__lte=date_to)
            
            # Créer la réponse CSV
            response = HttpResponse(content_type='text/csv')
            response['Content-Disposition'] = f'attachment; filename="commandes_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv"'
            
            writer = csv.writer(response)
            writer.writerow([
                'Numéro de commande', 'Date', 'Statut', 'Prix total', 
                'Méthode de paiement', 'Pays', 'Méthode d\'expédition'
            ])
            
            for order in orders:
                writer.writerow([
                    order.order_number,
                    order.created_at.strftime('%Y-%m-%d %H:%M'),
                    order.get_status_display(),
                    order.total_price,
                    order.payment_method() or '',
                    order.shipping_country,
                    order.shipping_method
                ])
            
            return response


class BuyerOrdersViewSet(viewsets.ReadOnlyModelViewSet):
    """Commandes où l'utilisateur est l'acheteur"""
    serializer_class = OrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        # Commandes où l'utilisateur est l'acheteur
        queryset = Order.objects.filter(user=user)
        
        # Filtres optionnels
        status = self.request.query_params.get('status')
        if status:
            queryset = queryset.filter(status=status)
        
        # Recherche par numéro de commande
        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(order_number__icontains=search)
        
        # Filtrage par date
        date_from = self.request.query_params.get('date_from')
        date_to = self.request.query_params.get('date_to')
        if date_from:
            queryset = queryset.filter(created_at__gte=date_from)
        if date_to:
            queryset = queryset.filter(created_at__lte=date_to)
        
        return queryset.order_by('-created_at')


class SellerOrdersViewSet(viewsets.ReadOnlyModelViewSet):
    """Commandes des produits du vendeur"""
    serializer_class = OrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        
        # Vérifier que c'est un vendeur
        if not (user.is_seller or hasattr(user, 'vendor_profile')):
            return Order.objects.none()
        
        # Filtrer les commandes qui contiennent ses produits
        queryset = Order.objects.filter(
            items__listing__user=user
        ).distinct()
        
        # Appliquer les mêmes filtres
        status = self.request.query_params.get('status')
        if status:
            queryset = queryset.filter(status=status)
        
        # ... autres filtres
        
        return queryset
