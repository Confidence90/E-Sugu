"""Administration des vendeurs : liste, statistiques et changement de statut."""
from rest_framework.decorators import api_view, permission_classes
from django.utils import timezone
from rest_framework.permissions import IsAdminUser
from datetime import timedelta
from commandes.models import Order, OrderItem
from commandes import analytics
from listings.models import Listing
from reviews.models import Review
from django.db.models import Sum, Count, Avg, Q
from rest_framework.response import Response
from rest_framework import status
from ..models import *
from ..serializers import *
import logging
logger = logging.getLogger(__name__)


@api_view(['GET'])
@permission_classes([IsAdminUser])
def admin_vendors_list(request):
    """Liste des vendeurs pour l'administration"""
    # Filtrer seulement les vendeurs
    users = User.objects.filter(
        Q(role='seller') | Q(is_seller=True)
    ).select_related('vendor_profile')
    
    # Filtres
    status_filter = request.GET.get('status')
    if status_filter == 'active':
        users = users.filter(is_active=True)
    elif status_filter == 'inactive':
        users = users.filter(is_active=False)
    
    kyc_status = request.GET.get('kyc_status')
    if kyc_status:
        if kyc_status == 'pending':
            users = users.filter(vendor_profile__status='pending')
        elif kyc_status == 'approved':
            users = users.filter(vendor_profile__status='approved')
        elif kyc_status == 'rejected':
            users = users.filter(vendor_profile__status='rejected')
    
    search = request.GET.get('search')
    if search:
        users = users.filter(
            Q(email__icontains=search) |
            Q(first_name__icontains=search) |
            Q(last_name__icontains=search) |
            Q(vendor_profile__shop_name__icontains=search) |
            Q(phone__icontains=search)
        )
    
    # Sous-requêtes pour les statistiques - CORRECTION: Ajouter output_field
    from django.db.models import Subquery, OuterRef, IntegerField, DecimalField
    from django.db.models.functions import Coalesce
    
    # Nombre de produits
    product_count_subquery = Listing.objects.filter(
        user=OuterRef('pk')
    ).values('user').annotate(
        count=Count('id')
    ).values('count')[:1]
    
    # Nombre de produits actifs
    active_products_subquery = Listing.objects.filter(
        user=OuterRef('pk'),
        status='active'
    ).values('user').annotate(
        count=Count('id')
    ).values('count')[:1]
    
    # Chiffre d'affaires - CORRECTION: Spécifier DecimalField pour Sum
    from django.db.models import F, ExpressionWrapper, FloatField
    
    # Calculés sur les lignes de commande du vendeur (une commande peut contenir plusieurs vendeurs).
    revenue_subquery = OrderItem.objects.filter(
        listing__user=OuterRef('pk'),
        order__status__in=Order.COMPLETED_STATUSES
    ).values('listing__user').annotate(
        total=Sum(analytics.LINE_TOTAL)
    ).values('total')[:1]
    
    # Nombre de ventes (commandes distinctes)
    sales_count_subquery = OrderItem.objects.filter(
        listing__user=OuterRef('pk'),
        order__status__in=Order.COMPLETED_STATUSES
    ).values('listing__user').annotate(
        count=Count('order', distinct=True)
    ).values('count')[:1]
    
    # Note moyenne - CORRECTION: Spécifier FloatField pour Avg
    rating_subquery = Review.objects.filter(
        reviewed=OuterRef('pk')
    ).values('reviewed').annotate(
        avg=Avg('rating')
    ).values('avg')[:1]
    from django.db.models import Value
    # Annoter les utilisateurs avec les statistiques - CORRECTION: Ajouter output_field
    users = users.annotate(
    product_count=Coalesce(
        Subquery(product_count_subquery, output_field=IntegerField()),
        Value(0, output_field=IntegerField())
    ),

    active_product_count=Coalesce(
        Subquery(active_products_subquery, output_field=IntegerField()),
        Value(0, output_field=IntegerField())
    ),

    total_revenue=Coalesce(
        Subquery(revenue_subquery, output_field=DecimalField(max_digits=10, decimal_places=2)),
        Value(0, output_field=DecimalField(max_digits=10, decimal_places=2))
    ),

    sales_count=Coalesce(
        Subquery(sales_count_subquery, output_field=IntegerField()),
        Value(0, output_field=IntegerField())
    ),

    avg_rating=Coalesce(
        Subquery(rating_subquery, output_field=FloatField()),
        Value(0.0, output_field=FloatField())
    ),
)

    
    order_by = request.GET.get('order_by', '-created_at')
    if order_by.lstrip('-') in ['email', 'first_name', 'last_name', 'created_at', 'last_login', 'total_revenue']:
        users = users.order_by(order_by)
    else:
        users = users.order_by('-created_at')
    
    page = int(request.GET.get('page', '1'))
    page_size = int(request.GET.get('page_size', '50'))
    start_index = (page - 1) * page_size
    end_index = start_index + page_size
    
    paginated_users = users[start_index:end_index]
    
    # Préparer les données pour la réponse
    vendors_data = []
    for user in paginated_users:
        vendor_data = {
            'id': user.id,
            'user_id': user.id,
            'email': user.email,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'username': user.username,
            'phone': user.phone,
            'country_code': user.country_code,
            'location': user.location,
            'role': user.role,
            'is_active': user.is_active,
            'is_staff': user.is_staff,
            'is_superuser': user.is_superuser,
            'is_seller': user.is_seller,
            'is_seller_pending': user.is_seller_pending,
            'is_verified': user.is_verified,
            'auth_provider': user.auth_provider,
            'created_at': user.created_at.isoformat() if user.created_at else None,
            'last_login': user.last_login.isoformat() if user.last_login else None,
        }
        
        # Ajouter le profil vendeur si existant
        if hasattr(user, 'vendor_profile'):
            vendor_data['vendor_profile'] = {
                'id': user.vendor_profile.id,
                'shop_name': user.vendor_profile.shop_name,
                'contact_name': user.vendor_profile.contact_name,
                'contact_email': user.vendor_profile.contact_email,
                'contact_phone': user.vendor_profile.contact_phone,
                'business_license': user.vendor_profile.business_license,
                'tax_id': user.vendor_profile.tax_id,
                'account_type': user.vendor_profile.account_type,
                'is_completed': user.vendor_profile.is_completed,
                'verified_at': user.vendor_profile.verified_at.isoformat() if user.vendor_profile.verified_at else None,
                'status': user.vendor_profile.status,
                'verification_status': user.vendor_profile.verification_status,
                'created_at': user.vendor_profile.created_at.isoformat() if user.vendor_profile.created_at else None,
                'updated_at': user.vendor_profile.updated_at.isoformat() if user.vendor_profile.updated_at else None,
            }
        
        # Ajouter les statistiques - CORRECTION: Convertir les types
        vendor_data['stats'] = {
            'total_products': user.product_count,
            'active_products': user.active_product_count,
            'total_sales': user.sales_count,
            'total_revenue': float(user.total_revenue or 0),
            'avg_rating': float(user.avg_rating or 0),
            'total_reviews': Review.objects.filter(reviewed=user).count(),
        }
        
        vendors_data.append(vendor_data)
    
    data = {
        'count': users.count(),
        'page': page,
        'page_size': page_size,
        'total_pages': (users.count() + page_size - 1) // page_size,
        'results': vendors_data
    }
    
    return Response(data)


