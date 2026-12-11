"""Administration et modération des avis."""
from datetime import timedelta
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
        
        # Appliquer les filtres
        review_type = request.query_params.get('type')
        if review_type:
            reviews = reviews.filter(review_type=review_type)
        
        rating = request.query_params.get('rating')
        if rating:
            reviews = reviews.filter(rating=rating)
        
        verified = request.query_params.get('verified')
        if verified:
            reviews = reviews.filter(is_verified_purchase=verified.lower() == 'true')
        
        has_reply = request.query_params.get('has_reply')
        if has_reply:
            if has_reply.lower() == 'true':
                reviews = reviews.filter(seller_reply__isnull=False)
            else:
                reviews = reviews.filter(seller_reply__isnull=True)
        
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')
        if date_from:
            reviews = reviews.filter(created_at__gte=date_from)
        if date_to:
            reviews = reviews.filter(created_at__lte=date_to)
        
        search = request.query_params.get('search')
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
                'type': review_type,
                'rating': rating,
                'verified': verified,
                'has_reply': has_reply,
                'date_from': date_from,
                'date_to': date_to,
                'search': search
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
