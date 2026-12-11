"""Gestion des commandes côté vendeur."""
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from ..models import Order
from .admin_order_actions import apply_admin_status
from django.db import transaction as db_transaction
from payments.models import Transaction  # Import the Transaction model
from notifications.models import Notification  # Import the Notification model
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from django.db.models import Q


class VendorOrdersView(APIView):
    """Vue pour que les vendeurs voient leurs commandes"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """Récupérer toutes les commandes du vendeur"""
        user = request.user
        
        # Vérifier que l'utilisateur est un vendeur
        if not (user.is_seller or hasattr(user, 'vendor_profile')):
            return Response(
                {'error': 'Accès réservé aux vendeurs'}, 
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Récupérer les commandes via les transactions
        vendor_transactions = Transaction.objects.filter(
            seller=user,
            status='completed'
        ).select_related('order', 'listing', 'user').exclude(order__isnull=True)
        
        # Si vous voulez récupérer directement via OrderItem
        from django.db.models import Q
        vendor_orders = Order.objects.filter(
            Q(items__listing__user=user) |  # Commandes de ses produits
            Q(transactions__seller=user)     # Commandes via transactions
        ).distinct().select_related('user').prefetch_related('items')
         # Si aucune transaction, vérifier via OrderItem
        if not vendor_transactions.exists():
            from django.db.models import Q
            
            # Essayer via OrderItem
            vendor_orders = Order.objects.filter(
                Q(items__listing__user=user)  # Commandes avec des items du vendeur
            ).distinct().select_related('user').prefetch_related('items')
        else:
            # Récupérer les commandes depuis les transactions
            order_ids = vendor_transactions.values_list('order_id', flat=True).distinct()
            vendor_orders = Order.objects.filter(id__in=order_ids).select_related('user').prefetch_related('items')
        
        # Préparer les données de réponse
        orders_data = []
        for order in vendor_orders:
            vendor_items = []
            for item in order.items.all():
                if item.listing and item.listing.user == user:  # Seulement les items du vendeur
                    vendor_items.append({
                        'id': item.id,
                        'listing_id': item.listing.id,
                        'listing_title': item.listing.title,
                        'quantity': item.quantity,
                        'price': float(item.price),
                        'subtotal': float(item.subtotal())
                    })
            
            if vendor_items:  # Seulement les commandes avec ses produits
                orders_data.append({
                    'order_id': order.id,
                    'order_number': order.order_number,
                    'buyer': {
                        'id': order.user.id,
                        'name': f"{order.user.first_name} {order.user.last_name}".strip() or order.user.username,
                        'email': order.user.email,
                        'phone': order.user.phone
                    },
                    'items': vendor_items,
                    'total_price': float(order.total_price),
                    'status': order.status,
                    'created_at': order.created_at,
                    'is_packaged': order.is_packaged,
                    'shipping_info': {
                        'country': order.shipping_country,
                        'method': order.shipping_method
                    }
                })
        
        return Response({
            'count': len(orders_data),
            'orders': orders_data
        }, status=status.HTTP_200_OK)


class VendorOrderDetailView(APIView):
    """Détails d'une commande spécifique pour le vendeur"""
    permission_classes = [IsAuthenticated]

    def get(self, request, order_id):
        try:
            order = Order.objects.get(id=order_id)
            
            # Vérifier que le vendeur a des produits dans cette commande
            vendor_items = order.items.filter(listing__user=request.user)
            if not vendor_items.exists():
                return Response(
                    {'error': 'Commande non trouvée ou accès non autorisé'}, 
                    status=status.HTTP_404_NOT_FOUND
                )
            
            # Préparer les données détaillées
            order_data = {
                'order_id': order.id,
                'order_number': order.order_number,
                'user': {
                    'id': order.user.id,
                    'name': order.user.get_full_name(),
                    'email': order.user.email,
                    'phone': order.user.phone,
                    'location': order.user.location
                },
                'vendor_items': [],
                'other_items': [],
                'order_total': float(order.total_price),
                'vendor_total': 0.0,
                'status': order.status,
                'created_at': order.created_at,
                'updated_at': order.updated_at,
                'shipping_info': {
                    'country': order.shipping_country,
                    'method': order.shipping_method
                },
                'payment_status': 'paid' if hasattr(order, 'transactions') and 
                order.transactions.filter(status='completed').exists() else 'pending'
            }
            
            # Séparer les items du vendeur des autres
            for item in order.items.all():
                item_data = {
                    'id': item.id,
                    'listing_title': item.listing.title,
                    'quantity': item.quantity,
                    'unit_price': float(item.price),
                    'subtotal': float(item.subtotal()),
                    'listing_status': item.listing.status
                }
                
                if item.listing.user == request.user:
                    order_data['vendor_items'].append(item_data)
                    order_data['vendor_total'] += float(item.subtotal())
                else:
                    order_data['other_items'].append(item_data)
            
            return Response(order_data, status=status.HTTP_200_OK)
            
        except Order.DoesNotExist:
            return Response(
                {'error': 'Commande non trouvée'}, 
                status=status.HTTP_404_NOT_FOUND
            )


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def vendor_orders_debug(request):
    """Endpoint de diagnostic pour les commandes vendeur"""
    user = request.user
    
    if not (user.is_seller or hasattr(user, 'vendor_profile')):
        return Response({'error': 'Accès réservé aux vendeurs'}, status=403)
    
    # Statistiques
    transactions_completed = Transaction.objects.filter(seller=user, status='completed').count()
    transactions_with_orders = Transaction.objects.filter(seller=user, status='completed', order__isnull=False).count()
    
    # Commandes via OrderItem
    orders_via_items = Order.objects.filter(items__listing__user=user).distinct().count()
    
    # Commandes via transactions
    orders_via_transactions = Order.objects.filter(
        transactions__seller=user,
        transactions__status='completed'
    ).distinct().count()
    
    # Toutes les commandes (union)
    all_orders = Order.objects.filter(
        Q(items__listing__user=user) |
        Q(transactions__seller=user, transactions__status='completed')
    ).distinct()
    
    debug_data = {
        'vendor_info': {
            'id': user.id,
            'email': user.email,
            'is_seller': user.is_seller,
            'has_vendor_profile': hasattr(user, 'vendor_profile'),
            'vendor_profile_id': user.vendor_profile.id if hasattr(user, 'vendor_profile') else None
        },
        'transactions_stats': {
            'total_completed': transactions_completed,
            'with_orders': transactions_with_orders,
            'without_orders': transactions_completed - transactions_with_orders
        },
        'orders_stats': {
            'via_order_items': orders_via_items,
            'via_transactions': orders_via_transactions,
            'total_unique': all_orders.count()
        },
        'sample_transactions': list(Transaction.objects.filter(
            seller=user, status='completed'
        ).values('id', 'listing__title', 'order_id', 'created_at')[:5]),
        'sample_orders': list(Order.objects.filter(
            Q(items__listing__user=user) |
            Q(transactions__seller=user, transactions__status='completed')
        ).distinct().values('id', 'order_number', 'status', 'created_at')[:5])
    }
    
    return Response(debug_data)


