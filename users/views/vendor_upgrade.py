"""Passage d'un compte acheteur en compte vendeur (demande, notifications, suivi)."""
from rest_framework.decorators import api_view, permission_classes
from django.db import transaction
from django.utils import timezone
from django.db.models import Q
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from django.conf import settings
from ..models import *
from ..serializers import *
import logging
from django.core.mail import send_mail
logger = logging.getLogger(__name__)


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
