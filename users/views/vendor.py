"""Profil vendeur, activation du statut vendeur, passage acheteur -> vendeur et notifications vendeur."""
from rest_framework.views import APIView
from rest_framework.decorators import api_view, permission_classes
from django.db import transaction
from django.utils import timezone
from listings.models import Listing
from django.db.models import Q
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from django.conf import settings
from ..models import *
from ..serializers import *
import logging
from django.core.mail import send_mail
from .admin_dashboard import format_relative_time
logger = logging.getLogger(__name__)


# views.py - Ajoutez ces vues
# Dans views.py - Ajoutez ces vues

class VendorProfileView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        """Récupérer le profil vendeur"""
        print(f"🔍 VendorProfileView GET called for user: {request.user.email}")
        try:
            vendor_profile = VendorProfile.objects.get(user=request.user)
            print(f"✅ Found vendor profile: {vendor_profile}")
            serializer = VendorProfileSerializer(vendor_profile)
            return Response(serializer.data)
        except VendorProfile.DoesNotExist:
            print("❌ Vendor profile not found")
            return Response({
                'message': 'Profil vendeur non trouvé',
                'has_profile': False
            }, status=status.HTTP_404_NOT_FOUND)

    def post(self, request):
        """Créer ou mettre à jour le profil vendeur"""
        try:
            vendor_profile = VendorProfile.objects.get(user=request.user)
            serializer = VendorProfileSerializer(
                vendor_profile, 
                data=request.data, 
                partial=True,
                context={'request': request}
            )
        except VendorProfile.DoesNotExist:
            serializer = VendorProfileSerializer(
                data=request.data, 
                context={'request': request}
            )
        
        if serializer.is_valid():
            vendor_profile = serializer.save()
            return Response({
                'message': 'Profil vendeur sauvegardé avec succès',
                'data': VendorProfileSerializer(vendor_profile).data,
                'is_completed': vendor_profile.is_completed
            }, status=status.HTTP_200_OK)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def put(self, request):
        """Mettre à jour complètement le profil vendeur"""
        try:
            vendor_profile = VendorProfile.objects.get(user=request.user)
            serializer = VendorProfileSerializer(
                vendor_profile, 
                data=request.data,
                context={'request': request}
            )
            
            if serializer.is_valid():
                vendor_profile = serializer.save()
                return Response({
                    'message': 'Profil vendeur mis à jour avec succès',
                    'data': VendorProfileSerializer(vendor_profile).data,
                    'is_completed': vendor_profile.is_completed
                }, status=status.HTTP_200_OK)
            
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        except VendorProfile.DoesNotExist:
            return Response({
                'error': 'Profil vendeur non trouvé. Créez d\'abord un profil.'
            }, status=status.HTTP_404_NOT_FOUND)

    def patch(self, request):
        """Mettre à jour partiellement le profil vendeur"""
        try:
            vendor_profile = VendorProfile.objects.get(user=request.user)
            serializer = VendorProfileSerializer(
                vendor_profile, 
                data=request.data,
                partial=True,  # ✅ Important pour PATCH
                context={'request': request}
            )
            
            if serializer.is_valid():
                vendor_profile = serializer.save()
                return Response({
                    'message': 'Profil vendeur mis à jour avec succès',
                    'data': VendorProfileSerializer(vendor_profile).data,
                    'is_completed': vendor_profile.is_completed
                }, status=status.HTTP_200_OK)
            
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        except VendorProfile.DoesNotExist:
            return Response({
                'error': 'Profil vendeur non trouvé. Créez d\'abord un profil.'
            }, status=status.HTTP_404_NOT_FOUND)