SELLER_ALLOWED_STATUSES = {'confirmed', 'ready_to_ship', 'shipped', 'cancelled'}


class VendorOrderStatusUpdateView(APIView):
    """Mettre à jour le statut d'une commande pour le vendeur"""
    permission_classes = [IsAuthenticated]

    def patch(self, request, order_id):
        try:
            user = request.user
            new_status = request.data.get('status')
            
            if not new_status:
                return Response(
                    {'error': 'Statut requis'}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Vérifier que le vendeur a accès à cette commande
            order = Order.objects.filter(
                items__listing__user=user,
                id=order_id
            ).first()
            
            if not order:
                return Response(
                    {'error': 'Commande non trouvée ou accès non autorisé'}, 
                    status=status.HTTP_404_NOT_FOUND
                )
            
            if new_status == 'delivered':
                return Response(
                    {'error': "La livraison est confirmée par l'acheteur, pas par le vendeur."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            if new_status not in SELLER_ALLOWED_STATUSES:
                return Response(
                    {'error': f"Statut non autorisé pour un vendeur : « {new_status} »."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            previous_status = order.status
            with db_transaction.atomic():
                error = apply_admin_status(order, new_status, user)
            if error:
                return Response({'error': error}, status=status.HTTP_400_BAD_REQUEST)
            if order.status == previous_status:
                return Response({
                    'order_id': order.id,
                    'order_number': order.order_number,
                    'status': order.status,
                    'updated_at': order.updated_at
                }, status=status.HTTP_200_OK)

            # Créer une notification pour l'acheteur
            from notifications.models import Notification
            Notification.objects.create(
                user=order.user,
                type='order_update',
                content=f'Le statut de votre commande #{order.order_number} a été mis à jour: {new_status}'
            )
            
            return Response({
                'order_id': order.id,
                'order_number': order.order_number,
                'status': order.status,
                'updated_at': order.updated_at
            }, status=status.HTTP_200_OK)
            
        except Order.DoesNotExist:
            return Response(
                {'error': 'Commande non trouvée'}, 
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response(
                {'error': f'Erreur lors de la mise à jour: {str(e)}'}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
