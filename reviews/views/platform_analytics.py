"""Analyses des avis à l'échelle de la plateforme (administrateur)."""
from datetime import timedelta
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.db.models import Avg, Count, Q, Sum
from django.utils import timezone
from django.utils import timezone
from rest_framework.decorators import permission_classes
from ..models import Review
from ..serializers import ReviewSerializer
from users.models import User


        

class AdminPlatformAnalyticsView(APIView):
    """
    Analytics détaillés pour l'admin
    GET /api/reviews/admin/platform-analytics/
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        # Vérifier que l'utilisateur est admin
        if not request.user.is_staff and not request.user.is_superuser:
            return Response(
                {'error': 'Accès réservé aux administrateurs'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Récupérer tous les avis
        all_reviews = Review.objects.all()
        
        # 1. Performance globale
        global_stats = self._get_global_stats(all_reviews)
        
        # 2. Performance par type
        type_stats = self._get_type_stats(all_reviews)
        
        # 3. Tendances temporelles
        time_trends = self._get_time_trends(all_reviews)
        
        # 4. Top performers
        top_performers = self._get_top_performers(all_reviews)
        
        # 5. Problèmes fréquents
        common_issues = self._get_common_issues(all_reviews)
        
        return Response({
            'global_performance': global_stats,
            'by_type': type_stats,
            'time_trends': time_trends,
            'top_performers': top_performers,
            'common_issues': common_issues,
            'recommendations': self._get_recommendations(global_stats, type_stats, common_issues)
        })
    
    def _get_global_stats(self, reviews):
        stats = reviews.aggregate(
            total=Count('id'),
            avg_rating=Avg('rating'),
            verified_count=Count('id', filter=Q(is_verified_purchase=True)),
            helpful_total=Sum('helpful_count'),
            not_helpful_total=Sum('not_helpful_count')
        )
        
        total_reviews = stats['total'] or 0
        avg_rating = stats['avg_rating'] or 0
        
        # Distribution des notes
        rating_dist = {}
        for rating in range(1, 6):
            rating_dist[rating] = reviews.filter(rating=rating).count()
        
        # Pourcentages
        verified_percentage = (stats['verified_count'] / total_reviews * 100) if total_reviews > 0 else 0
        
        # Score d'utilité
        helpful_total = stats['helpful_total'] or 0
        not_helpful_total = stats['not_helpful_total'] or 0
        helpful_percentage = (helpful_total / (helpful_total + not_helpful_total) * 100) if (helpful_total + not_helpful_total) > 0 else 0
        
        return {
            'total_reviews': total_reviews,
            'average_rating': round(avg_rating, 2),
            'verified_percentage': round(verified_percentage, 1),
            'helpful_percentage': round(helpful_percentage, 1),
            'rating_distribution': rating_dist,
            'star_rating': self._get_star_rating(avg_rating)
        }
    
    def _get_type_stats(self, reviews):
        types = ['product', 'seller', 'buyer', 'platform']
        result = {}
        
        for t in types:
            type_reviews = reviews.filter(review_type=t)
            stats = type_reviews.aggregate(
                count=Count('id'),
                avg_rating=Avg('rating'),
                verified=Count('id', filter=Q(is_verified_purchase=True))
            )
            
            result[t] = {
                'count': stats['count'] or 0,
                'average_rating': round(stats['avg_rating'] or 0, 2),
                'verified_count': stats['verified'] or 0,
                'percentage_of_total': round((stats['count'] / reviews.count() * 100), 1) if reviews.count() > 0 else 0
            }
        
        return result
    
    def _get_time_trends(self, reviews):
        from django.utils import timezone
        from datetime import timedelta
        from django.db.models.functions import TruncMonth, TruncWeek
        
        # Tendances mensuelles
        monthly = reviews.annotate(
            month=TruncMonth('created_at')
        ).values('month').annotate(
            count=Count('id'),
            avg_rating=Avg('rating')
        ).order_by('-month')[:12]  # 12 derniers mois (l'ORM ne gère pas l'indexation négative)
        
        # Tendances hebdomadaires (8 dernières semaines)
        eight_weeks_ago = timezone.now() - timedelta(weeks=8)
        weekly = reviews.filter(
            created_at__gte=eight_weeks_ago
        ).annotate(
            week=TruncWeek('created_at')
        ).values('week').annotate(
            count=Count('id'),
            avg_rating=Avg('rating')
        ).order_by('week')
        
        return {
            'monthly': list(reversed(monthly)),
            'weekly': list(weekly),
            'current_month': reviews.filter(
                created_at__month=timezone.now().month,
                created_at__year=timezone.now().year
            ).count(),
            'previous_month': reviews.filter(
                created_at__month=(timezone.now().month - 1),
                created_at__year=timezone.now().year
            ).count() if timezone.now().month > 1 else 0
        }
    
    def _get_top_performers(self, reviews):
        # Top vendeurs
        from django.db.models import Avg, Count
        top_sellers = User.objects.filter(
            is_seller=True,
            received_reviews__isnull=False
        ).annotate(
            avg_rating=Avg('received_reviews__rating'),
            total_reviews=Count('received_reviews'),
            response_rate=self._calculate_response_rate_annotation()
        ).filter(
            total_reviews__gte=5
        ).order_by('-avg_rating')[:10]
        
        sellers_data = []
        for seller in top_sellers:
            sellers_data.append({
                'id': seller.id,
                'name': seller.get_full_name(),
                'shop_name': getattr(seller.vendor_profile, 'shop_name', ''),
                'average_rating': round(seller.avg_rating or 0, 1),
                'total_reviews': seller.total_reviews or 0,
                'response_rate': seller.response_rate or 0,
                'avatar': seller.avatar.url if seller.avatar else None
            })
        
        # Top produits (si vous avez un modèle Listing)
        try:
            from listings.models import Listing
            top_listings = Listing.objects.annotate(
                avg_rating=Avg('reviews__rating'),
                review_count=Count('reviews')
            ).filter(
                review_count__gte=3
            ).order_by('-avg_rating')[:10]
            
            listings_data = []
            for listing in top_listings:
                listings_data.append({
                    'id': listing.id,
                    'title': listing.title,
                    'seller': listing.user.get_full_name(),
                    'average_rating': round(listing.avg_rating or 0, 1),
                    'review_count': listing.review_count or 0,
                    'price': float(listing.price) if listing.price else 0
                })
        except:
            listings_data = []
        
        return {
            'top_sellers': sellers_data,
            'top_listings': listings_data
        }
    
    def _calculate_response_rate_annotation(self):
        from django.db.models import Case, When, Value, IntegerField, Count, Q
        from django.db.models.functions import Cast
        
        return Cast(
            Count(Case(
                When(
                    Q(received_reviews__seller_reply__isnull=False),
                    then=Value(1)
                ),
                output_field=IntegerField()
            )) * 100 / Count('received_reviews'),
            IntegerField()
        )
    
    def _get_common_issues(self, reviews):
        # Avis négatifs (1-3 étoiles)
        negative_reviews = reviews.filter(rating__in=[1, 2, 3])
        
        if not negative_reviews.exists():
            return []
        
        # Analyser les mots-clés dans les commentaires négatifs
        import re
        from collections import Counter
        
        all_comments = " ".join([r.comment.lower() for r in negative_reviews])
        
        # Supprimer les mots vides (stop words en français)
        stop_words = {'le', 'la', 'les', 'un', 'une', 'des', 'du', 'de', 'et', 'ou', 'à', 'au', 'aux', 
                     'pour', 'dans', 'sur', 'avec', 'sans', 'par', 'mais', 'donc', 'or', 'ni', 'car',
                     'je', 'tu', 'il', 'elle', 'nous', 'vous', 'ils', 'elles', 'mon', 'ton', 'son',
                     'notre', 'votre', 'leur', 'ce', 'cet', 'cette', 'ces', 'ne', 'pas', 'très'}
        
        words = re.findall(r'\b\w{4,}\b', all_comments)  # Mots de 4+ lettres
        filtered_words = [word for word in words if word not in stop_words]
        
        word_counts = Counter(filtered_words).most_common(10)
        
        # Catégoriser les problèmes
        categories = {
            'livraison': ['livraison', 'livré', 'retard', 'délai', 'colis', 'expédition'],
            'produit': ['produit', 'qualité', 'défaut', 'cassé', 'endommagé', 'conforme'],
            'service': ['service', 'client', 'réponse', 'contact', 'support', 'aide'],
            'emballage': ['emballage', 'protégé', 'abîmé', 'sous'],
            'communication': ['communication', 'réponse', 'contact', 'message', 'appel']
        }
        
        categorized = {}
        for category, keywords in categories.items():
            category_count = sum(1 for word in filtered_words if word in keywords)
            if category_count > 0:
                categorized[category] = {
                    'count': category_count,
                    'percentage': round((category_count / len(filtered_words) * 100), 1)
                }
        
        return {
            'total_negative': negative_reviews.count(),
            'common_words': [{'word': word, 'count': count} for word, count in word_counts],
            'categories': categorized,
            'sample_reviews': ReviewSerializer(
                negative_reviews.order_by('-created_at')[:5], 
                many=True, 
                context={'request': self.request}
            ).data
        }
    
    def _get_star_rating(self, rating):
        stars = '★★★★★'
        filled = int(rating)
        return stars[:filled] + '☆☆☆☆☆'[filled:]
    
    def _get_recommendations(self, global_stats, type_stats, common_issues):
        recommendations = []
        
        # Recommandation basée sur le taux de réponse
        if 'product' in type_stats:
            product_stats = type_stats['product']
            if product_stats['count'] > 0:
                response_rate = self._calculate_response_rate_for_type('product')
                if response_rate < 50:
                    recommendations.append({
                        'priority': 'medium',
                        'title': 'Améliorer le taux de réponse des vendeurs',
                        'description': f'Seulement {response_rate}% des avis sur les produits reçoivent une réponse.',
                        'action': 'Mettre en place un système de rappel pour les vendeurs'
                    })
        
        # Recommandation basée sur les avis négatifs
        if common_issues.get('total_negative', 0) > 0:
            negative_percentage = (common_issues['total_negative'] / global_stats['total_reviews'] * 100)
            if negative_percentage > 15:
                recommendations.append({
                    'priority': 'high',
                    'title': 'Réduire le nombre d\'avis négatifs',
                    'description': f'{round(negative_percentage, 1)}% des avis sont négatifs (1-3 étoiles).',
                    'action': 'Analyser les causes principales et implémenter des solutions'
                })
        
        # Recommandation basée sur la distribution des notes
        rating_dist = global_stats.get('rating_distribution', {})
        if rating_dist.get(1, 0) + rating_dist.get(2, 0) > rating_dist.get(5, 0):
            recommendations.append({
                'priority': 'high',
                'title': 'Augmenter la satisfaction client',
                'description': 'Plus d\'avis négatifs que d\'avis très positifs.',
                'action': 'Mettre en place un programme de satisfaction client'
            })
        
        return recommendations
    
    def _calculate_response_rate_for_type(self, review_type):

        reviews = Review.objects.filter(review_type=review_type)
        total = reviews.count()
        responded = reviews.filter(seller_reply__isnull=False).count()
        return round((responded / total * 100), 1) if total > 0 else 0
