"""Création, détail, remboursement et récapitulatif des transactions."""
import stripe
import logging
from decimal import Decimal
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from ..models import Transaction
from django.db import transaction as db_transaction
from paniers.models import Panier
from ..serializers import TransactionSerializer, CreateTransactionSerializer
from ..services.stripe_service import StripeService
from commandes.models import Order, OrderItem
logger = logging.getLogger(__name__)
from django.utils import timezone


class TransactionView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        print("=" * 50)
        print("🚀 NOUVELLE REQUÊTE PAYMENT RECEIVED")
        print("📥 Données reçues:", request.data)
        print("👤 Utilisateur:", request.user.id)
        print("🔑 Auth header:", request.headers.get('Authorization')[:50] + "..." if request.headers.get('Authorization') else 'None')
            # Vérifier l'état du panier immédiatement
        try:
            panier = Panier.objects.get(user=request.user)
            panier_count = panier.items.count()
            print(f"🛒 État du panier: {panier_count} articles")
            if panier_count == 0:
                print("❌ ❌ ❌ PANIER VIDE DÈS LE DÉBUT - ARRÊT IMMÉDIAT")
                return Response(
                    {'error': 'Le panier est vide. Ajoutez des articles avant de payer.'}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
        except Panier.DoesNotExist:
            print("❌ PANIER DOES NOT EXIST")
            return Response(
                {'error': 'Panier non trouvé'}, 
                status=status.HTTP_404_NOT_FOUND
            )
        
        print("=" * 50)
        serializer = CreateTransactionSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            listing_id = serializer.validated_data.get('listing_id')
            payment_method = serializer.validated_data['payment_method']
            
            try:
                # =============================================
                # GESTION DU PANIER COMPLET
                # =============================================
                if not listing_id:
                    # Paiement du panier complet
                    return self.process_panier_payment(request, payment_method)
                else:
                    # Paiement d'un seul article (comportement existant)
                    return self.process_single_payment(request, listing_id, payment_method)
                    
            except Exception as e:
                logger.error(f"❌ Erreur générale: {e}", exc_info=True)
                return Response(
                    {'error': 'Erreur lors du traitement de la demande'}, 
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )
        
        # Erreurs de sérialisation
        logger.warning(f"⚠️ Données invalides: {serializer.errors}")
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def process_panier_payment(self, request, payment_method):
        try:
            panier = Panier.objects.get(user=request.user)
            panier_items = panier.items.all().select_related('listing')

            if not panier_items.exists():
                return Response({'error': 'Panier vide'}, status=400)

            if not request.user.phone:
                return Response({'error': 'Numéro requis'}, status=400)

            # ==============================
            # Création Order
            # ==============================
            shipping_data = request.data.get('shipping_address', {})
            shipping_method_data = request.data.get('shipping_method', {})

            order = Order.objects.create(
                user=request.user,
                status='pending',
                shipping_address=shipping_data.get('address', ''),
                shipping_method=shipping_method_data.get('name', ''),
                total_price=panier.total_price(),
                order_number=f"ORD-{timezone.now().strftime('%y%m%d%H%M%S')}-{request.user.id}"
            )

            # ==============================
            # Création OrderItems
            # ==============================
            for item in panier_items:
                OrderItem.objects.create(
                    order=order,
                    listing=item.listing,
                    quantity=item.quantity,
                    price=item.listing.price
                )

            order.update_total()

            total_amount = float(order.total_price)

            # Validation Stripe
            StripeService.validate_amount(total_amount, 'xof')

            phone_full = f"{request.user.country_code}{request.user.phone}"

            payment_intent = StripeService.create_payment_intent_for_mobile(
                amount=total_amount,
                phone=phone_full,
                payment_method=payment_method
            )

            # Ajouter metadata Stripe
            stripe.PaymentIntent.modify(
                payment_intent.id,
                metadata={
                    'order_id': str(order.id),
                    'user_id': str(request.user.id),
                }
            )

            # ==============================
            # Création Transactions (avec commission)
            # ==============================
            with db_transaction.atomic():
                transactions = []
                total_commission = Decimal('0.00')
                total_net_amount = Decimal('0.00')

                for item in panier_items:
                    item_total = item.quantity * item.listing.price
                    commission = item_total * Decimal('0.07')
                    net_amount = item_total - commission

                    transaction = Transaction.objects.create(
                        listing=item.listing,
                        user=request.user,
                        seller=item.listing.user,
                        quantity=item.quantity,
                        amount=item.listing.price,
                        total_amount=item_total,
                        commission=commission,
                        net_amount=net_amount,
                        status='pending',
                        payment_method=payment_method,
                        stripe_payment_intent_id=payment_intent.id,
                        order=order
                    )

                    transactions.append(transaction)
                    total_commission += commission
                    total_net_amount += net_amount

            return Response({
                'status': 'requires_payment_method',
                'transaction_ids': [t.id for t in transactions],
                'payment_intent_id': payment_intent.id,
                'client_secret': payment_intent.client_secret,
                'total_amount': total_amount,
                'order_id': order.id,
                'total_commission': float(total_commission),
                'total_net_amount': float(total_net_amount),
                'currency': 'xof'
            }, status=201)

        except Exception as e:
            logger.error(f"Erreur paiement panier: {e}", exc_info=True)
            return Response({'error': 'Erreur interne'}, status=500)
        # Duplicate definition removed: process_panier_payment

    def get(self, request):
        """
        Récupérer les transactions de l'utilisateur
        """
        try:
            transactions = Transaction.objects.filter(user=request.user) | Transaction.objects.filter(seller=request.user)
            serializer = TransactionSerializer(transactions, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Exception as e:
            logger.error(f"❌ Erreur récupération transactions: {e}")
            return Response(
                {'error': 'Erreur lors de la récupération des transactions'}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class TransactionDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, id):
        try:
            transaction = Transaction.objects.get(id=id)
            if transaction.user == request.user or transaction.seller == request.user:
                serializer = TransactionSerializer(transaction)
                
                # Récupérer les infos Stripe si disponible
                stripe_data = {}
                if transaction.stripe_payment_intent_id:
                    try:
                        payment_intent = StripeService.retrieve_payment_intent(
                            transaction.stripe_payment_intent_id
                        )
                        stripe_data = {
                            'payment_intent_status': payment_intent.status,
                            'amount_received': payment_intent.amount_received / 100 if payment_intent.amount_received else 0,
                        }
                    except:
                        pass
                
                response_data = serializer.data
                response_data.update(stripe_data)
                
                return Response(response_data, status=status.HTTP_200_OK)
            return Response({'error': 'Non autorisé'}, status=status.HTTP_403_FORBIDDEN)
        except Transaction.DoesNotExist:
            return Response({'error': 'Transaction non trouvée'}, status=status.HTTP_404_NOT_FOUND)


class RefundView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, id):
        try:
            transaction = Transaction.objects.get(id=id)

            if request.user != transaction.seller:  # Seul le vendeur peut initier un remboursement
                return Response({'error': 'Non autorisé'}, status=status.HTTP_403_FORBIDDEN)

            if transaction.status != 'held':
                return Response(
                    {'error': 'Seules les transactions complétées peuvent être remboursées'}, 
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Effectuer le remboursement Stripe
            refund = StripeService.create_refund(transaction.stripe_payment_intent_id)
            
            # Mettre à jour la transaction
            transaction.status = 'refunded'
            transaction.stripe_refund_id = refund.id
            transaction.save()

            # Réactiver l'annonce
            listing = transaction.listing
            listing.status = 'active'
            listing.save()

            return Response({
                'status': 'refunded',
                'refund_id': refund.id,
                'message': f'Transaction {transaction.id} remboursée avec succès'
            }, status=status.HTTP_200_OK)

        except Transaction.DoesNotExist:
            return Response({'error': 'Transaction non trouvée'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response(
                {'error': f'Erreur de remboursement: {str(e)}'}, 
                status=status.HTTP_400_BAD_REQUEST
            )


        
class PaymentSummaryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """
        Récupérer le récapitulatif de paiement avec les calculs réels
        SANS commission pour l'acheteur
        """
        try:
            # Récupérer le panier de l'utilisateur
            panier = Panier.objects.get(user=request.user)
            panier_items = panier.items.all().select_related('listing')
            
            if not panier_items.exists():
                return Response(
                    {'error': 'Votre panier est vide'}, 
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Calculs réels - SANS commission pour l'acheteur
            sous_total = float(panier.total_price())
            
            # Frais de livraison (vous pouvez adapter cette logique)
            frais_livraison = 1000  # Exemple fixe, à adapter
            
            # Total général = sous-total + frais de livraison seulement
            total_general = sous_total + frais_livraison

            # Détails des articles
            items_details = []
            for item in panier_items:
                item_total = float(item.quantity * item.listing.price)
                items_details.append({
                    'listing_id': item.listing.id,
                    'listing_title': item.listing.title,
                    'quantity': item.quantity,
                    'unit_price': float(item.listing.price),
                    'total_price': item_total,
                })

            response_data = {
                'sous_total': sous_total,
                'frais_livraison': frais_livraison,
                'total_general': total_general,
                'items_count': panier_items.count(),
                'items_details': items_details,
                'currency': 'XOF',
                'note_commission': "La commission de 5% sera déduite lors du transfert au vendeur"
            }

            return Response(response_data, status=status.HTTP_200_OK)

        except Panier.DoesNotExist:
            return Response(
                {'error': 'Panier non trouvé'}, 
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            logger.error(f"❌ Erreur récupération récapitulatif: {e}")
            return Response(
                {'error': 'Erreur lors du calcul du récapitulatif'}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
