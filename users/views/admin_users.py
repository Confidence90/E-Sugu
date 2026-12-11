"""Administration des utilisateurs : liste, mise à jour, actions groupées, permissions admin."""
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework import viewsets
from django.utils import timezone
from rest_framework.permissions import IsAdminUser
from datetime import datetime
from django.db.models import Count, Q
from rest_framework.response import Response
from rest_framework import status, permissions
from django.contrib.auth.hashers import make_password
from rest_framework.permissions import IsAuthenticated
from django.conf import settings
from ..models import *
from ..serializers import *
import logging
import random
from django.core.mail import EmailMessage
logger = logging.getLogger(__name__)


class AdminUserViewSet(viewsets.ModelViewSet):
    """Vue d'administration pour les utilisateurs"""
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAdminUser]
    
    def get_queryset(self):
        queryset = User.objects.all()
        
        # Filtres
        role = self.request.query_params.get('role')
        if role:
            queryset = queryset.filter(role=role)
            
        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(
                Q(email__icontains=search) |
                Q(first_name__icontains=search) |
                Q(last_name__icontains=search) |
                Q(phone__icontains=search)
            )
            
        is_active = self.request.query_params.get('is_active')
        if is_active is not None:
            queryset = queryset.filter(is_active=is_active.lower() == 'true')
            
        return queryset.order_by('-created_at')
    
    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Statistiques des utilisateurs"""
        total_users = User.objects.count()
        active_users = User.objects.filter(is_active=True).count()
        sellers_count = User.objects.filter(role='seller', is_active=True).count()
        
        # Nouveaux utilisateurs aujourd'hui
        today = timezone.now().date()
        new_users_today = User.objects.filter(created_at__date=today).count()
        
        # Distribution par rôle
        role_distribution = User.objects.values('role').annotate(
            count=Count('id')
        )
        
        stats = {
            'total_users': total_users,
            'active_users': active_users,
            'sellers_count': sellers_count,
            'new_users_today': new_users_today,
            'role_distribution': {
                item['role']: item['count'] for item in role_distribution
            }
        }
        
        return Response(stats)
    
    @action(detail=True, methods=['post'])
    def reset_password(self, request, pk=None):
        """Réinitialiser le mot de passe d'un utilisateur"""
        user = self.get_object()
        # Votre logique de réinitialisation de mot de passe
        # Par exemple, envoyer un email avec un lien de réinitialisation
        return Response({'message': 'Email de réinitialisation envoyé'})
    
    @action(detail=False, methods=['get'])
    def export(self, request):
        """Exporter les utilisateurs en CSV"""
        import csv
        from django.http import HttpResponse
        
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="utilisateurs_{datetime.now().strftime("%Y%m%d")}.csv"'
        
        writer = csv.writer(response)
        writer.writerow(['Email', 'Nom', 'Prénom', 'Rôle', 'Téléphone', 'Statut', 'Date d\'inscription'])
        
        users = self.get_queryset()
        for user in users:
            writer.writerow([
                user.email,
                user.last_name,
                user.first_name,
                user.get_role_display(),
                f"{user.country_code}{user.phone}",
                "Actif" if user.is_active else "Inactif",
                user.created_at.strftime('%Y-%m-%d')
            ])
        
        return response


@api_view(['GET'])
@permission_classes([IsAdminUser])
def admin_users_list(request):
    """Liste des utilisateurs pour l'administration"""
    from ..models import User
    #from ..serializers import UserSerializer
    from ..serializers import AdminUserSerializer
    
    users = User.objects.all()
    
    # Filtres
    role = request.GET.get('role')
    if role:
        users = users.filter(role=role)
        
    search = request.GET.get('search')
    if search:
        users = users.filter(
            Q(email__icontains=search) |
            Q(first_name__icontains=search) |
            Q(last_name__icontains=search) |
            Q(phone__icontains=search) |
            Q(username__icontains=search)
        )
    
    is_active = request.GET.get('is_active')
    if is_active is not None:
        users = users.filter(is_active=is_active.lower() == 'true')

    order_by = request.GET.get('order_by', '-created_at')
    if order_by.lstrip('-') in ['email', 'first_name', 'last_name', 'created_at', 'last_login']:
        users = users.order_by(order_by)
    else:
        users = users.order_by('-created_at')
    
    
    page = int(request.GET.get('page', '1'))
    page_size = int(request.GET.get('page_size', '50'))
    start_index = (page - 1) * page_size
    end_index = start_index + page_size
    
    paginated_users = users[start_index:end_index]
    serializer = AdminUserSerializer(paginated_users, many=True, context={'request': request})
    
    data = {
        'count': users.count(),
        'page': page,
        'page_size': page_size,
        'total_pages': (users.count() + page_size - 1) // page_size,
        'results': serializer.data
    }
    
    # 🔥 CORRECTION: Retourner une Response DRF qui gère automatiquement le JSON
    return Response(data)


@api_view(['PATCH'])
@permission_classes([IsAdminUser])
def admin_update_user(request, user_id):
    """Mettre à jour un utilisateur"""
    try:
        user = User.objects.get(id=user_id)
        serializer = UserSerializer(user, data=request.data, partial=True)
        
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
    except User.DoesNotExist:
        return Response(
            {'error': 'Utilisateur non trouvé'}, 
            status=status.HTTP_404_NOT_FOUND
        )


