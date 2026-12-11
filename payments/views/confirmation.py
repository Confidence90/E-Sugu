"""Confirmation du paiement et vidage du panier après paiement."""
import logging
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from ..models import Transaction
from django.db import transaction as db_transaction
from paniers.models import Panier
from ..serializers import PaymentConfirmationSerializer
from ..services.stripe_service import StripeService
logger = logging.getLogger(__name__)
from django.utils import timezone


class PaymentConfirmationView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        logger.info(f"🔍 Confirmation paiement - User: {request.user.id}, Data: {request.data}")
        serializer = PaymentConfirmationSerializer(data=request.data)

        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        payment_intent_id = serializer.validated_data['payment_intent_id']

        try:
            # 🔥 Récupérer les transactions en attente
            transactions = Transaction.objects.filter(
                stripe_payment_intent_id=payment_intent_id,
                user=request.user,
                status='pending'
            ).select_related('order')

            logger.info(f"📊 Transactions en attente trouvées: {transactions.count()}")

            if not transactions.exists():
                logger.warning(f"⚠️ Aucune transaction en attente trouvée pour {payment_intent_id}")
                return Response(
                    {'error': 'Aucune transaction en attente trouvée'},
                    status=status.HTTP_404_NOT_FOUND
                )

            # 🔥 Vérifier l'état Stripe
            payment_intent = StripeService.retrieve_payment_intent(payment_intent_id)

            if payment_intent.status != 'succeeded':
                return Response({
                    'status': payment_intent.status,
                    'message': f"Paiement en statut: {payment_intent.status}"
                }, status=status.HTTP_200_OK)

            # 🔥 TRAITEMENT ATOMIQUE AVEC VIDAGE DU PANIER
            with db_transaction.atomic():
                orders_updated = []
                # 1️⃣ Mettre à jour les transactions
                for transaction in transactions:
                    transaction.status = 'held'  # ou 'completed' selon votre logique
                    transaction.held_at = timezone.now()
                    transaction.save()
                    
                    # Marquer le listing comme vendu
                    transaction.listing.mark_as_sold(transaction.quantity)
                    if transaction.order:
                        order = transaction.order
                        if order.status == 'pending':
                            order.status = 'confirmed'
                            order.save()
                            orders_updated.append(order.id)
                            
                            # Notification au vendeur
                            from notifications.models import Notification
                            Notification.objects.create(
                                user=transaction.seller,
                                type='order_confirmed',
                                content=f'Commande #{order.order_number} confirmée (paiement reçu)'
                            )
                # 2️⃣ 🔥 VIDER LE PANIER ICI - DANS LA MÊME TRANSACTION
                try:
                    panier = Panier.objects.get(user=request.user)
                    items_removed = panier.items.count()
                    
                    if items_removed > 0:
                        panier.items.all().delete()
                        logger.info(f"✅ Panier vidé immédiatement: {items_removed} articles supprimés")
                        
                        # Vérification
                        if panier.items.count() == 0:
                            panier_vide = True
                        else:
                            logger.error(f"❌ Le panier n'a pas pu être vidé complètement")
                            panier_vide = False
                    else:
                        logger.info("ℹ️ Panier déjà vide")
                        panier_vide = True
                        
                except Panier.DoesNotExist:
                    logger.warning("⚠️ Panier non trouvé, probablement déjà vidé")
                    panier_vide = True
                    items_removed = 0

            # 🔥 Réponse avec confirmation explicite
            return Response({
                'status': 'succeeded',
                'message': 'Paiement confirmé et panier vidé avec succès',
                'orders_confirmed': orders_updated,
                'transactions_completed': transactions.count(),
                'panier_vide': panier_vide,
                'items_removed': items_removed
            }, status=status.HTTP_200_OK)

        except Exception as e:
            logger.error(f"❌ Erreur confirmation paiement: {e}", exc_info=True)
            return Response(
                {'error': f'Erreur interne: {str(e)}'},
                status=status.HTTP_400_BAD_REQUEST
            )


# payments/views.py - Nouvel endpoint

class VerifyCartClearedView(APIView):
    """
    Vérifier que le panier a bien été vidé après paiement
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            panier = Panier.objects.get(user=request.user)
            items_count = panier.items.count()
            
            return Response({
                'cart_empty': items_count == 0,
                'items_count': items_count,
                'verified_at': timezone.now().isoformat()
            }, status=status.HTTP_200_OK)
            
        except Panier.DoesNotExist:
            return Response({
                'cart_empty': True,
                'items_count': 0,
                'message': 'Panier non trouvé (considéré comme vide)'
            }, status=status.HTTP_200_OK)


class ClearCartAfterPaymentView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        """
        Vider le panier après confirmation du paiement
        """
        try:
            payment_intent_id = request.data.get('payment_intent_id')
            
            if not payment_intent_id:
                return Response(
                    {'error': 'payment_intent_id requis'}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Vérifier que le paiement est bien réussi
            transactions = Transaction.objects.filter(
                stripe_payment_intent_id=payment_intent_id,
                user=request.user,
                status='held'
            )
            
            if not transactions.exists():
                return Response(
                    {'error': 'Aucune transaction payée trouvée'}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Vider le panier
            panier = Panier.objects.get(user=request.user)
            panier_items_count = panier.items.count()
            panier.items.all().delete()
            
            logger.info(f"✅ Panier vidé après paiement - User: {request.user.id}, Articles: {panier_items_count}")
            
            return Response({
                'message': f'Panier vidé avec succès ({panier_items_count} articles)',
                'items_removed': panier_items_count
            }, status=status.HTTP_200_OK)
            
        except Panier.DoesNotExist:
            return Response(
                {'error': 'Panier non trouvé'}, 
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            logger.error(f"❌ Erreur vidage panier: {e}")
            return Response(
                {'error': 'Erreur lors du vidage du panier'}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


# payments/views.py
class PaymentCleanupView(APIView):
    """
    Nettoyer les transactions abandonnées ou échouées
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            payment_intent_id = request.data.get('payment_intent_id')
            
            if payment_intent_id:
                # Supprimer les transactions en pending pour ce payment_intent
                transactions = Transaction.objects.filter(
                    stripe_payment_intent_id=payment_intent_id,
                    user=request.user,
                    status='pending'
                )
                
                deleted_count = transactions.count()
                transactions.delete()
                
                logger.info(f"🧹 Nettoyage transactions - {deleted_count} transactions pending supprimées")
                
                return Response({
                    'message': f'{deleted_count} transactions pending supprimées',
                    'cleaned': True
                }, status=status.HTTP_200_OK)
            
            return Response({'error': 'payment_intent_id requis'}, status=status.HTTP_400_BAD_REQUEST)
            
        except Exception as e:
            logger.error(f"❌ Erreur nettoyage: {e}")
            return Response(
                {'error': 'Erreur lors du nettoyage'}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
