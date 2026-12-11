"""Gestion des avis par l'administrateur : tableau de bord, liste, modération et avis d'un utilisateur."""
import csv
from datetime import timedelta

from django.http import HttpResponse
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.db.models import Avg, Count, Q, Sum
from django.utils import timezone
from django.db.models.functions import TruncDate
from django.utils import timezone
from rest_framework.decorators import permission_classes
from ..models import Review
from ..serializers import ReviewSerializer
from users.models import User


    


class AdminReviewsDashboardView(APIView):
    """
    Dashboard des avis pour l'administrateur
    GET /api/reviews/admin/dashboard/
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        # Vérifier que l'utilisateur est admin
        if not request.user.is_staff and not request.user.is_superuser:
            return Response(
                {'error': 'Accès réservé aux administrateurs'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # RÉIMPORTER explicitement les fonctions d'agrégation
        from django.db.models import Count, Avg, Q
        
        # Récupérer tous les avis
        all_reviews = Review.objects.all()
        
        # Statistiques globales - UTILISEZ LES FONCTIONS RÉIMPORTÉES
        global_stats = all_reviews.aggregate(
            total_reviews=Count('id'),
            average_rating=Avg('rating'),
            verified_purchases=Count('id', filter=Q(is_verified_purchase=True))
        )
        
        # Statistiques par type
        by_type = {}
        for review_type in ['product', 'seller', 'buyer', 'platform']:
            reviews_by_type = all_reviews.filter(review_type=review_type)
            by_type[review_type] = {
                'count': reviews_by_type.count(),
                'average_rating': reviews_by_type.aggregate(avg=Avg('rating'))['avg'] or 0,
                'verified_purchases': reviews_by_type.filter(is_verified_purchase=True).count()
            }
        
        # Distribution des notes globale
        rating_distribution = {}
        for rating in range(1, 6):
            rating_distribution[rating] = all_reviews.filter(rating=rating).count()
        
        # Top des vendeurs par note
        top_sellers = []
        seller_reviews = all_reviews.filter(review_type='product')
        if seller_reviews.exists():
            top_sellers = User.objects.filter(
                is_seller=True,
                received_reviews__isnull=False
            ).annotate(
                avg_rating=Avg('received_reviews__rating'),
                total_reviews=Count('received_reviews')
            ).filter(
                total_reviews__gte=1
            ).order_by('-avg_rating')[:10]
            
            top_sellers_data = []
            for seller in top_sellers:
                top_sellers_data.append({
                    'id': seller.id,
                    'shop_name': getattr(seller.vendor_profile, 'shop_name', seller.get_full_name()),
                    'average_rating': round(seller.avg_rating or 0, 1),
                    'total_reviews': seller.total_reviews or 0,
                    'avatar': seller.avatar.url if seller.avatar else None
                })
        else:
            top_sellers_data = []
        
        # Avis récents (7 derniers jours)
        from django.utils import timezone
        from datetime import timedelta
        last_7_days = timezone.now() - timedelta(days=7)
        recent_reviews = all_reviews.filter(created_at__gte=last_7_days).count()
        
        # Avis en attente de réponse (tous vendeurs confondus)
        pending_replies = all_reviews.filter(
            review_type='product',
            seller_reply__isnull=True
        ).count()
        
        # Avis avec réponse (pourcentage)
        replied_reviews = all_reviews.filter(
            review_type='product',
            seller_reply__isnull=False
        ).count()
        total_product_reviews = all_reviews.filter(review_type='product').count()
        response_rate = (replied_reviews / total_product_reviews * 100) if total_product_reviews > 0 else 0
        
        # Tendances
        trends = self._get_trends(all_reviews)
        
        return Response({
            'admin': {
                'id': request.user.id,
                'email': request.user.email,
                'name': request.user.get_full_name()
            },
            'global_stats': {
                'total_reviews': global_stats['total_reviews'] or 0,
                'average_rating': round(global_stats['average_rating'] or 0, 2),
                'verified_purchases': global_stats['verified_purchases'] or 0,
                'verified_percentage': (
                    (global_stats['verified_purchases'] / global_stats['total_reviews'] * 100)
                    if global_stats['total_reviews'] > 0 else 0
                ),
                'recent_reviews': recent_reviews,
                'pending_replies': pending_replies,
                'response_rate': round(response_rate, 1)
            },
            'by_type': by_type,
            'rating_distribution': rating_distribution,
            'top_sellers': top_sellers_data,
            'trends': trends
        })
    
    def _get_trends(self, reviews):
        """Calculer les tendances sur 30 jours"""
        from django.db.models import Count, Avg
        from django.db.models.functions import TruncDate
        from django.utils import timezone
        from datetime import timedelta
        
        # Données des 30 derniers jours
        thirty_days_ago = timezone.now() - timedelta(days=30)
        recent_reviews = reviews.filter(created_at__gte=thirty_days_ago)
        
        # Agrégation par jour
        daily_stats = recent_reviews.annotate(
            date=TruncDate('created_at')
        ).values('date').annotate(
            count=Count('id'),
            avg_rating=Avg('rating')
        ).order_by('date')
        
        # Calculer la tendance
        daily_stats_list = list(daily_stats)
        if len(daily_stats_list) >= 2:
            first_day = daily_stats_list[0]
            last_day = daily_stats_list[-1]
            trend = {
                'daily_change': round((last_day['count'] - first_day['count']) / len(daily_stats_list), 1),
                'rating_change': round((last_day['avg_rating'] - first_day['avg_rating']), 2),
                'direction': 'up' if last_day['count'] > first_day['count'] else 'down'
            }
        else:
            trend = {
                'daily_change': 0,
                'rating_change': 0,
                'direction': 'stable'
            }
        
        return {
            'daily_stats': daily_stats_list,
            'trend': trend
        } 


def filter_admin_reviews(reviews, params):
    """Filtres de la liste admin des avis (aussi utilisés par l'export CSV)."""
    # Appliquer les filtres
    review_type = params.get('type')
    if review_type:
        reviews = reviews.filter(review_type=review_type)

    rating = params.get('rating')
    if rating:
        reviews = reviews.filter(rating=rating)

    verified = params.get('verified')
    if verified:
        reviews = reviews.filter(is_verified_purchase=verified.lower() == 'true')

    has_reply = params.get('has_reply')
    if has_reply:
        if has_reply.lower() == 'true':
            reviews = reviews.filter(seller_reply__isnull=False)
        else:
            reviews = reviews.filter(seller_reply__isnull=True)

    date_from = params.get('date_from')
    date_to = params.get('date_to')
    if date_from:
        reviews = reviews.filter(created_at__gte=date_from)
    if date_to:
        reviews = reviews.filter(created_at__lte=date_to)

    search = params.get('search')
    if search:
        reviews = reviews.filter(
            Q(comment__icontains=search) |
            Q(reviewer__email__icontains=search) |
            Q(reviewer__first_name__icontains=search) |
            Q(reviewer__last_name__icontains=search) |
            Q(reviewed__email__icontains=search) |
            Q(reviewed__first_name__icontains=search) |
            Q(reviewed__last_name__icontains=search)
        )
    return reviews


class AdminAllReviewsView(APIView):
    """
    Tous les avis pour l'admin avec filtres
    GET /api/reviews/admin/all/
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        # Vérifier que l'utilisateur est admin
        if not request.user.is_staff and not request.user.is_superuser:
            return Response(
                {'error': 'Accès réservé aux administrateurs'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Récupérer tous les avis avec filtres
        reviews = Review.objects.all().order_by('-created_at')
        
        reviews = filter_admin_reviews(reviews, request.query_params)

        # Pagination
        page = int(request.query_params.get('page', 1))
        page_size = int(request.query_params.get('page_size', 20))
        start = (page - 1) * page_size
        end = start + page_size
        
        total_reviews = reviews.count()
        paginated_reviews = reviews[start:end]
        
        serializer = ReviewSerializer(paginated_reviews, many=True, context={'request': request})
        
        # Statistiques des filtres actuels
        stats = reviews.aggregate(
            total=Count('id'),
            average_rating=Avg('rating'),
            verified_count=Count('id', filter=Q(is_verified_purchase=True))
        )
        
        return Response({
            'filters': {
                key: request.query_params.get(param)
                for key, param in [('type', 'type'), ('rating', 'rating'), ('verified', 'verified'),
                                   ('has_reply', 'has_reply'), ('date_from', 'date_from'),
                                   ('date_to', 'date_to'), ('search', 'search')]
            },
            'stats': {
                'total': stats['total'] or 0,
                'average_rating': round(stats['average_rating'] or 0, 1),
                'verified_percentage': (
                    (stats['verified_count'] / stats['total'] * 100)
                    if stats['total'] > 0 else 0
                )
            },
            'reviews': serializer.data,
            'pagination': {
                'page': page,
                'page_size': page_size,
                'total': total_reviews,
                'total_pages': (total_reviews + page_size - 1) // page_size,
                'has_next': end < total_reviews,
                'has_previous': page > 1
            }
        })


    

class AdminReviewModerationView(APIView):
    """
    Modération des avis pour l'admin
    POST /api/reviews/admin/moderate/<int:review_id>/
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request, review_id):
        # Vérifier que l'utilisateur est admin
        if not request.user.is_staff and not request.user.is_superuser:
            return Response(
                {'error': 'Accès réservé aux administrateurs'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        try:
            review = Review.objects.get(id=review_id)
        except Review.DoesNotExist:
            return Response(
                {'error': 'Avis non trouvé'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        action = request.data.get('action')
        reason = request.data.get('reason', '')
        
        if action == 'delete':
            # Supprimer l'avis
            review_id = review.id
            reviewer_email = review.reviewer.email
            review.delete()
            
            # Mettre à jour les statistiques
            if review.reviewed:
                
                stats = Review.objects.filter(reviewed=review.reviewed).aggregate(
                    avg_rating=Avg('rating'),
                    total_reviews=Count('id')
                )
                review.reviewed.average_rating = stats['avg_rating'] or 0
                review.reviewed.total_reviews = stats['total_reviews'] or 0
                review.reviewed.save()
            
            return Response({
                'message': 'Avis supprimé avec succès',
                'review_id': review_id,
                'reviewer': reviewer_email,
                'action': 'deleted',
                'reason': reason
            })
        
        elif action == 'hide':
            # Masquer l'avis (marquer comme inapproprié)
            review.is_hidden = True
            review.hidden_reason = reason
            review.hidden_by = request.user
            review.hidden_at = timezone.now()
            review.save()
            
            return Response({
                'message': 'Avis masqué avec succès',
                'review_id': review.id,
                'action': 'hidden',
                'reason': reason
            })
        
        elif action == 'unhide':
            # Restaurer un avis masqué
            review.is_hidden = False
            review.hidden_reason = None
            review.hidden_by = None
            review.hidden_at = None
            review.save()
            
            return Response({
                'message': 'Avis restauré avec succès',
                'review_id': review.id,
                'action': 'unhidden'
            })
        
        else:
            return Response(
                {'error': 'Action non valide. Options: delete, hide, unhide'},
                status=status.HTTP_400_BAD_REQUEST
            )


    

class AdminUserReviewsView(APIView):
    """
    Avis pour un utilisateur spécifique (admin view)
    GET /api/reviews/admin/user/<int:user_id>/
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request, user_id):
        # Vérifier que l'utilisateur est admin
        if not request.user.is_staff and not request.user.is_superuser:
            return Response(
                {'error': 'Accès réservé aux administrateurs'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response(
                {'error': 'Utilisateur non trouvé'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Avis donnés par l'utilisateur
        given_reviews = Review.objects.filter(reviewer=user).order_by('-created_at')
        
        # Avis reçus par l'utilisateur
        received_reviews = Review.objects.filter(reviewed=user).order_by('-created_at')
        
        # Statistiques complètes
        given_stats = given_reviews.aggregate(
            total_given=Count('id'),
            avg_given_rating=Avg('rating'),
            helpful_total=Sum('helpful_count'),
            verified_given=Count('id', filter=Q(is_verified_purchase=True))
        )
        
        received_stats = received_reviews.aggregate(
            total_received=Count('id'),
            avg_received_rating=Avg('rating'),
            replied=Count('id', filter=Q(seller_reply__isnull=False)),
        )
        # Le taux se calcule après l'agrégation (on ne compare pas une expression Count à un entier).
        received_stats['response_rate'] = (
            received_stats['replied'] / received_stats['total_received'] * 100
            if received_stats['total_received'] else 0
        )
        
        # Distribution des notes données
        given_distribution = {}
        for rating in range(1, 6):
            given_distribution[rating] = given_reviews.filter(rating=rating).count()
        
        # Distribution des notes reçues
        received_distribution = {}
        for rating in range(1, 6):
            received_distribution[rating] = received_reviews.filter(rating=rating).count()
        
        # Types d'avis donnés
        given_by_type = {}
        for review_type in ['product', 'seller', 'buyer', 'platform']:
            given_by_type[review_type] = given_reviews.filter(review_type=review_type).count()
        
        return Response({
            'user': {
                'id': user.id,
                'email': user.email,
                'full_name': user.get_full_name(),
                'is_seller': user.is_seller,
                'is_active': user.is_active,
                'created_at': user.created_at
            },
            'given_reviews': {
                'total': given_stats['total_given'] or 0,
                'average_rating': round(given_stats['avg_given_rating'] or 0, 1),
                'helpful_total': given_stats['helpful_total'] or 0,
                'verified_count': given_stats['verified_given'] or 0,
                'distribution': given_distribution,
                'by_type': given_by_type,
                'reviews': ReviewSerializer(given_reviews, many=True, context={'request': request}).data
            },
            'received_reviews': {
                'total': received_stats['total_received'] or 0,
                'average_rating': round(received_stats['avg_received_rating'] or 0, 1),
                'response_rate': round(received_stats['response_rate'] or 0, 1),
                'distribution': received_distribution,
                'reviews': ReviewSerializer(received_reviews, many=True, context={'request': request}).data
            }
        })


def reviews_csv_response(reviews, prefix='avis'):
    """Réponse CSV téléchargeable pour une liste d'avis."""
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="{prefix}_{timezone.now():%Y%m%d_%H%M%S}.csv"'
    writer = csv.writer(response)
    writer.writerow(['ID', 'Date', 'Type', 'Note', 'Commentaire', 'Auteur', 'Destinataire', 'Annonce', 'Achat vérifié', 'Réponse vendeur'])
    for review in reviews:
        writer.writerow([
            review.id,
            review.created_at.strftime('%Y-%m-%d %H:%M'),
            review.get_review_type_display(),
            review.rating,
            review.comment,
            review.reviewer.email,
            review.reviewed.email,
            review.listing.title if review.listing else '',
            'oui' if review.is_verified_purchase else 'non',
            review.seller_reply or '',
        ])
    return response


class AdminReviewsExportView(APIView):
    """Export CSV des avis (mêmes filtres que la liste admin)."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not request.user.is_staff and not request.user.is_superuser:
            return Response({'error': 'Accès réservé aux administrateurs'}, status=status.HTTP_403_FORBIDDEN)
        reviews = filter_admin_reviews(
            Review.objects.select_related('reviewer', 'reviewed', 'listing').order_by('-created_at'),
            request.query_params,
        )
        return reviews_csv_response(reviews)
