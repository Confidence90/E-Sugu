"""Indicateurs du vendeur sur ses avis : note moyenne, historique des réponses, analyses."""
from datetime import timedelta
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.db.models import Avg, Count, Q
from django.utils import timezone
from django.utils import timezone
from rest_framework.decorators import permission_classes
from ..models import Review

# Avis visibles par le vendeur : sur ses produits et sur sa boutique.
SELLER_REVIEW_TYPES = ('product', 'seller')
from ..serializers import SellerReviewSerializer


    
# reviews/views.py - AJOUTEZ cette vue
class SellerAverageRatingView(APIView):
    """
    Endpoint pour afficher la note moyenne du vendeur
    GET /api/reviews/seller/average-rating/
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        # Vérifier que l'utilisateur est un vendeur
        if not request.user.is_seller:
            return Response(
                {'error': 'Accès réservé aux vendeurs'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Récupérer toutes les statistiques
        reviews = Review.objects.filter(
            reviewed=request.user,
            review_type__in=SELLER_REVIEW_TYPES,
        )
        
        stats = reviews.aggregate(
            average_rating=Avg('rating'),
            total_reviews=Count('id'),
            verified_purchases=Count('id', filter=Q(is_verified_purchase=True)),
            five_star_reviews=Count('id', filter=Q(rating=5)),
            four_star_reviews=Count('id', filter=Q(rating=4))
        )
        
        # Calculer le pourcentage d'avis positifs (4 et 5 étoiles)
        total = stats['total_reviews'] or 0
        positive_reviews = (stats['five_star_reviews'] or 0) + (stats['four_star_reviews'] or 0)
        positive_percentage = (positive_reviews / total * 100) if total > 0 else 0
        
        # Distribution par étoile
        distribution = {}
        for rating in range(1, 6):
            distribution[rating] = reviews.filter(rating=rating).count()
        
        # Avis récents (30 derniers jours)
        from django.utils import timezone
        from datetime import timedelta
        thirty_days_ago = timezone.now() - timedelta(days=30)
        recent_reviews = reviews.filter(created_at__gte=thirty_days_ago).count()
        
        return Response({
            'seller': {
                'id': request.user.id,
                'shop_name': getattr(request.user.vendor_profile, 'shop_name', request.user.get_full_name()),
                'avatar': request.user.avatar.url if request.user.avatar else None
            },
            'average_rating': {
                'value': round(stats['average_rating'] or 0, 1),
                'stars': '★★★★★'[:int(round(stats['average_rating'] or 0))] + '☆☆☆☆☆'[int(round(stats['average_rating'] or 0)):],
                'formatted': f"{round(stats['average_rating'] or 0, 1)}/5"
            },
            'summary': {
                'total_reviews': total,
                'verified_purchases': stats['verified_purchases'] or 0,
                'positive_reviews': positive_reviews,
                'positive_percentage': round(positive_percentage, 1),
                'recent_reviews': recent_reviews
            },
            'distribution': distribution,
            'comparison': {
                'platform_average': 4.2,  # Vous pouvez calculer cette valeur dynamiquement
                'difference': round((stats['average_rating'] or 0) - 4.2, 1) if total > 0 else 0,
                'trend': 'up' if recent_reviews > 0 and positive_percentage > 80 else 'stable'
            }
        })


    
class SellerResponseHistoryView(APIView):
    """
    Historique des réponses données par le vendeur
    GET /api/reviews/seller/response-history/
    """
    def get(self, request):
        if not request.user.is_seller:
            return Response({'error': 'Accès réservé'}, status=403)
        
        replied_reviews = Review.objects.filter(
            reviewed=request.user,
            review_type__in=SELLER_REVIEW_TYPES,
            seller_reply__isnull=False
        ).order_by('-reply_date')
        
        # Analyse des temps de réponse
        response_times = []
        for review in replied_reviews:
            if review.reply_date:
                response_time = (review.reply_date - review.created_at).days
                response_times.append(response_time)
        
        avg_response_time = sum(response_times) / len(response_times) if response_times else 0
        
        return Response({
            'stats': {
                'total_replied': replied_reviews.count(),
                'avg_response_days': round(avg_response_time, 1),
                'recent_responses': replied_reviews.filter(
                    reply_date__gte=timezone.now() - timedelta(days=30)
                ).count()
            },
            'history': SellerReviewSerializer(replied_reviews, many=True, context={'request': request}).data
        })


    
class SellerReviewAnalyticsView(APIView):
    """
    Analytics détaillées pour le vendeur
    GET /api/reviews/seller/analytics/
    """
    def get(self, request):
        from datetime import timedelta
        from django.utils import timezone
        from django.db.models.functions import TruncMonth, TruncWeek
        
        if not request.user.is_seller:
            return Response({'error': 'Accès réservé'}, status=403)
        
        reviews = Review.objects.filter(
            reviewed=request.user,
            review_type__in=SELLER_REVIEW_TYPES,
        )
        
        # Tendances mensuelles
        monthly_trends = reviews.annotate(
            month=TruncMonth('created_at')
        ).values('month').annotate(
            count=Count('id'),
            avg_rating=Avg('rating')
        ).order_by('month')
        
        # Comparaison avec les autres vendeurs (simplifiée)
        all_sellers_avg = Review.objects.filter(
            review_type__in=SELLER_REVIEW_TYPES,
        ).aggregate(avg=Avg('rating'))['avg'] or 0
        
        return Response({
            'seller_performance': {
                'rating_vs_platform': round((reviews.aggregate(avg=Avg('rating'))['avg'] or 0) - all_sellers_avg, 1),
                'response_rate_vs_platform': 25.5,  # À calculer
                'ranking': 'Top 10%'  # À calculer
            },
            'monthly_trends': list(monthly_trends),
            'improvement_areas': self._get_improvement_suggestions(reviews)
        })

    def _get_improvement_suggestions(self, reviews):
        """Pistes d'amélioration déduites des avis produits du vendeur."""
        total = reviews.count()
        if not total:
            return []

        suggestions = []
        negative = reviews.filter(rating__lte=2).count()
        unanswered = reviews.filter(Q(seller_reply__isnull=True) | Q(seller_reply='')).count()
        avg_rating = reviews.aggregate(avg=Avg('rating'))['avg'] or 0

        if negative / total >= 0.2:
            suggestions.append({
                'area': 'product_quality',
                'title': 'Avis négatifs fréquents',
                'description': f"{round(negative / total * 100)}% des avis ont une note de 2 étoiles ou moins.",
                'priority': 'high',
            })
        if unanswered / total >= 0.5:
            suggestions.append({
                'area': 'responsiveness',
                'title': 'Répondre davantage aux avis',
                'description': f"{unanswered} avis sur {total} n'ont pas encore de réponse.",
                'priority': 'medium',
            })
        if avg_rating < 4:
            suggestions.append({
                'area': 'customer_satisfaction',
                'title': 'Améliorer la satisfaction client',
                'description': f"Note moyenne de {round(avg_rating, 1)}/5 sur vos produits.",
                'priority': 'medium' if avg_rating >= 3 else 'high',
            })
        return suggestions
