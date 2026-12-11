"""Serializers du compte utilisateur : profil, adresses, suppression du compte."""
from rest_framework import serializers
from ..models import *
import logging
from ..utils import *
logger = logging.getLogger(__name__)


class UserProfileSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    location_display = serializers.CharField(source='get_location_display', read_only=True)
    class Meta:
        model = User
        fields = ['id','full_name', 'first_name', 'last_name', 'email', 'country_code', 'phone', 'location','location_display', 'is_seller', 'created_at','avatar']
        extra_kwargs = {
            'id': {'read_only': True},
            'email': {'read_only': True},
            'created_at': {'read_only': True},
        }
    def get_full_name(self, obj):
        return f"{obj.first_name} {obj.last_name}".strip()


class AddressSerializer(serializers.ModelSerializer):
    full_address = serializers.ReadOnlyField()
    
    class Meta:
        model = Address
        fields = [
            'id',
            'address_type',
            'first_name',
            'last_name',
            'phone',
            'additional_phone',
            'address_line1',
            'address_line2',
            'city',
            'region',
            'delivery_point',
            'tax_id',
            'additional_info',
            'is_default',
            'full_address',
            'created_at',
            'updated_at'
        ]
        extra_kwargs = {
            'created_at': {'read_only': True},
            'updated_at': {'read_only': True},
        }

    def validate(self, attrs):
        # Validation pour s'assurer qu'au moins un numéro de téléphone est fourni
        if not attrs.get('phone'):
            raise serializers.ValidationError({"phone": "Le numéro de téléphone principal est requis."})
        
        # Validation pour s'assurer que l'adresse principale est fournie
        if not attrs.get('address_line1'):
            raise serializers.ValidationError({"address_line1": "L'adresse principale est requise."})
        
        # Validation pour s'assurer que la ville est fournie
        if not attrs.get('city'):
            raise serializers.ValidationError({"city": "La ville est requise."})
        
        return attrs

    def create(self, validated_data):
        # Ajouter l'utilisateur actuel aux données validées
        validated_data['user'] = self.context['request'].user
        return super().create(validated_data)


class DeleteAccountSerializer(serializers.Serializer):
    password = serializers.CharField(required=True, write_only=True)
    confirmation = serializers.CharField(required=True)
    reason = serializers.CharField(required=False, allow_blank=True)
    
    def validate_confirmation(self, value):
        expected = "Je confirme la suppression définitive de mon compte"
        if value != expected:
            raise serializers.ValidationError(
                f'Veuillez taper exactement: "{expected}"'
            )
        return value
