"""Codes promo : gestion par le vendeur et vérification d'un code par un acheteur."""
from django.db.models import Avg, Sum
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import PromoCode
from .serializers import PromoCodeSerializer

SELLERS_ONLY = {'error': 'Accès réservé aux vendeurs'}


class SellerOnlyMixin:
    permission_classes = [IsAuthenticated]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if not request.user.is_seller:
            self.permission_denied(request, message=SELLERS_ONLY['error'])


class PromoCodeListView(SellerOnlyMixin, APIView):
    """GET : codes du vendeur et statistiques. POST : créer un code."""

    def get(self, request):
        promos = PromoCode.objects.filter(seller=request.user)
        active = [p for p in promos if p.is_usable]
        return Response({
            'results': PromoCodeSerializer(promos, many=True).data,
            'stats': {
                'total': promos.count(),
                'active': len(active),
                'total_uses': promos.aggregate(total=Sum('times_used'))['total'] or 0,
                'average_discount': round(promos.aggregate(avg=Avg('discount_percent'))['avg'] or 0, 1),
            },
        })

    def post(self, request):
        serializer = PromoCodeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(seller=request.user)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class PromoCodeDetailView(SellerOnlyMixin, APIView):
    """PATCH : modifier (ou mettre en pause avec is_active). DELETE : supprimer."""

    def get_object(self, request, pk):
        return get_object_or_404(PromoCode, pk=pk, seller=request.user)

    def patch(self, request, pk):
        serializer = PromoCodeSerializer(self.get_object(request, pk), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request, pk):
        self.get_object(request, pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class PromoCodeCheckView(APIView):
    """GET ?code=XXX : un acheteur vérifie un code (vendeur concerné et réduction)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        code = (request.GET.get('code') or '').strip().upper()
        promo = PromoCode.objects.filter(code=code).select_related('seller').first()
        if not promo or not promo.is_usable:
            return Response({'valid': False, 'error': 'Code promo invalide ou expiré.'}, status=status.HTTP_404_NOT_FOUND)
        return Response({
            'valid': True,
            'code': promo.code,
            'discount_percent': promo.discount_percent,
            'seller_id': promo.seller_id,
        })
