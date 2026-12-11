"""Serializers d'authentification : inscription acheteur, connexion, déconnexion et mots de passe."""
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from ..models import *
import logging
from django.utils.encoding import force_bytes
from django.contrib.auth import authenticate
from rest_framework_simplejwt.tokens import RefreshToken, TokenError
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_str
from ..utils import *
from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
import time
logger = logging.getLogger(__name__)


class UserSerializer(serializers.ModelSerializer):
    password2 = serializers.CharField(max_length=128, min_length=8, write_only=True)
    
    class Meta:
        model = User
        fields = ['id','first_name','last_name', 'username', 'email', 'country_code', 'phone', 
                 'password', 'password2', 'location', 'is_seller', 'role', 'is_active', 'is_staff', 'is_superuser']  # AJOUTER 'role'
        extra_kwargs = {
            'password': {'write_only': True, 'required': True},
            'first_name': {'required': True, 'allow_blank': False},
            'last_name': {'required': True, 'allow_blank': False},
            'email': {'required': True, 'allow_blank': False},
            'phone': {'required': True, 'allow_blank': False},
            'id': {'read_only': True},
            'role': {'read_only': False},  # PERMETTRE L'ÉCRITURE
            'is_seller': {'required': False, 'default': False},  # 🔥 Important
            'is_active': {'read_only': True},
            'is_staff': {'read_only': True},
            'is_superuser': {'read_only': True},
        }

    

    def create(self, validated_data):
        try:
            validated_data.pop('password2')
            password = validated_data.pop('password')
            
            # Définir les valeurs par défaut
            validated_data.setdefault('is_verified', False)
            validated_data.setdefault('is_seller_pending', False)
            validated_data.setdefault('role', 'buyer')
            
            # Si is_seller est True, ajuster les valeurs
            if validated_data.get('is_seller'):
                validated_data['is_seller_pending'] = True
                validated_data['role'] = 'seller'
            else:
                validated_data['role'] = 'buyer'
            
            validated_data['phone_full'] = f"{validated_data['country_code']}{validated_data['phone']}"
            
            user = User(**validated_data)
            user.set_password(password)
            user.save()
            
            return user
        except Exception as e:
            raise serializers.ValidationError(f"Erreur lors de la création de l'utilisateur : {str(e)}")
    
    def validate_email(self, value):
        if value:
            if '@' not in value or not value:
                raise serializers.ValidationError("L'email doit contenir '@' et se terminer par '.com'.")
            if User.objects.filter(email=value).exists():
                raise serializers.ValidationError("Cet email est déjà utilisé.")
        return value

    def validate_phone(self, value):
        if not value.isdigit() or len(value) < 8:
            raise serializers.ValidationError("Le numéro de téléphone doit contenir au moins 8 chiffres.")
        if User.objects.filter(phone=value).exists():
            raise serializers.ValidationError("Ce numéro de téléphone est déjà utilisé.")
        return value

    def validate(self, attrs):
        password = attrs.get('password', '')
        password2 = attrs.get('password2', '')
        if 'username' not in attrs:
            attrs['username'] = attrs.get('email')
        
        if password != password2:
            raise serializers.ValidationError("Les mots de passe ne correspondent pas.")
        
        # Validation de l'unicité du phone_full sans l'exposer dans les champs
        phone_full = f"{attrs['country_code']}{attrs['phone']}"
        if User.objects.filter(phone_full=phone_full).exists():
            raise serializers.ValidationError({"phone": "Ce numéro est déjà utilisé avec cet indicatif."})
            
        return attrs


class LoginSerializer(serializers.Serializer):
    email = serializers.CharField(max_length=255)
    password = serializers.CharField(max_length=128, write_only=True, trim_whitespace=False)
    full_name = serializers.CharField(max_length=255, read_only=True)
    access_token = serializers.CharField(max_length=255, read_only=True)
    refresh_token = serializers.CharField(max_length=255, read_only=True)

    def validate(self, attrs):
        # Normalisation de l'email
        try:
            email = attrs['email'].lower().strip()
            validate_email(email)
        except (KeyError, ValidationError):
            time.sleep(2)  # Délai pour les emails invalides
            raise serializers.ValidationError("Email invalide")
            
        password = attrs.get('password')
        request = self.context.get('request')

        # Authentification
        user = authenticate(request, email=email, password=password)
        
        if not user:
            time.sleep(2)  # Délai pour les échecs d'authentification
            raise serializers.ValidationError("Email ou mot de passe incorrect.")
            
        if not user.is_active:
            raise serializers.ValidationError("Le compte est désactivé.")

        # Génération des tokens
        refresh = RefreshToken.for_user(user)
        
        # Ajout de claims personnalisés si nécessaire
        refresh['email'] = user.email
        refresh['full_name'] = f"{user.first_name} {user.last_name}".strip() or user.username

        return {
            "user": user,
            "email": user.email,
            "full_name": f"{user.first_name} {user.last_name}".strip() or user.username,
            "access_token": str(refresh.access_token),
            "refresh_token": str(refresh),
        }