@api_view(['GET'])
@permission_classes([IsAdminUser])
def admin_users_stats(request):
    """Statistiques des utilisateurs pour l'administration"""
    from ..models import User
    
    total_users = User.objects.count()
    active_users = User.objects.filter(is_active=True).count()
    sellers_count = User.objects.filter(role='seller', is_active=True).count()
    
    # Nouveaux utilisateurs aujourd'hui
    today = timezone.now().date()
    new_users_today = User.objects.filter(created_at__date=today).count()
    
    # Distribution par rôle
    role_distribution = {
        'buyer': User.objects.filter(role='buyer').count(),
        'seller': User.objects.filter(role='seller').count(),
        'admin': User.objects.filter(role='admin').count(),
    }
    
    stats = {
        'total_users': total_users,
        'active_users': active_users,
        'sellers_count': sellers_count,
        'new_users_today': new_users_today,
        'role_distribution': role_distribution
    }
    
    # 🔥 CORRECTION: Retourner une Response DRF
    return Response(stats)


# users/views.py - AJOUTEZ CETTE VUE
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def check_admin_permission(request):
    """Vérifier si l'utilisateur a les permissions admin"""
    user = request.user
    
    is_admin = (
        user.role == 'admin' or 
        user.is_staff or 
        user.is_superuser or
        user.email.endswith('@e-sugu.com')  # Emails admin spécifiques
    )
    
    return Response({
        'is_admin': is_admin,
        'user': {
            'id': user.id,
            'email': user.email,
            'role': user.role,
            'is_staff': user.is_staff,
            'is_superuser': user.is_superuser,
            'is_active': user.is_active,
        }
    })


@api_view(['POST'])
@permission_classes([IsAdminUser])
def admin_bulk_update_users(request):
    """Mise à jour en masse des utilisateurs"""
    user_ids = request.data.get('user_ids', [])
    update_data = request.data.copy()
    update_data.pop('user_ids', None)
    
    if not user_ids:
        return Response({'error': 'Aucun utilisateur sélectionné'}, status=400)
    
    # Mise à jour sécurisée
    users = User.objects.filter(id__in=user_ids)
    
    # Empêcher la modification des champs sensibles
    restricted_fields = ['is_superuser', 'is_staff']
    for field in restricted_fields:
        if field in update_data and not request.user.is_superuser:
            return Response(
                {'error': f'Vous ne pouvez pas modifier {field}'},
                status=403
            )
    
    updated_count = users.update(**update_data)
    
    return Response({
        'message': f'{updated_count} utilisateur(s) mis à jour',
        'count': updated_count
    })


@api_view(['POST'])
@permission_classes([IsAdminUser])
def admin_bulk_reset_password(request):
    """Réinitialisation en masse des mots de passe"""
    user_ids = request.data.get('user_ids', [])
    
    if not user_ids:
        return Response({'error': 'Aucun utilisateur sélectionné'}, status=400)
    
    users = User.objects.filter(id__in=user_ids)
    default_password = 'demo1234'
    hashed_password = make_password(default_password)
    
    for user in users:
        user.password = hashed_password
        user.save()
    
    return Response({
        'message': f'{users.count()} mot(s) de passe réinitialisé(s)',
        'default_password': default_password,
        'count': users.count()
    })


# Dans views.py - MODIFIEZ admin_bulk_request_password_reset
@api_view(['POST'])
@permission_classes([IsAdminUser])
def admin_bulk_request_password_reset(request):
    """Demande de réinitialisation en masse PAR EMAIL"""
    user_ids = request.data.get('user_ids', [])
    
    if not user_ids:
        return Response({'error': 'Aucun utilisateur sélectionné'}, status=400)
    
    users = User.objects.filter(id__in=user_ids)
    success_count = 0
    errors = []
    
    for user in users:
        try:
            if user.email:
                # Générer un code OTP
                code = ''.join(str(random.randint(0, 9)) for _ in range(6))
                
                # Supprimer les anciens OTP
                OneTimePassword.objects.filter(user=user).delete()
                
                # Créer un nouveau OTP
                OneTimePassword.objects.create(
                    user=user,
                    code=code
                )
                
                # Envoyer l'email
                subject = "🔐 Code de réinitialisation de mot de passe E-Sugu"
                from_email = settings.DEFAULT_FROM_EMAIL
                site_name = "E-sugu"
                
                message = f"""
Bonjour {user.first_name or user.username},

L'administrateur a demandé une réinitialisation de votre mot de passe.

Voici votre code de réinitialisation : **{code}**

⏰ Ce code est valable pendant 5 minutes.

Pour réinitialiser votre mot de passe :
1. Rendez-vous sur : {settings.FRONTEND_URL}/reset-password
2. Entrez votre email : {user.email}
3. Entrez le code ci-dessus
4. Créez votre nouveau mot de passe

Si vous n'avez pas fait cette demande, vous pouvez ignorer cet email.

Cordialement,
L'équipe {site_name}
                """
                
                email = EmailMessage(subject, message, from_email, [user.email])
                email.send(fail_silently=False)
                
                success_count += 1
            else:
                errors.append(f"Pas d'email pour {user.username}")
                
        except Exception as e:
            errors.append(f"Erreur pour {user.email or user.username}: {str(e)}")
    
    response_data = {
        'message': f'{success_count} email(s) de réinitialisation envoyé(s)',
        'success_count': success_count,
        'error_count': len(errors),
    }
    
    if errors:
        response_data['errors'] = errors[:10]
    
    return Response(response_data)
