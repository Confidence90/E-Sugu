"""KYC (vérification d'identité des vendeurs) : soumission par le vendeur et validation par l'administrateur (vue classe)."""
from rest_framework.views import APIView
from rest_framework.decorators import permission_classes, action
from django.utils import timezone
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from django.conf import settings
from rest_framework.parsers import MultiPartParser, FormParser
from ..models import *
from ..serializers import *
import logging
from django.core.mail import send_mail
logger = logging.getLogger(__name__)


# Vue pour la gestion KYC par l'admin
class AdminVendorKYCView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request, vendor_id=None):
        """
        Liste complète des KYC (pending / approved / rejected),
        ou ceux d'un seul vendeur via /admin/vendors/kyc/<vendor_id>/.
        """
        status_filter = request.GET.get('status')  # pending / approved / rejected / None

        qs = VendorKYCRecord.objects.select_related(
            'vendor', 'vendor_profile'
        )
        if vendor_id is not None:
            qs = qs.filter(vendor_id=vendor_id)

        if status_filter:
            qs = qs.filter(status=status_filter)

        serializer = AdminVendorKYCRecordSerializer(qs, many=True)

        return Response({
            "count": qs.count(),
            "kyc_records": serializer.data
        })
    
    def post(self, request, vendor_id=None):
        """Valider ou rejeter le KYC d'un vendeur"""
        if vendor_id is None:
            return Response(
                {'error': 'Utilisez /admin/vendors/kyc/<vendor_id>/ pour valider ou rejeter un KYC'},
                status=status.HTTP_400_BAD_REQUEST
            )
        try:
            vendor = User.objects.get(id=vendor_id, role='seller')
            
            action = request.data.get('action')  # 'approve' ou 'reject'
            reason = request.data.get('reason', '')
            
            if not hasattr(vendor, 'vendor_profile'):
                return Response(
                    {'error': 'Ce vendeur n\'a pas de profil KYC'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            vendor_profile = vendor.vendor_profile
            
            if action == 'approve':
                # Approuver le KYC
                vendor_profile.status = 'approved'
                vendor_profile.verification_status = 'verified'
                vendor_profile.verified_at = timezone.now()

                vendor.is_seller_pending = False
                vendor.is_active = True

                vendor.save()
                vendor_profile.save()
                
                # Envoyer email de confirmation
                self.send_kyc_approval_email(vendor)
                
            elif action == 'reject':
                # Rejeter le KYC
                vendor_profile.status = 'rejected'
                vendor_profile.verification_status = 'rejected'
                vendor.is_seller_pending = True
                
                # Envoyer email de rejet avec raison
                self.send_kyc_rejection_email(vendor, reason)
            else:
                return Response(
                    {'error': 'Action invalide. Utilisez "approve" ou "reject"'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            vendor.save()
            vendor_profile.save()
            
            
            # Créer une notification pour le vendeur
            self.create_vendor_notification(vendor, action, reason)
            
            return Response({
                'message': f'KYC {action}é avec succès',
                'vendor': {
                    'id': vendor.id,
                    'email': vendor.email,
                    'status': vendor_profile.status,
                    'is_seller_pending': vendor.is_seller_pending
                }
            })
            
        except User.DoesNotExist:
            return Response(
                {'error': 'Vendeur non trouvé'},
                status=status.HTTP_404_NOT_FOUND
            )
    
    def send_kyc_approval_email(self, vendor):
        """Envoyer un email d'approbation KYC"""
        subject = "✅ Votre compte vendeur a été approuvé!"
        message = f"""
Bonjour {vendor.first_name},

Nous avons le plaisir de vous informer que votre compte vendeur a été approuvé!

🎉 **Votre boutique est maintenant active!**

Vous pouvez dès maintenant :
• Ajouter vos produits
• Configurer vos méthodes de livraison
• Commencer à recevoir des commandes
• Accéder à toutes les fonctionnalités vendeur

🔗 Connectez-vous à votre espace vendeur : 
{settings.FRONTEND_URL}/vendor/dashboard

Pour toute assistance, notre équipe support est disponible.

Bienvenue dans la communauté E-Sugu!

L'équipe E-Sugu
"""
        send_mail(
            subject,
            message,
            settings.DEFAULT_FROM_EMAIL,
            [vendor.email],
            fail_silently=True
        )
    
    def send_kyc_rejection_email(self, vendor, reason):
        """Envoyer un email de rejet KYC"""
        subject = "❌ Votre compte vendeur nécessite des modifications"
        message = f"""
Bonjour {vendor.first_name},

Votre demande de création de compte vendeur nécessite des modifications.

📝 **Raison :** {reason}

🔄 **Actions requises :**
1. Connectez-vous à votre compte
2. Allez dans "Mon profil vendeur"
3. Corrigez les informations manquantes ou incorrectes
4. Soumettez à nouveau pour validation

🔗 Accéder à votre profil : 
{settings.FRONTEND_URL}/vendor/profile

Une fois les corrections effectuées, notre équipe réexaminera votre demande.

Pour toute question, contactez-nous à support@e-sugu.com.

L'équipe E-Sugu
"""
        send_mail(
            subject,
            message,
            settings.DEFAULT_FROM_EMAIL,
            [vendor.email],
            fail_silently=True
        )
    
    def create_vendor_notification(self, vendor, action, reason):
        """Créer une notification pour le vendeur"""
        from notifications.models import Notification
        
        if action == 'approve':
            content = "✅ Votre compte vendeur a été approuvé! Vous pouvez maintenant ajouter vos produits."
        else:
            content = f"❌ Votre compte vendeur nécessite des modifications. Raison: {reason}"
        
        Notification.objects.create(
            user=vendor,
            type='vendor_kyc',
            content=content,
            is_read=False
        )


class VendorKYCSumbitView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        user = request.user

        if user.role != "seller":
            return Response({"error": "Accès réservé aux vendeurs"}, status=403)

        profile = user.vendor_profile

        serializer = VendorKYCSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data

        # 🔥 Créer un enregistrement KYC IMMUTABLE
        kyc_record = VendorKYCRecord.objects.create(
            vendor=user,
            vendor_profile=profile,
            id_type=data.get('id_type'),
            id_number=data.get('id_number'),
            id_front_image=data.get('id_front_image'),
            id_back_image=data.get('id_back_image'),
            selfie_with_id=data.get('selfie_with_id'),        
            proof_of_address=data.get('proof_of_address'),
            business_registration=data.get('business_registration'),
            status='pending',
        )

        # Mettre à jour le statut courant du vendeur
        profile.status = 'pending'
        profile.verification_status = 'pending'
        profile.kyc_submitted_at = timezone.now()
        profile.save()

        user.is_seller_pending = True
        user.save()

        return Response({
            "message": "KYC soumis avec succès.",
            "verification_status": "pending",
            "kyc_record_id": kyc_record.id
        }, status=201)
