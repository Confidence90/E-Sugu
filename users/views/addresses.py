"""Adresses de l'utilisateur et liste des régions."""
from rest_framework.views import APIView
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from ..models import *
from ..serializers import *
from django.http import Http404
import logging
logger = logging.getLogger(__name__)


# views.py - Ajoutez ces vues

class AddressListView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        """Récupérer toutes les adresses de l'utilisateur"""
        addresses = Address.objects.filter(user=request.user)
        serializer = AddressSerializer(addresses, many=True)
        return Response(serializer.data)
    
    def post(self, request):
        """Créer une nouvelle adresse"""
        serializer = AddressSerializer(
            data=request.data,
            context={'request': request}
        )
        
        if serializer.is_valid():
            address = serializer.save()
            return Response(
                {
                    'message': 'Adresse créée avec succès',
                    'data': AddressSerializer(address).data
                },
                status=status.HTTP_201_CREATED
            )
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class AddressDetailView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get_object(self, pk, user):
        try:
            return Address.objects.get(pk=pk, user=user)
        except Address.DoesNotExist:
            raise Http404
    
    def get(self, request, pk):
        """Récupérer une adresse spécifique"""
        address = self.get_object(pk, request.user)
        serializer = AddressSerializer(address)
        return Response(serializer.data)
    
    def put(self, request, pk):
        """Mettre à jour une adresse complètement"""
        address = self.get_object(pk, request.user)
        serializer = AddressSerializer(
            address,
            data=request.data,
            context={'request': request}
        )
        
        if serializer.is_valid():
            serializer.save()
            return Response(
                {
                    'message': 'Adresse mise à jour avec succès',
                    'data': serializer.data
                }
            )
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def patch(self, request, pk):
        """Mettre à jour partiellement une adresse"""
        address = self.get_object(pk, request.user)
        serializer = AddressSerializer(
            address,
            data=request.data,
            partial=True,
            context={'request': request}
        )
        
        if serializer.is_valid():
            serializer.save()
            return Response(
                {
                    'message': 'Adresse mise à jour avec succès',
                    'data': serializer.data
                }
            )
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def delete(self, request, pk):
        """Supprimer une adresse"""
        address = self.get_object(pk, request.user)
        address.delete()
        return Response(
            {'message': 'Adresse supprimée avec succès'},
            status=status.HTTP_204_NO_CONTENT
        )


class SetDefaultAddressView(APIView):
    permission_classes = [IsAuthenticated]
    
    def post(self, request, pk):
        """Définir une adresse comme adresse par défaut"""
        try:
            address = Address.objects.get(pk=pk, user=request.user)
            address.is_default = True
            address.save()
            
            return Response(
                {
                    'message': 'Adresse définie comme adresse par défaut',
                    'data': AddressSerializer(address).data
                }
            )
        except Address.DoesNotExist:
            return Response(
                {'error': 'Adresse non trouvée'},
                status=status.HTTP_404_NOT_FOUND
            )


@api_view(['GET'])
def region_list(request):
    regions = [
        {'value': 'Bamako', 'label': 'Bamako'},
        {'value': 'Kayes', 'label': 'Kayes'},
        {'value': 'Koulikoro', 'label': 'Koulikoro'},
        {'value': 'Sikasso', 'label': 'Sikasso'},
        {'value': 'Ségou', 'label': 'Ségou'},
        {'value': 'Mopti', 'label': 'Mopti'},
        {'value': 'Tombouctou', 'label': 'Tombouctou'},
        {'value': 'Gao', 'label': 'Gao'},
        {'value': 'Kidal', 'label': 'Kidal'},
    ]
    return Response(regions)
