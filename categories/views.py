# categories/views.py
import csv

from django.db.models import Count
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated, IsAdminUser, AllowAny
from .models import Category
from rest_framework import generics
from rest_framework.views import APIView
from rest_framework import status
from rest_framework.response import Response
from rest_framework.decorators import action
from .serializers import CategorySerializer

class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    def get_queryset(self):
        # On ne retourne que les catégories principales (sans parent)
        return Category.objects.filter(parent__isnull=True)
    @action(detail=False, methods=['get'], url_path='subcategories')
    def subcategories(self, request):
        subcats = Category.objects.filter(parent__isnull=False)
        serializer = self.get_serializer(subcats, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'], url_path='export')
    def export(self, request):
        """Export CSV des catégories (admin). ?type=main|sub pour filtrer."""
        categories = Category.objects.select_related('parent').order_by('parent__name', 'name')
        kind = request.query_params.get('type')
        if kind == 'main':
            categories = categories.filter(parent__isnull=True)
        elif kind == 'sub':
            categories = categories.filter(parent__isnull=False)
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = f'attachment; filename="categories_{timezone.now():%Y%m%d_%H%M%S}.csv"'
        writer = csv.writer(response)
        writer.writerow(['ID', 'Nom', 'Catégorie parente', 'Description', 'Annonces', 'Créée le'])
        for category in categories.annotate(listing_count=Count('listings', distinct=True)):
            writer.writerow([
                category.id,
                category.name,
                category.parent.name if category.parent else '',
                category.description or '',
                category.listing_count,
                category.created_at.strftime('%Y-%m-%d'),
            ])
        return response

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            return [AllowAny()]
        elif self.action == 'export':
            return [IsAuthenticated(), IsAdminUser()]
        elif self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsAuthenticated(), IsAdminUser()]
        return super().get_permissions()
class CategoryDetailWithChildrenAPIView(generics.RetrieveAPIView):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [AllowAny]
class CategoryByNameAPIView(APIView):
    def get(self, request, name):
        try:
            category = Category.objects.get(name__iexact=name)
            serializer = CategorySerializer(category)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Category.DoesNotExist:
            return Response({"detail": "Catégorie non trouvée."}, status=status.HTTP_404_NOT_FOUND)