"""Vérification d'identité (KYC) des vendeurs : soumission, revue admin et e-mails associés."""
from rest_framework.views import APIView
from rest_framework.decorators import api_view, permission_classes, action
from django.utils import timezone
from rest_framework.permissions import IsAdminUser
from commandes.models import Order
from listings.models import Listing
from django.db.models import Avg, Q
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from django.conf import settings
from rest_framework.parsers import MultiPartParser, FormParser
from ..models import *
from ..serializers import *
import logging
from django.core.mail import send_mail
from .vendor import create_vendor_notification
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


@api_view(['GET'])
@permission_classes([IsAdminUser])
def admin_kyc_dashboard(request):
    """Dashboard de gestion KYC pour les admins"""
    # Statistiques KYC
    total_vendors = User.objects.filter(role='seller').count()
    pending_kyc = User.objects.filter(
        role='seller',
        vendor_profile__verification_status='pending',
        vendor_profile__kyc_submitted_at__isnull=False
    ).count()
    
    approved_kyc = User.objects.filter(
        role='seller',
        vendor_profile__verification_status='verified'
    ).count()
    
    rejected_kyc = User.objects.filter(
        role='seller',
        vendor_profile__verification_status='rejected'
    ).count()
    
    # Vendeurs récents avec KYC soumis
    recent_kyc_submissions = User.objects.filter(
        role='seller',
        vendor_profile__kyc_submitted_at__isnull=False
    ).order_by('-vendor_profile__kyc_submitted_at')[:5]
    
    recent_data = []
    for vendor in recent_kyc_submissions:
        recent_data.append({
            'id': vendor.id,
            'name': vendor.get_full_name(),
            'shop_name': vendor.vendor_profile.shop_name,
            'submitted_at': vendor.vendor_profile.kyc_submitted_at,
            'kyc_score': vendor.vendor_profile.kyc_confidence_score,
            'status': vendor.vendor_profile.verification_status
        })
    
    return Response({
        'stats': {
            'total_vendors': total_vendors,
            'pending_kyc': pending_kyc,
            'approved_kyc': approved_kyc,
            'rejected_kyc': rejected_kyc,
            'approval_rate': round((approved_kyc / total_vendors * 100), 1) if total_vendors > 0 else 0
        },
        'recent_submissions': recent_data,
        'quick_actions': [
            {
                'label': 'Voir tous les KYC en attente',
                'url': '/api/users/admin/vendors/kyc/?status=pending',
                'count': pending_kyc
            },
            {
                'label': 'Voir les KYC rejetés',
                'url': '/api/users/admin/vendors/kyc/?status=rejected',
                'count': rejected_kyc
            }
        ]
    })


