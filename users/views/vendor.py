"""Espace vendeur : profil, statut, activation et droits de publication."""
from rest_framework.views import APIView
from rest_framework.decorators import api_view, permission_classes
from listings.models import Listing
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from ..models import *
from ..serializers import *
import logging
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
        'vendor_status': getattr(user.vendor_profile, 'status', None) if hasattr(user, 'vendor_profile') else None,
        'kyc_score': getattr(user.vendor_profile, 'kyc_confidence_score', 0) if hasattr(user, 'vendor_profile') else 0,
        'kyc_submitted': bool(getattr(user.vendor_profile, 'kyc_submitted_at', None)) if hasattr(user, 'vendor_profile') else False,
        'shop_name': getattr(user.vendor_profile, 'shop_name', None) if hasattr(user, 'vendor_profile') else None,
        'account_type': getattr(user.vendor_profile, 'account_type', None) if hasattr(user, 'vendor_profile') else None,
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
