from django.contrib import admin

from .models import PromoCode


@admin.register(PromoCode)
class PromoCodeAdmin(admin.ModelAdmin):
    list_display = ('code', 'seller', 'discount_percent', 'times_used', 'usage_limit', 'expires_at', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('code', 'seller__email')
