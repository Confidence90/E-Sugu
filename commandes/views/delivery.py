"""Expédition et confirmation de livraison."""
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from ..models import Order
from rest_framework.decorators import permission_classes
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone


class ConfirmDeliveryView(APIView):
    """Confirmer la réception d'une commande"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request, order_id):
        try:
            order = Order.objects.get(id=order_id)
            
            # Vérifier que l'utilisateur est bien l'acheteur OU un admin
            if order.user != request.user and not (request.user.is_staff or request.user.is_superuser):
                return Response(
                    {'error': 'Vous n\'êtes pas autorisé à confirmer cette commande'},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            # Vérifier le statut actuel
            if order.status != 'shipped':
                return Response({
                    'error': 'Cette commande ne peut pas être confirmée',
                    'current_status': order.status,
                    'required_status': 'shipped'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Confirmer la livraison
            success, message = order.confirm_delivery(confirmed_by=request.user)
            
            if success:
                return Response({
                    'success': True,
                    'message': message,
                    'order_id': order.id,
                    'order_number': order.order_number,
                    'new_status': order.status,
                    'delivered_at': order.delivered_at
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    'success': False,
                    'error': message
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except Order.DoesNotExist:
            return Response(
                {'error': 'Commande non trouvée'},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response(
                {'error': f'Erreur: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class DeliveryConfirmationStatusView(APIView):
    """Voir le statut de confirmation d'une commande"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request, order_id):
        try:
            order = Order.objects.get(id=order_id)
            
            # Vérifier l'accès
            if order.user != request.user and request.user not in order.sellers() and not request.user.is_staff:
                return Response(
                    {'error': 'Accès non autorisé'},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            # Calculer le temps restant
            remaining_days = None
            if order.status == 'shipped' and order.delivery_confirmation_deadline:
                now = timezone.now()
                if now < order.delivery_confirmation_deadline:
                    delta = order.delivery_confirmation_deadline - now
                    remaining_days = delta.days
                    remaining_hours = delta.seconds // 3600
            
            response_data = {
                'order_id': order.id,
                'order_number': order.order_number,
                'status': order.status,
                'can_confirm': order.status == 'shipped',
                'shipped_at': order.shipped_at,
                'delivered_at': order.delivered_at,
                'delivery_confirmed_at': order.delivery_confirmed_at,
                'confirmation_deadline': order.delivery_confirmation_deadline,
                'auto_confirmation_date': order.delivery_confirmation_deadline,
                'auto_confirmation_remaining_days': remaining_days,
                'auto_confirmation_remaining_hours': remaining_hours if remaining_days == 0 else None,
            }
            
            # Ajouter des informations sur le paiement
            transaction = order.transactions.first()
            if transaction:
                response_data['payment'] = {
                    'status': transaction.status,
                    'amount': float(transaction.amount),
                    'will_be_released_on_confirmation': transaction.status == 'held'
                }
            
            return Response(response_data)
            
        except Order.DoesNotExist:
            return Response(
                {'error': 'Commande non trouvée'},
                status=status.HTTP_404_NOT_FOUND
            )      


class MarkAsShippedView(APIView):
    """Le vendeur marque la commande comme expédiée"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request, order_id):
        try:
            # Récupérer la commande qui appartient au vendeur
            order = Order.objects.filter(
                id=order_id,
                items__listing__user=request.user
            ).first()
            
            if not order:
                return Response(
                    {'error': 'Commande non trouvée ou vous n\'êtes pas le vendeur'},
                    status=status.HTTP_404_NOT_FOUND
                )
            
            # Vérifier le statut
            if order.status != 'ready_to_ship':
                return Response({
                    'error': 'La commande doit être "Prêt à expédier"',
                    'current_status': order.status
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Options d'expédition (tracking number, etc.)
            tracking_number = request.data.get('tracking_number', '')
            carrier = request.data.get('carrier', '')
            
            # Marquer comme expédié
            order.mark_as_shipped()
            
            # Ajouter les infos de suivi si fournies
            if tracking_number or carrier:
                # Vous pouvez ajouter ces champs à votre modèle
                order.tracking_number = tracking_number
                order.carrier = carrier
                order.save()
            
            return Response({
                'success': True,
                'message': 'Commande marquée comme expédiée',
                'order_id': order.id,
                'order_number': order.order_number,
                'new_status': order.status,
                'shipped_at': order.shipped_at,
                'confirmation_deadline': order.delivery_confirmation_deadline
            })
            
        except Exception as e:
            return Response(
                {'error': f'Erreur: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