class VendorCheckSetupView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        """Vérifier si le vendeur a complété son setup"""
        try:
            vendor_profile = VendorProfile.objects.get(user=request.user)
            serializer = VendorProfileSerializer(vendor_profile)
            return Response({
                'has_profile': True,
                'is_completed': vendor_profile.is_completed,
                'profile': serializer.data
            })
        except VendorProfile.DoesNotExist:
            return Response({
                'has_profile': False,
                'is_completed': False
            })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def check_vendor_status(request):
    """Vérifier le statut vendeur de l'utilisateur"""
    user = request.user
    requires_kyc = (
        user.role == 'seller'
        and (
            not hasattr(user, 'vendor_profile')
            or user.vendor_profile.status != 'approved'
            or user.vendor_profile.verification_status != 'verified'
        )
    )
    return Response({
        'user_id': user.id,
        'email': user.email,
        'is_seller': user.is_seller,
        'is_seller_pending': user.is_seller_pending,
        'role': user.role,
        'is_staff': user.is_staff,
        'is_superuser': user.is_superuser,
        'has_vendor_profile': hasattr(user, 'vendor_profile'),
        'vendor_profile_completed': getattr(user.vendor_profile, 'is_completed', False) if hasattr(user, 'vendor_profile') else False,
        'requires_kyc': requires_kyc,
        'verification_status': getattr(user.vendor_profile, 'verification_status', None) if hasattr(user, 'vendor_profile') else None,
        'kyc_score': getattr(user.vendor_profile, 'kyc_confidence_score', 0) if hasattr(user, 'vendor_profile') else 0,
    })