@api_view(['GET'])
@permission_classes([IsAdminUser])
def admin_vendor_kyc_list(request):
    """Liste des KYC vendeurs pour l'admin"""
    try:
        # Filtrer les vendeurs avec KYC soumis
        vendors_with_kyc = VendorProfile.objects.filter(
            kyc_submitted_at__isnull=False
        ).select_related('user')
        
        # Filtres
        kyc_status = request.GET.get('kyc_status')
        if kyc_status:
            if kyc_status == 'pending':
                vendors_with_kyc = vendors_with_kyc.filter(
                    verification_status='pending'
                )
            elif kyc_status == 'verified':
                vendors_with_kyc = vendors_with_kyc.filter(
                    verification_status='verified'
                )
            elif kyc_status == 'rejected':
                vendors_with_kyc = vendors_with_kyc.filter(
                    verification_status='rejected'
                )
        
        account_type = request.GET.get('account_type')
        if account_type:
            vendors_with_kyc = vendors_with_kyc.filter(account_type=account_type)
        
        search = request.GET.get('search')
        if search:
            vendors_with_kyc = vendors_with_kyc.filter(
                Q(user__email__icontains=search) |
                Q(shop_name__icontains=search) |
                Q(user__first_name__icontains=search) |
                Q(user__last_name__icontains=search)
            )
        
        # Trier par date de soumission (les plus récents d'abord)
        vendors_with_kyc = vendors_with_kyc.order_by('-kyc_submitted_at')
        
        # Pagination
        page = int(request.GET.get('page', '1'))
        page_size = int(request.GET.get('page_size', '20'))
        start_index = (page - 1) * page_size
        end_index = start_index + page_size
        
        paginated_vendors = vendors_with_kyc[start_index:end_index]
        
        # Serializer
        serializer = AdminVendorKYCSerializer(
            paginated_vendors,
            many=True,
            context={'request': request}
        )
        
        data = {
            'count': vendors_with_kyc.count(),
            'page': page,
            'page_size': page_size,
            'total_pages': (vendors_with_kyc.count() + page_size - 1) // page_size,
            'results': serializer.data
        }
        
        return Response(data)
        
    except Exception as e:
        logger.error(f"Erreur dans admin_vendor_kyc_list: {str(e)}")
        return Response(
            {'error': 'Erreur lors du chargement des KYC'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([IsAdminUser])
def admin_vendor_kyc_detail(request, vendor_id):
    """Détails du KYC d'un vendeur spécifique"""
    try:
        vendor_profile = VendorProfile.objects.select_related('user').get(
            user_id=vendor_id
        )
        
        serializer = AdminVendorKYCSerializer(
            vendor_profile,
            context={'request': request}
        )
        
        # Ajouter des informations supplémentaires
        response_data = serializer.data
        
        # Statistiques du vendeur
        from listings.models import Listing
        from commandes.models import Order
        
        total_products = Listing.objects.filter(user=vendor_profile.user).count()
        total_orders = Order.objects.for_seller(vendor_profile.user).completed().count()
        
        response_data['vendor_stats'] = {
            'total_products': total_products,
            'total_orders': total_orders,
            'account_age_days': (timezone.now() - vendor_profile.user.created_at).days
        }
        
        return Response(response_data)
        
    except VendorProfile.DoesNotExist:
        return Response(
            {'error': 'Profil vendeur non trouvé'},
            status=status.HTTP_404_NOT_FOUND
        )
    except Exception as e:
        logger.error(f"Erreur dans admin_vendor_kyc_detail: {str(e)}")
        return Response(
            {'error': f'Erreur: {str(e)}'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['POST'])
@permission_classes([IsAdminUser])
def admin_approve_vendor_kyc(request, vendor_id):
    """Approuver le KYC d'un vendeur (avec historisation complète)"""
    try:
        vendor_profile = VendorProfile.objects.select_related('user').get(user_id=vendor_id)
        user = vendor_profile.user

        # 🔎 Récupérer le dernier KYC soumis
        kyc_record = vendor_profile.kyc_history.filter(status='pending').order_by('-submitted_at').first()

        if not kyc_record:
            return Response(
                {'error': 'Aucune soumission KYC en attente pour ce vendeur'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # 🔐 Vérifier que le KYC est complet
        # 🔐 Vérifier que le KYC est complet (sur le record, pas le profile)
        if not kyc_record.is_complete():
            return Response(
                {'error': 'Documents KYC incomplets'},
                status=status.HTTP_400_BAD_REQUEST
            )


        # ✅ Mettre à jour l’historique
        kyc_record.status = 'approved'
        kyc_record.reviewed_at = timezone.now()
        kyc_record.reviewed_by = request.user
        kyc_record.confidence_score = (
            30 if kyc_record.id_front_image else 0 +
            20 if kyc_record.id_back_image else 0 +
            25 if kyc_record.proof_of_address else 0 +
            25 if kyc_record.business_registration else 0
        )
        kyc_record.save()

        # ✅ Mettre à jour l’état courant du vendeur
        vendor_profile.id_type = kyc_record.id_type
        vendor_profile.id_number = kyc_record.id_number
        vendor_profile.id_front_image = kyc_record.id_front_image
        vendor_profile.id_back_image = kyc_record.id_back_image
        vendor_profile.selfie_with_id = kyc_record.selfie_with_id
        vendor_profile.proof_of_address = kyc_record.proof_of_address
        vendor_profile.business_registration = kyc_record.business_registration
        vendor_profile.status = 'approved'
        vendor_profile.verification_status = 'verified'
        vendor_profile.verified_at = timezone.now()
        vendor_profile.kyc_reviewed_at = timezone.now()
        vendor_profile.kyc_reviewed_by = request.user
        vendor_profile.save()

        user.is_seller = True
        user.role = 'seller'
        user.is_seller_pending = False
        user.is_active = True
        user.is_verified = True
        user.save()

        # 📧 Email + 🔔 Notification
        send_kyc_approval_email(user, vendor_profile)
        create_vendor_notification(
            user,
            'kyc_approved',
            '✅ Votre KYC a été approuvé ! Votre compte vendeur est maintenant actif.'
        )

        return Response({
            'message': 'KYC approuvé avec succès',
            'vendor': {
                'message': 'KYC approuvé avec succès',
            'vendor_id': user.id,
            'kyc_record_id': kyc_record.id,
            'is_seller' : user.is_seller,
            'role' : user.role
            },
            
        })

    except VendorProfile.DoesNotExist:
        return Response(
            {'error': 'Profil vendeur non trouvé'},
            status=status.HTTP_404_NOT_FOUND
        )
    except Exception as e:
        logger.exception("Erreur dans admin_approve_vendor_kyc")
        return Response(
            {'error': 'Erreur interne serveur'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['POST'])
@permission_classes([IsAdminUser])
def admin_reject_vendor_kyc(request, vendor_id):
    """Rejeter le KYC d'un vendeur"""
    try:
        vendor_profile = VendorProfile.objects.get(user_id=vendor_id)

        # Vérifier que le KYC est en attente
        if vendor_profile.verification_status != 'pending':
            return Response(
                {'error': f'Le KYC est déjà {vendor_profile.verification_status}'},
                status=status.HTTP_400_BAD_REQUEST
            )

        reason = request.data.get('reason', 'Documents non conformes')

        # Mettre à jour le statut
        vendor_profile.status = 'rejected'
        vendor_profile.verification_status = 'rejected'
        vendor_profile.verified_at = None
        vendor_profile.kyc_reviewed_at = timezone.now()
        vendor_profile.kyc_reviewed_by = request.user
        vendor_profile.kyc_rejection_reason = reason  # si tu as ce champ

        # Mettre à jour l'utilisateur
        user = vendor_profile.user
        user.is_seller_pending = False
        user.is_active = False  # optionnel selon ta logique métier

        vendor_profile.save()
        user.save()

        # Email
        send_kyc_rejection_email(user, vendor_profile, reason)

        # Notification
        create_vendor_notification(
            user,
            'kyc_rejected',
            f'❌ Votre KYC a été rejeté : {reason}'
        )

        return Response({
            'message': 'KYC rejeté avec succès',
            'vendor': {
                'id': user.id,
                'email': user.email,
                'shop_name': vendor_profile.shop_name,
                'status': vendor_profile.status,
                'verification_status': vendor_profile.verification_status,
                'rejection_reason': reason
            }
        })

    except VendorProfile.DoesNotExist:
        return Response(
            {'error': 'Profil vendeur non trouvé'},
            status=status.HTTP_404_NOT_FOUND
        )
    except Exception as e:
        logger.error(f"Erreur dans admin_reject_vendor_kyc: {str(e)}")
        return Response(
            {'error': f'Erreur: {str(e)}'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([IsAdminUser])
def admin_kyc_stats(request):
    """Statistiques des KYC"""
    try:
        total_vendors = User.objects.filter(role='seller').count()
        
        kyc_stats = {
            'total_submitted': VendorProfile.objects.filter(
                kyc_submitted_at__isnull=False
            ).count(),
            'pending_review': VendorProfile.objects.filter(
                verification_status='pending',
                kyc_submitted_at__isnull=False
            ).count(),
            'approved': VendorProfile.objects.filter(
                verification_status='verified'
            ).count(),
            'rejected': VendorProfile.objects.filter(
                verification_status='rejected'
            ).count(),
            'today_submissions': VendorProfile.objects.filter(
                kyc_submitted_at__date=timezone.now().date()
            ).count(),
            'avg_kyc_score': VendorProfile.objects.filter(
                kyc_confidence_score__gt=0
            ).aggregate(Avg('kyc_confidence_score'))['kyc_confidence_score__avg'] or 0,
        }
        
        # Distribution par type de compte
        account_type_stats = {
            'individual': VendorProfile.objects.filter(
                kyc_submitted_at__isnull=False,
                account_type='individual'
            ).count(),
            'company': VendorProfile.objects.filter(
                kyc_submitted_at__isnull=False,
                account_type='company'
            ).count()
        }
        
        return Response({
            'overview': kyc_stats,
            'account_type_distribution': account_type_stats,
            'total_vendors': total_vendors
        })
        
    except Exception as e:
        logger.error(f"Erreur dans admin_kyc_stats: {str(e)}")
        return Response(
            {'error': 'Erreur lors du calcul des statistiques'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


# Fonctions utilitaires
def send_kyc_approval_email(user, vendor_profile):
    """Envoyer un email d'approbation KYC"""
    subject = "✅ Votre compte vendeur a été approuvé!"
    message = f"""
Bonjour {user.first_name},

Félicitations ! Votre dossier KYC a été examiné et approuvé.

🎉 **Votre compte vendeur est maintenant actif !**

📊 Informations :
- Boutique : {vendor_profile.shop_name}
- Score KYC : {vendor_profile.kyc_confidence_score}/100
- Date d'approbation : {timezone.now().strftime('%d/%m/%Y %H:%M')}

Vous pouvez désormais :
• Ajouter vos produits
• Configurer vos méthodes de livraison
• Commencer à vendre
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
        [user.email],
        fail_silently=True
    )


def send_kyc_rejection_email(user, vendor_profile, reason):
    """Envoyer un email de rejet KYC"""
    subject = "❌ Votre KYC nécessite des modifications"
    message = f"""
Bonjour {user.first_name},

Votre dossier KYC nécessite des corrections avant validation.

📝 **Raison du rejet :** 
{reason}

🔄 **Actions requises :**
1. Connectez-vous à votre compte
2. Allez dans "Mon profil vendeur"
3. Corrigez les informations manquantes ou incorrectes
4. Soumettez à nouveau pour validation

📊 Informations actuelles :
- Boutique : {vendor_profile.shop_name}
- Score KYC actuel : {vendor_profile.kyc_confidence_score}/100

🔗 Accéder à votre profil : 
{settings.FRONTEND_URL}/vendor/profile

Une fois les corrections effectuées, notre équipe réexaminera votre dossier.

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