@api_view(['GET'])
@permission_classes([IsAdminUser])
def admin_vendors_stats(request):
    """Statistiques des vendeurs pour l'administration"""
    # Filtrer seulement les vendeurs
    sellers = User.objects.filter(
        Q(role='seller') | Q(is_seller=True)
    )
    
    # Statistiques de base
    total_vendors = sellers.count()
    active_vendors = sellers.filter(is_active=True).count()
    
    # Nouveaux vendeurs aujourd'hui
    today = timezone.now().date()
    new_vendors_today = sellers.filter(created_at__date=today).count()
    
    # Vendeurs en attente (is_seller_pending = True)
    pending_vendors = sellers.filter(is_seller_pending=True).count()
    
    # Distribution KYC
    kyc_distribution = {
        'pending': sellers.filter(vendor_profile__status='pending').count(),
        'approved': sellers.filter(vendor_profile__status='approved').count(),
        'rejected': sellers.filter(vendor_profile__status='rejected').count(),
    }
    
    # Chiffre d'affaires total (30 derniers jours)
    thirty_days_ago = timezone.now() - timedelta(days=30)
    total_revenue = analytics.items_of(
        Order.objects.completed().filter(created_at__gte=thirty_days_ago)
    ).filter(listing__user__in=sellers).aggregate(total=Sum(analytics.LINE_TOTAL))['total'] or 0
    
    # Note moyenne
    avg_rating = Review.objects.filter(
        reviewed__in=sellers
    ).aggregate(avg=Avg('rating'))['avg'] or 0
    
    stats = {
        'total_vendors': total_vendors,
        'active_vendors': active_vendors,
        'pending_vendors': pending_vendors,
        'total_revenue': float(total_revenue),
        'avg_rating': float(avg_rating),
        'new_vendors_today': new_vendors_today,
        'kyc_distribution': kyc_distribution,
    }
    
    return Response(stats)


@api_view(['POST'])
@permission_classes([IsAdminUser])
def admin_update_vendor_status(request, vendor_id):
    """Mettre à jour le statut d'un vendeur"""
    try:
        user = User.objects.get(id=vendor_id)
        
        # Vérifier que c'est un vendeur
        if not (user.role == 'seller' or user.is_seller):
            return Response(
                {'error': 'Cet utilisateur n\'est pas un vendeur'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        data = request.data
        
        # Mettre à jour le statut de l'utilisateur
        if 'is_active' in data:
            user.is_active = data['is_active']
        
        if 'is_seller_pending' in data:
            user.is_seller_pending = data['is_seller_pending']
        
        user.save()
        
        # Mettre à jour le profil vendeur si nécessaire
        if 'vendor_profile' in data and hasattr(user, 'vendor_profile'):
            vendor_profile = user.vendor_profile
            profile_data = data['vendor_profile']
            
            if 'status' in profile_data:
                vendor_profile.status = profile_data['status']
                if profile_data['status'] == 'approved':
                    vendor_profile.verified_at = timezone.now()
                    vendor_profile.verification_status = 'verified'
            
            vendor_profile.save()
        
        return Response({
            'message': 'Statut mis à jour avec succès',
            'vendor': {
                'id': user.id,
                'email': user.email,
                'is_active': user.is_active,
                'is_seller_pending': user.is_seller_pending,
                'vendor_profile_status': user.vendor_profile.status if hasattr(user, 'vendor_profile') else None,
            }
        })
        
    except User.DoesNotExist:
        return Response(
            {'error': 'Vendeur non trouvé'},
            status=status.HTTP_404_NOT_FOUND
        )
    except Exception as e:
        logger.error(f"Erreur mise à jour statut vendeur: {str(e)}")
        return Response(
            {'error': str(e)},
            status=status.HTTP_400_BAD_REQUEST
        )