def check_vendor_access(user):
    """Vérifier l'accès vendeur de manière plus flexible"""
    # Si l'utilisateur a explicitement is_seller = True
    if user.is_seller:
        return True
    
    # Si l'utilisateur a un profil vendeur complété
    if hasattr(user, 'vendor_profile') and user.vendor_profile.is_completed:
        return True
    
    # Si l'utilisateur a le rôle 'seller'
    if user.role == 'seller':
        return True
    
    # Si l'utilisateur a des produits en vente
    from listings.models import Listing
    if Listing.objects.filter(user=user).exists():
        return True
    
    return False


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def activate_vendor_status(request):
    """Activer le statut vendeur pour l'utilisateur"""
    user = request.user
    
    # Vérifier si l'utilisateur a un profil vendeur
    if not hasattr(user, 'vendor_profile'):
        return Response(
            {'error': 'Vous devez d\'abord compléter votre profil vendeur.'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    # Vérifier si le profil vendeur est complété
    if not user.vendor_profile.is_completed:
        return Response(
            {'error': 'Votre profil vendeur n\'est pas complété.'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    # Activer le statut vendeur
    user.is_seller = True
    user.is_seller_pending = False
    user.role = 'seller'
    user.save()
    
    return Response({
        'message': 'Statut vendeur activé avec succès!',
        'is_seller': user.is_seller,
        'role': user.role
    })


# users/views.py - Ajoutez cette vue

# users/views.py - Correction complète

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def create_vendor_profile(request):
    """Créer un profil vendeur pour l'utilisateur"""
    user = request.user
    
    # Vérifier si un profil existe déjà
    if hasattr(user, 'vendor_profile'):
        return Response(
            {'error': 'Un profil vendeur existe déjà.'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    try:
        # 🔥 CORRECTION: Construire le nom complet manuellement
        full_name = f"{user.first_name} {user.last_name}".strip()
        if not full_name:  # Si vide, utiliser le username
            full_name = user.username or user.email.split('@')[0]
        
        # Récupérer le shop_name depuis les données de la requête
        shop_name = request.data.get('shop_name')
        if not shop_name:
            return Response(
                {'error': 'Le nom de la boutique (shop_name) est requis.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Données pour créer un profil vendeur
        profile_data = {
            'user': user,
            'shop_name': shop_name,
            'contact_name': full_name,
            'contact_email': user.email,
            'contact_phone': user.phone or '',
            'account_type': request.data.get('account_type', 'individual'),
        }
        
        # Créer le profil vendeur
        vendor_profile = VendorProfile.objects.create(**profile_data)
        
        return Response({
            'message': 'Profil vendeur créé avec succès!',
            'profile_id': vendor_profile.id,
            'shop_name': vendor_profile.shop_name,
            'contact_name': vendor_profile.contact_name,
            'is_completed': vendor_profile.is_completed,
            'next_step': 'Complétez votre profil vendeur via /api/users/vendor/profile/'
        })
        
    except Exception as e:
        import traceback
        print(f"❌ Erreur création profil vendeur: {str(e)}")
        print(traceback.format_exc())
        return Response(
            {'error': f'Erreur lors de la création du profil: {str(e)}'},
            status=status.HTTP_400_BAD_REQUEST
        )


# users/views.py - AJOUT
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def check_listing_permission(request):
    """Vérifie si l'utilisateur peut créer des annonces"""
    user = request.user
    
    can_create = user.can_create_listing()
    reasons = []
    
    if not can_create:
        if user.role != 'seller':
            reasons.append("Votre rôle n'est pas 'vendeur'")
        elif user.is_seller_pending:
            reasons.append("Votre compte vendeur est en attente de validation")
        elif not user.is_seller:
            reasons.append("Votre compte vendeur n'est pas activé")
    
    return Response({
        'can_create_listings': can_create,
        'user_role': user.role,
        'is_seller': user.is_seller,
        'is_seller_pending': user.is_seller_pending,
        'reasons': reasons,
        'next_actions': [
            "Complétez votre profil vendeur" if user.role == 'seller' and user.is_seller_pending else None,
            "Contactez l'administration pour activer votre compte vendeur" if user.role == 'seller' and not user.is_seller else None
        ]
    })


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


        
# Dans views.py
class CompleteVendorRegistrationView(APIView):
    """Compléter l'inscription vendeur après vérification OTP"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        user = request.user
        
        # Vérifier que l'utilisateur est bien un vendeur en attente
        if not user.is_seller or not user.is_seller_pending:
            return Response(
                {'error': 'Vous n\'êtes pas inscrit comme vendeur'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Récupérer les données stockées
        shop_name = request.data.get('shop_name')
        
        if not shop_name:
            return Response(
                {'error': 'Le nom de la boutique est requis'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Créer le profil vendeur
        try:
            vendor_profile = VendorProfile.objects.create(
                user=user,
                shop_name=shop_name,
                contact_name=f"{user.first_name} {user.last_name}".strip(),
                contact_email=user.email,
                contact_phone=user.phone_full,
                account_type=request.data.get('account_type', 'individual')
            )
            
            # Mettre à jour le statut de l'utilisateur
            user.is_seller_pending = False
            user.save()
            
            return Response({
                'message': 'Inscription vendeur complétée avec succès!',
                'vendor_profile': VendorProfileSerializer(vendor_profile).data,
                'is_completed': vendor_profile.is_completed
            })
            
        except Exception as e:
            return Response(
                {'error': f'Erreur lors de la création du profil vendeur: {str(e)}'},
                status=status.HTTP_400_BAD_REQUEST
            )


def create_vendor_notification(user, type, content):
    """Créer une notification pour le vendeur"""
    from notifications.models import Notification
    
    Notification.objects.create(
        user=user,
        type=type,
        content=content,
        is_read=False
    )


# users/views.py - Ajoutez cette vue

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def upgrade_to_seller(request):
    user = request.user

    can_upgrade, message = user.can_upgrade_to_seller()
    if not can_upgrade:
        return Response({'error': message}, status=400)

    shop_name = request.data.get('shop_name')
    account_type = request.data.get('account_type', 'individual')

    if not shop_name:
        return Response(
            {'error': 'Le nom de la boutique est requis.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    try:
        from django.db import transaction

        with transaction.atomic():

            vendor_profile, created = VendorProfile.objects.update_or_create(
                user=user,
                defaults={
                    'shop_name': shop_name,
                    'contact_name': user.get_full_name(),
                    'contact_email': user.email,
                    'contact_phone': user.phone_full,
                    'account_type': account_type,
                    'status': 'pending',
                    'verification_status': 'pending',
                }
            )

            user.role = 'seller'
            user.save()

        notify_admins_vendor_upgrade(user, vendor_profile)
        send_upgrade_confirmation_email(user, vendor_profile)

        return Response({
            'message': 'Votre demande de conversion en vendeur a été enregistrée.',
            'status': 'pending',
        }, status=status.HTTP_200_OK)

    except Exception as e:
        logger.error(f"Erreur lors de la conversion en vendeur: {str(e)}")
        return Response(
            {'error': 'Erreur lors de la conversion.'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


def notify_admins_vendor_upgrade(user, vendor_profile):
    """Notifier les admins d'une demande de conversion"""
    from django.core.mail import send_mail
    
    admins = User.objects.filter(
        Q(is_staff=True) | Q(is_superuser=True) | Q(role='admin')
    )
    
    subject = "🔄 Demande de conversion en vendeur"
    message = f"""
Un acheteur souhaite devenir vendeur sur la plateforme :

📝 Informations :
- Nom : {user.get_full_name()}
- Email : {user.email}
- Téléphone : {user.phone_full}
- Boutique souhaitée : {vendor_profile.shop_name}
- Compte existant depuis : {user.created_at.strftime('%d/%m/%Y')}
- Date de la demande : {timezone.now().strftime('%d/%m/%Y %H:%M')}

🔗 Pour traiter la demande : http://localhost:8000/admin/users/user/{user.id}/change/
"""
    
    for admin in admins:
        send_mail(
            subject,
            message,
            settings.DEFAULT_FROM_EMAIL,
            [admin.email],
            fail_silently=True
        )


def send_upgrade_confirmation_email(user, vendor_profile):
    """Envoyer un email de confirmation de demande de conversion"""
    subject = "📝 Demande de conversion en vendeur reçue"
    message = f"""
Bonjour {user.first_name},

Nous avons bien reçu votre demande de conversion en vendeur sur E-Sugu.

📊 **Récapitulatif de votre demande :**
- Boutique : {vendor_profile.shop_name}
- Type de compte : {vendor_profile.get_account_type_display()}
- Statut : En attente de validation

**📋 Prochaines étapes :**

1. **Complétez votre profil vendeur**  
   Connectez-vous et rendez-vous dans "Mon compte" > "Devenir vendeur" pour finaliser votre profil.

2. **Soumettez vos documents KYC**  
   - Pièce d'identité (recto/verso)
   - Justificatif de domicile
   - Si entreprise : registre de commerce

3. **Attendez la validation**  
   Notre équipe examinera votre dossier sous 24-48h.

🔗 **Accéder à votre espace :**  
{settings.FRONTEND_URL}/vendor/upgrade

Une fois votre dossier validé, vous pourrez commencer à vendre sur E-Sugu !

Pour toute question, contactez-nous à support@e-sugu.com.

L'équipe E-Sugu
"""
    send_mail(
        subject,
        message,
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
        fail_silently=True
    )


# users/views.py - Ajoutez cette vue

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def check_upgrade_status(request):
    """
    Vérifier le statut de la demande de conversion en vendeur
    """
    user = request.user
    
    response_data = {
        'is_already_seller': user.is_seller or user.role == 'seller',
        'has_vendor_profile': hasattr(user, 'vendor_profile'),
        'current_role': user.role,
    }
    
    if hasattr(user, 'vendor_profile'):
        vendor_profile = user.vendor_profile
        response_data.update({
            'shop_name': vendor_profile.shop_name,
            'verification_status': vendor_profile.verification_status,
            'kyc_submitted': vendor_profile.kyc_submitted_at is not None,
            'is_completed': vendor_profile.is_completed,
            'can_create_listing': user.can_create_listing(),
            'upgrade_status': vendor_profile.status,
            'rejection_reason': vendor_profile.kyc_rejection_reason if vendor_profile.status == 'rejected' else None,
        })
    
    # Actions recommandées
    if not response_data['is_already_seller'] and not response_data['has_vendor_profile']:
        response_data['recommended_action'] = 'upgrade'
        response_data['message'] = 'Vous pouvez demander à devenir vendeur.'
    elif response_data['has_vendor_profile'] and response_data['verification_status'] == 'pending':
        response_data['recommended_action'] = 'wait'
        response_data['message'] = 'Votre demande est en cours de traitement.'
    elif response_data['has_vendor_profile'] and response_data['verification_status'] == 'rejected':
        response_data['recommended_action'] = 'resubmit'
        response_data['message'] = 'Votre demande a été rejetée. Vous pouvez soumettre à nouveau.'
    elif response_data['is_already_seller']:
        response_data['recommended_action'] = 'dashboard'
        response_data['message'] = 'Vous êtes déjà vendeur. Accédez à votre tableau de bord.'
    
    return Response(response_data)
