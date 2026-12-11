"""Inscription, vérification OTP, connexion/déconnexion, profil et mot de passe oublié."""
from rest_framework.views import APIView
from rest_framework.decorators import api_view, permission_classes
from django.utils import timezone
from django.db.models import Q
from django.utils.http import urlsafe_base64_decode
from django.utils.encoding import smart_str
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from rest_framework.response import Response
from rest_framework import status, permissions
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.generics import GenericAPIView
from django.conf import settings
from ..utils import assign_otp_to_user, send_otp_email, verify_otp
from rest_framework.parsers import MultiPartParser, FormParser
from ..models import *
from ..serializers import *
from rest_framework.throttling import AnonRateThrottle
import logging
from django.core.mail import send_mail
logger = logging.getLogger(__name__)


# 🚀 Créer un compte utilisateur
#@csrf_exempt
class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        data = request.data
        is_google_signup = data.get('is_google', False)

        logger.info("🔍 Données d'inscription reçues: %s", data)
        
        # Normaliser l'email
        if 'email' in data:
            data['email'] = data['email'].lower().strip()
            logger.info("📧 Email normalisé: %s", data['email'])

        serializer = UserSerializer(data=data)
        
        if serializer.is_valid():
            logger.info("✅ Validation serializer réussie")
            user = serializer.save()

            # 🔥 CORRECTION: Gestion correcte du statut vendeur
            is_seller = data.get('is_seller', False)
            
            logger.info("👤 Statut vendeur demandé: %s", is_seller)
            
            if is_seller:
                # Si l'utilisateur s'inscrit comme vendeur
                user.is_seller = True
                user.is_seller_pending = True  # En attente de vérification
                user.role = 'seller'  # 🔥 IMPORTANT: Définir le rôle
                logger.info("✅ Utilisateur inscrit comme vendeur: %s", user.email)
            else:
                user.role = 'buyer'  # 🔥 Définir le rôle par défaut
                logger.info("✅ Utilisateur inscrit comme acheteur: %s", user.email)
            
            user.save()
            
            logger.info("💾 Utilisateur sauvegardé avec succès. ID: %s, Email: %s, Role: %s, is_seller: %s", 
                       user.id, user.email, user.role, user.is_seller)

            if is_google_signup:
                # Inscription Google : bypass OTP
                user.is_verified = True
                user.save()
                refresh = RefreshToken.for_user(user)
                return Response({
                    "access": str(refresh.access_token),
                    "refresh": str(refresh),
                    "message": "Inscription via Google réussie ✅"
                }, status=status.HTTP_201_CREATED)

            else:
                # Inscription classique : OTP requis
                try:
                    otp_code = assign_otp_to_user(user)
                    send_otp_email(user, otp_code)
                except Exception as e:
                    logger.exception("❌ Erreur lors de l'envoi OTP pour l'utilisateur %s", user.email)
                    user.delete()
                    return Response({
                        "error": f"Échec d'envoi du code OTP : {str(e)}"
                    }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

                return Response({
                    "user_id": user.id,
                    "message": "Inscription réussie. Vérifiez votre boîte email pour l'OTP ✉️",
                    "is_seller": user.is_seller,
                    "is_seller_pending": user.is_seller_pending,
                    "role": user.role,
                    "email": user.email
                }, status=status.HTTP_201_CREATED)
        else:
            logger.error("❌ Erreur de validation serializer: %s", serializer.errors)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# Inscription acheteur (utilisateur normal)
class BuyerRegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = BuyerRegistrationSerializer(data=request.data)
        
        if serializer.is_valid():
            user = serializer.save()
            
            # Envoyer OTP pour vérification
            otp_code = assign_otp_to_user(user)
            send_otp_email(user, otp_code)
            
            return Response({
                "user_id": user.id,
                "message": "Inscription réussie. Vérifiez votre email pour le code OTP.",
                "role": user.role,
                "email": user.email
            }, status=status.HTTP_201_CREATED)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# Inscription vendeur
class VendorRegisterView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    def post(self, request):
        serializer = VendorRegistrationSerializer(data=request.data)
        
        if serializer.is_valid():
            user = serializer.save()
            
            # Envoyer OTP différent pour les vendeurs
            otp_code = assign_otp_to_user(user, is_vendor=True)
            send_otp_email(user, otp_code)
            
            # Créer une notification pour les admins
            self.notify_admins_vendor_registration(user)
            
            return Response({
                "user_id": user.id,
                "message": "Inscription vendeur réussie. Vérifiez votre email pour le code OTP.",
                "role": user.role,
                "is_seller_pending": user.is_seller_pending,
                "email": user.email,
                "requires_kyc": True,
                "next_steps": ["Vérification OTP", "Compléter le profil KYC"]
            }, status=status.HTTP_201_CREATED)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def notify_admins_vendor_registration(self, vendor):
        """Notifier les admins d'une nouvelle inscription vendeur"""
        from django.core.mail import send_mail
        from django.conf import settings
        
        admins = User.objects.filter(
            Q(is_staff=True) | Q(is_superuser=True) | Q(role='admin')
        )
        
        for admin in admins:
            subject = "🛍️ Nouvelle inscription vendeur en attente"
            message = f"""
Un nouveau vendeur s'est inscrit sur la plateforme :

📝 Informations :
- Nom : {vendor.get_full_name()}
- Email : {vendor.email}
- Téléphone : {vendor.phone_full}
- Boutique : {vendor.vendor_profile.shop_name if hasattr(vendor, 'vendor_profile') else 'Non spécifié'}
- Date : {timezone.now().strftime('%d/%m/%Y %H:%M')}

🔗 Pour valider le KYC : http://localhost:8000/admin/users/user/{vendor.id}/change/
"""
            send_mail(
                subject,
                message,
                settings.DEFAULT_FROM_EMAIL,
                [admin.email],
                fail_silently=True
            )


# ✅ Vérifier le code OTP
#@csrf_exempt
#class VerifyUserOTP(GenericAPIView):
  #  permission_classes = [AllowAny]

  #  def post(self, request):
 #       otpcode = request.data.get('otp')
 #       email = request.data.get('email')
 #       logger.debug("Vérification OTP pour email: %s, code: %s", email, otpcode)
 #       if not otpcode:
 #           return Response({'message': 'Code OTP requis'}, status=status.HTTP_400_BAD_REQUEST)
 #       if not email:
 #           return Response({'message': 'Email requis'}, status=status.HTTP_400_BAD_REQUEST)
 #       try:
 #           otp_obj = OneTimePassword.objects.get(code=otpcode, user__email=email)
 #           user = otp_obj.user

#            is_valid, message = verify_otp(user, otpcode)

 #           if is_valid:
 #               user.is_active = True
 #               user.save()
 #               otp_obj.delete()
#                return Response({'message': 'Email vérifié avec succès.'}, status=status.HTTP_200_OK)
#
 #           return Response({'message': message}, status=status.HTTP_400_BAD_REQUEST)
     
 #       except OneTimePassword.DoesNotExist:
 #           return Response({'message': 'Code invalide ou expiré.'}, status=status.HTTP_404_NOT_FOUND)
        

class VerifyUserOTP(GenericAPIView):
    permission_classes = [AllowAny]

    def post(self, request):
        otpcode = request.data.get('otp')
        email = request.data.get('email')

        if not otpcode or not email:
            return Response(
                {'message': 'Code OTP et email requis'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            user = User.objects.get(email=email.lower().strip())
            is_valid, message = verify_otp(user, otpcode)

            if not is_valid:
                return Response({'message': message}, status=status.HTTP_400_BAD_REQUEST)

            user.is_active = True
            user.is_verified = True
            user.save()

            requires_kyc = (
                user.role == 'seller'
                and (
                    not hasattr(user, 'vendor_profile')
                    or user.vendor_profile.status != 'approved'
                    or user.vendor_profile.verification_status != 'verified'
                )
            )

            if user.role == 'seller':
                self.send_vendor_welcome_email(user)

            return Response({
                'message': 'Email vérifié avec succès.',
                'role': user.role,
                'requires_kyc': requires_kyc,
                'can_create_listing': user.can_create_listing()
            }, status=status.HTTP_200_OK)

        except User.DoesNotExist:
            return Response(
                {'message': 'Utilisateur non trouvé.'},
                status=status.HTTP_404_NOT_FOUND
            )

    
    def send_vendor_welcome_email(self, vendor):
        """Envoyer un email de bienvenue spécial pour les vendeurs"""
        subject = "🎉 Bienvenue sur E-Sugu - Votre compte vendeur est créé!"
        message = f"""
Bonjour {vendor.first_name},

Félicitations! Votre compte vendeur a été créé avec succès.

📋 Prochaines étapes :
1. Complétez votre profil KYC dans votre espace vendeur
2. Téléchargez vos documents d'identité
3. Configurez vos méthodes de paiement
4. Commencez à ajouter vos produits

⏳ Votre compte sera activé après validation KYC par notre équipe.
Vous recevrez une notification par email une fois validé.

🔗 Accédez à votre espace vendeur : {settings.FRONTEND_URL}/vendor/dashboard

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


# 🔐 Login
#@csrf_exempt
class LoginView(GenericAPIView):
    serializer_class = LoginSerializer
    permission_classes = [AllowAny]
    throttle_classes = [AnonRateThrottle]  # Protection contre les attaques brute force

    def post(self, request):
        logger.debug("Requête de connexion: %s ",  request.data)
        serializer = self.serializer_class(data=request.data, context={'request': request})
        
        try:
            serializer.is_valid(raise_exception=True)
            data = serializer.validated_data
            user = data["user"]
            
            # Log de la connexion réussie
            logger.info(f"User {user.email} logged in successfully", extra={
                'user_id': user.id,
                'ip': request.META.get('REMOTE_ADDR')
            })
            
            return Response({
                "access": data["access_token"],
                "refresh": data["refresh_token"],
                "email": data["email"],
                'full_name': data["full_name"]
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            # Log des échecs de connexion
            logger.warning(f"Login failed for email {request.data.get('email')}: {str(e)}", extra={
                'ip': request.META.get('REMOTE_ADDR')
            })
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


# 🚪 Logout

class LogoutView(GenericAPIView):
    serializer_class=LogoutSerializer
    permission_classes=[IsAuthenticated]

    def post(self, request):
            # 🔥 CORRECTION: Ajouter un log pour voir qui appelle logout
            logger.info(f"🚨 LOGOUT APPELÉ pour {request.user.email} - Headers: {dict(request.headers)}")
            
            # 🔥 CORRECTION: Vérifier si c'est un appel depuis Google login
            referer = request.headers.get('Referer', '')
            user_agent = request.headers.get('User-Agent', '')
            
            if 'google' in referer.lower() or 'accounts.google.com' in referer:
                logger.warning(f"⚠️ Tentative de logout depuis Google - Bloquée pour {request.user.email}")
                return Response({'message': 'Logout non autorisé depuis Google login'}, status=status.HTTP_403_FORBIDDEN)
            
            serializer = self.get_serializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            
            return Response({'message': 'Déconnexion réussie ✅'}, status=status.HTTP_200_OK)


# 🔁 Rafraîchir le token
#@csrf_exempt
class RefreshTokenView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        logger.debug("Requête de rafraîchissement: %s", request.data)
        try:
            refresh_token = request.data.get('refresh_token')
            refresh = RefreshToken(refresh_token)
            return Response({
                'access_token': str(refresh.access_token),
                'refresh_token': str(refresh)
            }, status=status.HTTP_200_OK)
        except Exception:
            return Response({'error': 'Token invalide'}, status=status.HTTP_401_UNAUTHORIZED)


class ProfileView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]
    
    def get(self, request):
        serializer = UserProfileSerializer(request.user)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def put(self, request):
        logger.info(f"Mise à jour profil pour {request.user.email}", extra={'user_id': request.user.id})
        serializer = UserProfileSerializer(request.user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class RequestResetPasswordAPIView(GenericAPIView):
    serializer_class = RequestResetPasswordAPISerializer
    permission_classes = [AllowAny]

    def post(self, request):
        logger.debug("🚀 Requête de réinitialisation reçue: %s", request.data)
        serializer = self.get_serializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        
        logger.info("✅ Validation réussie, envoi de l'email...")
        
        # ✅ CORRECTION : Appeler save() pour déclencher l'envoi d'email
        serializer.save()
        
        logger.info("✅ Processus de réinitialisation terminé avec succès")
        
        return Response(
            {'message': "Un lien vous a été envoyé à votre boîte email pour réinitialiser votre mot de passe."},
            status=status.HTTP_200_OK
        )


class ConfirmResetPasswordWithOTPAPIView(GenericAPIView):
    def post(self, request):
        logger.debug("Réinitialisation OTP: %s", request.data)
        identifier = request.data.get('identifier')
        otp_code = request.data.get('otp_code')
        new_password = request.data.get('new_password')

        if not all([identifier, otp_code, new_password]):
            return Response({'error': 'Tous les champs sont requis.'}, status=400)

        try:
            user = User.objects.get(phone_full=identifier) if identifier.startswith('+') else User.objects.get(email=identifier)
        except User.DoesNotExist:
            return Response({'error': 'Utilisateur introuvable.'}, status=404)

        is_valid, message = verify_otp(user, otp_code)
        if not is_valid:
            return Response({'error': message}, status=400)

        user.set_password(new_password)
        user.save()
        OneTimePassword.objects.filter(user=user, code=otp_code).delete()
        return Response({'message': 'Mot de passe réinitialisé avec succès.'}, status=200)


    

class ConfirmResetPasswordLinkAPIView(GenericAPIView):
    def get(self, request, uidb64, token):
        try:
            user_id = smart_str(urlsafe_base64_decode(uidb64))
            user = User.objects.get(id=user_id)

            if not PasswordResetTokenGenerator().check_token(user, token):
                return Response({'message': 'Le token est invalide ou expiré'}, status=status.HTTP_401_UNAUTHORIZED)

            return Response({
                'success': True,
                'message': 'Token valide. Veuillez soumettre votre nouveau mot de passe.',
                'uidb64': uidb64,
                'token': token
            }, status=status.HTTP_200_OK)

        except Exception as e:
            logger.error(f"Erreur validation token: {e}")
            return Response({'message': 'Le token est invalide ou expiré'}, status=status.HTTP_401_UNAUTHORIZED)


class SetNewPassword(GenericAPIView):
    serializer_class = SetNewPasswordSerializer
    permission_classes = [AllowAny]

    def patch(self, request):
        logger.info("Réinitialisation de mot de passe", extra={'data': request.data})
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({'message': 'Mot de passe modifié avec succès 👍'}, status=status.HTTP_200_OK)


class TestAuthenticationView(GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request):
        return Response({
            'message': 'Authentifié avec succès',
            'user': {
                'id': request.user.id,
                'email': request.user.email
            }
        })


#@csrf_exempt 
class ResendOTPView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get("email")
        
        # Validation de l'email requis
        if not email:
            return Response({"message": "L'email est requis."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            # Vérification de l'existence de l'utilisateur par son email
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return Response({"message": "Aucun utilisateur trouvé avec cet email."}, status=status.HTTP_404_NOT_FOUND)

        # Génération d'un nouveau code OTP et assignation à l'utilisateur
        new_code = assign_otp_to_user(user)

        # Envoi du code OTP par email
        send_otp_email(user, new_code)

        return Response({"message": "Un nouveau code OTP a été envoyé à votre adresse email."}, status=status.HTTP_200_OK)


        
@api_view(['POST'])
@permission_classes([AllowAny])
def check_email_exists(request):
    """Vérifier si un email existe déjà"""
    email = request.data.get('email', '').lower().strip()
    
    if not email:
        return Response({'error': 'Email requis'}, status=status.HTTP_400_BAD_REQUEST)
    
    exists = User.objects.filter(email=email).exists()
    
    return Response({
        'email': email,
        'exists': exists,
        'message': 'Email déjà utilisé' if exists else 'Email disponible'
    })