#Nouveau
class SetNewPasswordSerializer(serializers.Serializer):
    password = serializers.CharField(max_length=100, min_length=6, write_only=True)
    confirm_password = serializers.CharField(max_length=100, min_length=6, write_only=True)
    uidb64 = serializers.CharField(write_only=True)
    token = serializers.CharField(write_only=True)

    class Meta:
        fields = ["password", "confirm_password", "uidb64", "token"]

    def validate(self, attrs):
        password = attrs.get('password')
        confirm_password = attrs.get('confirm_password')

        if password != confirm_password:
            raise AuthenticationFailed("Les mots de passe ne correspondent pas ❌")

        try:
            uidb64 = attrs.get('uidb64')
            token = attrs.get('token')

            user_id = force_str(urlsafe_base64_decode(uidb64))
            user = User.objects.get(id=user_id)

            if not default_token_generator.check_token(user, token):
                raise AuthenticationFailed("Le lien est invalide ou expiré 🙄")

            attrs['user'] = user  # ✅ on transmet l'utilisateur pour la méthode save()

        except User.DoesNotExist:
            raise AuthenticationFailed("Utilisateur introuvable.")

        return attrs

    def save(self, **kwargs):
        user = self.validated_data['user']
        password = self.validated_data['password']
        user.set_password(password)
        user.save()
        return user


class RequestResetPasswordAPISerializer(serializers.Serializer):
    identifier = serializers.CharField(required=True)
    
    def validate_identifier(self, value):
        logger.info(f"🔍 Validation de l'identifiant: {value}")
        
        if '@' in value:
            try:
                user = User.objects.get(email=value)
                logger.info(f"✅ Utilisateur trouvé par email: {user.email} (ID: {user.id})")
                return value
            except User.DoesNotExist:
                logger.warning(f"❌ Aucun utilisateur avec l'email: {value}")
                raise serializers.ValidationError("Aucun utilisateur trouvé avec cet email.")
        
        elif value.startswith('+'):
            try:
                user = User.objects.get(phone_full=value)
                logger.info(f"✅ Utilisateur trouvé par téléphone: {user.phone_full}")
                return value
            except User.DoesNotExist:
                logger.warning(f"❌ Aucun utilisateur avec le téléphone: {value}")
                raise serializers.ValidationError("Aucun utilisateur trouvé avec ce numéro de téléphone.")
        
        else:
            raise serializers.ValidationError("Veuillez entrer un email valide ou un numéro de téléphone international (ex: +223...).")
    
    def save(self):
        identifier = self.validated_data['identifier']
        
        # Récupérer l'utilisateur
        if '@' in identifier:
            user = User.objects.get(email=identifier)
        else:
            user = User.objects.get(phone_full=identifier)
        
        # Générer le token
        token_generator = PasswordResetTokenGenerator()
        token = token_generator.make_token(user)
        uidb64 = urlsafe_base64_encode(force_bytes(user.id))
        
        # ✅ SOLUTION 3 : Détection automatique
        if user.is_seller:
            # Frontend vendeur (port 5173)
            reset_url = f"{settings.FRONTEND_URL}/reset-password?uidb64={uidb64}&token={token}"
        else:
            # Frontend acheteur (port 5174) - CELUI QUE VOUS AVEZ
            reset_url = f"{settings.FRONTEND_URL}/reset-password?uidb64={uidb64}&token={token}"
        
        logger.info(f"🔗 Lien généré pour {user.email} (seller: {user.is_seller}): {reset_url}")
        
        try:
            send_password_reset_email(user, reset_url)
            logger.info(f"✅ Email de réinitialisation envoyé à {user.email}")
        except Exception as e:
            logger.error(f"❌ Erreur envoi email à {user.email}: {e}")
            raise serializers.ValidationError("Erreur lors de l'envoi de l'email.")


class LogoutSerializer(serializers.Serializer):

    refresh_token = serializers.CharField()

    default_error_messages = {
        'bad_token': 'Jeton invalide ou expiré !'
    }

    def validate(self, attrs):
        self.token = attrs.get('refresh_token')
        return attrs

    def save(self, **kwargs):
        try:
            token = RefreshToken(self.token)
            token.blacklist()
        except TokenError:
            self.fail('bad_token')


    
# users/serializers.py - AJOUTEZ CES SERIALIZERS

class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(required=True, write_only=True)
    new_password = serializers.CharField(required=True, min_length=8, write_only=True)
    confirm_password = serializers.CharField(required=True, min_length=8, write_only=True)
    
    def validate(self, attrs):
        if attrs['new_password'] != attrs['confirm_password']:
            raise serializers.ValidationError({
                "confirm_password": "Les nouveaux mots de passe ne correspondent pas."
            })
        
        # Vérification de la complexité du mot de passe
        password = attrs['new_password']
        if len(password) < 8:
            raise serializers.ValidationError({
                "new_password": "Le mot de passe doit contenir au moins 8 caractères."
            })
        
        return attrs


# Serializer pour inscription utilisateur normal (acheteur)
class BuyerRegistrationSerializer(serializers.ModelSerializer):
    password2 = serializers.CharField(max_length=128, min_length=8, write_only=True)
    
    class Meta:
        model = User
        fields = [
            'id', 'first_name', 'last_name', 'email',
            'country_code', 'phone', 'password', 'password2', 'location'
        ]
        extra_kwargs = {
            'password': {'write_only': True, 'required': True},
            'first_name': {'required': True},
            'last_name': {'required': True},
            'email': {'required': True},
            'phone': {'required': True},
        }

    def create(self, validated_data):
        validated_data.pop('password2')
        password = validated_data.pop('password')
        
        # Définir le rôle acheteur
        validated_data['role'] = 'buyer'
        validated_data['is_seller'] = False
        validated_data['is_seller_pending'] = False
        validated_data['phone_full'] = f"{validated_data['country_code']}{validated_data['phone']}"
        
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        
        return user
