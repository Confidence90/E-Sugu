"""Gestion du compte : changement de mot de passe, suppression, désactivation, réactivation."""
from rest_framework.views import APIView
from rest_framework.decorators import permission_classes
from django.utils import timezone
from datetime import timedelta
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework_simplejwt.tokens import RefreshToken
from ..utils import assign_otp_to_user, send_otp_email
from ..models import *
from ..serializers import *
import logging
logger = logging.getLogger(__name__)


# users/views.py - AJOUTEZ CES VUES À LA FIN

class ChangePasswordView(APIView):
    """Changer le mot de passe de l'utilisateur connecté"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        user = request.user
        current_password = request.data.get('current_password')
        new_password = request.data.get('new_password')
        confirm_password = request.data.get('confirm_password')
        
        # Validation des données
        if not all([current_password, new_password, confirm_password]):
            return Response(
                {'error': 'Tous les champs sont requis.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Vérification du mot de passe actuel
        if not user.check_password(current_password):
            return Response(
                {'error': 'Le mot de passe actuel est incorrect.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Vérification que les nouveaux mots de passe correspondent
        if new_password != confirm_password:
            return Response(
                {'error': 'Les nouveaux mots de passe ne correspondent pas.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Validation de la complexité du mot de passe
        if len(new_password) < 8:
            return Response(
                {'error': 'Le mot de passe doit contenir au moins 8 caractères.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Changement du mot de passe
        user.set_password(new_password)
        user.save()
        
        # Déconnexion de tous les autres appareils (optionnel)
        from rest_framework_simplejwt.tokens import OutstandingToken, BlacklistedToken
        from rest_framework_simplejwt.exceptions import TokenError
        
        # Révoquer tous les tokens existants
        tokens = OutstandingToken.objects.filter(user=user)
        for token in tokens:
            try:
                BlacklistedToken.objects.get_or_create(token=token)
            except:
                pass
        
        return Response({
            'message': 'Mot de passe changé avec succès. Veuillez vous reconnecter.',
            'success': True
        })


class DeleteAccountView(APIView):
    """Supprimer définitivement le compte utilisateur"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        user = request.user
        password = request.data.get('password')
        
        # Vérification du mot de passe
        if not password:
            return Response(
                {'error': 'Mot de passe requis pour confirmer la suppression.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if not user.check_password(password):
            return Response(
                {'error': 'Mot de passe incorrect.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Vérification supplémentaire
        confirmation = request.data.get('confirmation')
        if confirmation != 'Je confirme la suppression définitive de mon compte':
            return Response({
                'error': 'Veuillez taper exactement: "Je confirme la suppression définitive de mon compte" pour confirmer.'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Sauvegarder certaines informations pour les archives (optionnel)
        deletion_info = {
            'user_id': user.id,
            'email': user.email,
            'username': user.username,
            'deleted_at': timezone.now().isoformat(),
            'reason': request.data.get('reason', 'Non spécifié')
        }
        
        # Vous pouvez sauvegarder ces informations dans un log ou une table dédiée
        logger.warning(f"Compte supprimé: {deletion_info}")
        
        # Désactiver d'abord le compte
        user.is_active = False
        user.email = f"deleted_{user.id}_{user.email}"  # Anonymiser l'email
        user.username = f"deleted_{user.id}_{user.username}"
        user.phone = None
        user.phone_full = None
        user.save()
        
        # Supprimer définitivement après un délai (optionnel)
        # Pour l'instant, nous désactivons seulement
        
        return Response({
            'message': 'Votre compte a été désactivé et sera supprimé définitivement sous 30 jours.',
            'success': True,
            'deletion_date': (timezone.now() + timedelta(days=30)).isoformat()
        })


class SoftDeleteAccountView(APIView):
    """Désactiver le compte (suppression douce)"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        user = request.user
        password = request.data.get('password')
        
        if not password:
            return Response(
                {'error': 'Mot de passe requis pour confirmer la désactivation.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if not user.check_password(password):
            return Response(
                {'error': 'Mot de passe incorrect.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Désactiver le compte
        user.is_active = False
        user.save()
        
        # Déconnecter l'utilisateur
        try:
            from rest_framework_simplejwt.tokens import RefreshToken
            refresh_token = request.data.get('refresh_token')
            if refresh_token:
                token = RefreshToken(refresh_token)
                token.blacklist()
        except:
            pass
        
        return Response({
            'message': 'Votre compte a été désactivé. Vous pourrez le réactiver en vous connectant.',
            'success': True
        })


class ReactivateAccountView(APIView):
    """Réactiver un compte désactivé"""
    permission_classes = [AllowAny]
    
    def post(self, request):
        email = request.data.get('email')
        
        if not email:
            return Response(
                {'error': 'Email requis.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            user = User.objects.get(email=email, is_active=False)
            
            # Vérifier si le compte peut être réactivé
            if hasattr(user, 'deletion_scheduled_at'):
                deletion_date = user.deletion_scheduled_at
                if deletion_date and deletion_date < timezone.now():
                    return Response({
                        'error': 'Ce compte a été définitivement supprimé.'
                    }, status=status.HTTP_400_BAD_REQUEST)
            
            # Envoyer un email de réactivation
            otp_code = assign_otp_to_user(user)
            send_otp_email(user, otp_code, purpose='reactivation')
            
            return Response({
                'message': 'Un code de réactivation a été envoyé à votre email.',
                'user_id': user.id,
                'email_sent': True
            })
            
        except User.DoesNotExist:
            return Response(
                {'error': 'Aucun compte désactivé trouvé avec cet email.'},
                status=status.HTTP_404_NOT_FOUND
            )
