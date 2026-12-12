"""Codes promo créés par les vendeurs sur leurs propres produits."""
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class PromoCode(models.Model):
    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='promo_codes')
    code = models.CharField(max_length=30, unique=True)
    discount_percent = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(90)],
        help_text='Réduction en pourcentage (1 à 90).',
    )
    usage_limit = models.PositiveIntegerField(null=True, blank=True, help_text='Vide = illimité.')
    times_used = models.PositiveIntegerField(default=0)
    expires_at = models.DateField(null=True, blank=True, help_text="Dernier jour d'utilisation. Vide = sans fin.")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.code} (-{self.discount_percent} %)'

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    @property
    def status(self):
        """active, paused (désactivé par le vendeur), expired ou exhausted (limite atteinte)."""
        if not self.is_active:
            return 'paused'
        if self.expires_at and self.expires_at < timezone.localdate():
            return 'expired'
        if self.usage_limit is not None and self.times_used >= self.usage_limit:
            return 'exhausted'
        return 'active'

    @property
    def is_usable(self):
        return self.status == 'active'
