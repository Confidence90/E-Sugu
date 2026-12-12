import re

from django.utils import timezone
from rest_framework import serializers

from .models import PromoCode

CODE_PATTERN = re.compile(r'^[A-Z0-9_-]{3,30}$')

STATUS_LABELS = {
    'active': 'Actif',
    'paused': 'En pause',
    'expired': 'Expiré',
    'exhausted': 'Épuisé',
}


class PromoCodeSerializer(serializers.ModelSerializer):
    status = serializers.CharField(read_only=True)
    status_label = serializers.SerializerMethodField()

    class Meta:
        model = PromoCode
        fields = [
            'id', 'code', 'discount_percent', 'usage_limit', 'times_used', 'expires_at',
            'is_active', 'status', 'status_label', 'created_at', 'updated_at',
        ]
        read_only_fields = ['times_used', 'created_at', 'updated_at']
        extra_kwargs = {'code': {'validators': []}}  # unicité vérifiée ci-dessous, sans tenir compte de la casse

    def get_status_label(self, obj):
        return STATUS_LABELS[obj.status]

    def validate_code(self, value):
        code = value.strip().upper()
        if not CODE_PATTERN.match(code):
            raise serializers.ValidationError(
                'Le code doit faire 3 à 30 caractères : lettres, chiffres, tiret ou tiret bas.'
            )
        others = PromoCode.objects.filter(code=code)
        if self.instance:
            others = others.exclude(pk=self.instance.pk)
        if others.exists():
            raise serializers.ValidationError('Ce code existe déjà.')
        return code

    def validate_usage_limit(self, value):
        if value is not None and value < 1:
            raise serializers.ValidationError("La limite d'utilisation doit être d'au moins 1.")
        return value

    def validate_expires_at(self, value):
        if value and value < timezone.localdate():
            raise serializers.ValidationError("La date d'expiration est déjà passée.")
        return value
