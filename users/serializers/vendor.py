"""Serializers vendeur : profil, inscription et passage acheteur → vendeur."""
from rest_framework import serializers
from ..models import *
import logging
from ..utils import *
logger = logging.getLogger(__name__)


# serializers.py - Ajoutez cette classe
# Dans serializers.py - Ajoutez cette classe

class VendorProfileSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source='user.email', read_only=True)
    user_phone = serializers.CharField(source='user.phone', read_only=True)
    user_country_code = serializers.CharField(source='user.country_code', read_only=True)
    user_first_name = serializers.CharField(source='user.first_name', read_only=True)
    user_last_name = serializers.CharField(source='user.last_name', read_only=True)
    
    class Meta:
        model = VendorProfile
        fields = [
            'id', 
            'user_email', 'user_phone', 'user_country_code', 'user_first_name', 'user_last_name',
            # Informations boutique
            'shop_name', 'contact_name', 'contact_email', 'contact_phone',
            'customer_service_name', 'customer_service_phone', 'customer_service_email',
            'address_line1', 'address_line2', 'city', 'region',
            # Informations société
            'account_type', 'company_name', 'legal_representative', 'id_type',
            'tax_id', 'vat_number', 'legal_address',
            # Informations expédition
            'shipping_zone', 'use_business_address',
            'shipping_address_line1', 'shipping_address_line2', 'shipping_city',
            'shipping_state', 'shipping_zip',
            'return_address_line1', 'return_address_line2', 'return_city',
            'return_state', 'return_zip',
            # Informations complémentaires
            'has_existing_shop', 'vendor_type',
            # Métadonnées
            'is_completed', 'created_at', 'updated_at'
        ]
        extra_kwargs = {
            'is_completed': {'read_only': True},
            'created_at': {'read_only': True},
            'updated_at': {'read_only': True}
        }

    def validate(self, attrs):
        # Validation pour les comptes entreprise
        if attrs.get('account_type') == 'company':
            if not attrs.get('company_name'):
                raise serializers.ValidationError({
                    "company_name": "Le nom de l'entreprise est requis pour les comptes professionnels."
                })
            if not attrs.get('legal_representative'):
                raise serializers.ValidationError({
                    "legal_representative": "Le représentant légal est requis pour les comptes professionnels."
                })
        
        return attrs

    def create(self, validated_data):
        user = self.context['request'].user
        # Vérifier si un profil existe déjà
        if hasattr(user, 'vendor_profile'):
            raise serializers.ValidationError("Un profil vendeur existe déjà pour cet utilisateur.")
        
        validated_data['user'] = user
        return super().create(validated_data)


    
# Serializer pour inscription vendeur
class VendorRegistrationSerializer(serializers.ModelSerializer):
    password2 = serializers.CharField(max_length=128, min_length=8, write_only=True)
    shop_name = serializers.CharField(write_only=True, required=True)
    
    class Meta:
        model = User
        fields = [
            'id', 'first_name', 'last_name',  'email',
            'country_code', 'phone', 'password', 'password2',
            'location', 'shop_name'
        ]
        extra_kwargs = {
            'password': {'write_only': True, 'required': True},
            'first_name': {'required': True},
            'last_name': {'required': True},
            'email': {'required': True},
            'phone': {'required': True},
            'shop_name': {'required': True},
        }

    def create(self, validated_data):
        # Extraire les données spécifiques au vendeur
        shop_name = validated_data.pop('shop_name')
        validated_data.pop('password2')
        password = validated_data.pop('password')
        
        # Définir le rôle vendeur
        validated_data['role'] = 'seller'
        validated_data['is_seller'] = True
        validated_data['is_seller_pending'] = True  # En attente de validation KYC
        validated_data['phone_full'] = f"{validated_data['country_code']}{validated_data['phone']}"
        
        # Créer l'utilisateur vendeur
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        
        # Créer un profil vendeur minimal
        VendorProfile.objects.create(
            user=user,
            shop_name=shop_name,
            contact_name=f"{user.first_name} {user.last_name}".strip(),
            contact_email=user.email,
            contact_phone=user.phone_full
        )
        
        return user

    def validate_email(self, value):
        value = value.lower().strip()
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("Cet email est déjà utilisé.")
        return value

    def validate(self, attrs):
        password = attrs.get('password', '')
        password2 = attrs.get('password2', '')
        
        if password != password2:
            raise serializers.ValidationError("Les mots de passe ne correspondent pas.")
        
        return attrs


# users/serializers.py - Ajoutez/modifiez

class UpgradeToSellerSerializer(serializers.Serializer):
    """
    Serializer pour la demande de conversion en vendeur
    """
    shop_name = serializers.CharField(max_length=255, required=True)
    account_type = serializers.ChoiceField(
        choices=VendorProfile.ACCOUNT_TYPE_CHOICES,
        default='individual'
    )
    phone_verification = serializers.CharField(required=False, write_only=True)
    
    def validate_shop_name(self, value):
        # Vérifier que le nom de boutique n'est pas déjà utilisé
        if VendorProfile.objects.filter(shop_name__iexact=value).exists():
            raise serializers.ValidationError("Ce nom de boutique est déjà utilisé.")
        return value
    
    def validate(self, attrs):
        user = self.context['request'].user
        
        # Vérifier que l'utilisateur peut demander la conversion
        can_upgrade, message = user.can_upgrade_to_seller()
        if not can_upgrade:
            raise serializers.ValidationError(message)
        
        return attrs
