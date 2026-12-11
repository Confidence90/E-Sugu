"""Serializers d'administration des utilisateurs."""
from rest_framework import serializers
from ..models import *
import logging
from ..utils import *
logger = logging.getLogger(__name__)


    

# users/serializers.py - AJOUTEZ CE SERIALIZER
class AdminUserSerializer(serializers.ModelSerializer):
    """Serializer pour l'administration des utilisateurs"""
    full_name = serializers.SerializerMethodField()
    role_display = serializers.CharField(source='get_role_display', read_only=True)
    last_login_formatted = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = [
            'id', 'email', 'username', 'full_name',
            'first_name', 'last_name',
            'phone', 'phone_full', 'country_code', 'location',
            'role', 'role_display',
            'is_seller', 'is_seller_pending',
            'is_active', 'is_verified',
            'is_staff', 'is_superuser',
            'auth_provider',
            'created_at', 'last_login', 'last_login_formatted',
            'vendor_profile'
        ]
        read_only_fields = ['created_at', 'last_login', 'phone_full']
    
    def get_full_name(self, obj):
        return f"{obj.first_name} {obj.last_name}".strip() if obj.first_name or obj.last_name else obj.username
    
    def get_last_login_formatted(self, obj):
        if obj.last_login:
            return obj.last_login.strftime('%d/%m/%Y %H:%M')
        return 'Jamais connecté'
