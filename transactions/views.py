from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from .models import Revenue
from .serializers import RevenueSerializer


class PaymentView(APIView):
    """Ancien paiement (Stripe Charge, en USD), remplacé par l'app payments.

    Ni le backend ni l'ancien frontend ne l'appelaient. L'endpoint est conservé
    pour répondre explicitement aux éventuels anciens clients.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        return Response(
            {'error': "Ce mode de paiement n'est plus disponible. Utilisez /api/payments/."},
            status=status.HTTP_410_GONE
        )


class RevenueListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        revenues = Revenue.objects.filter(seller=request.user)
        serializer = RevenueSerializer(revenues, many=True)
        return Response(serializer.data)