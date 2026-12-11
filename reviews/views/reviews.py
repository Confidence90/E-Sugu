"""Avis : création, détail, avis d'un utilisateur ou d'une annonce, réponses et votes."""
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework import status, generics
from django.shortcuts import get_object_or_404
from django.db.models import Avg, Count, Q
from django.utils import timezone
from django.utils import timezone
from rest_framework.decorators import permission_classes
from ..models import Review
from ..serializers import ReviewSerializer, CreateReviewSerializer, ReplySerializer, VoteSerializer
from users.models import User


class ReviewView(generics.ListCreateAPIView):
    """Vue pour créer et lister des avis"""
    serializer_class = ReviewSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        # Retourne les avis reçus par l'utilisateur connecté
        return Review.objects.filter(reviewed=self.request.user).order_by('-created_at')
    
    def post(self, request, *args, **kwargs):
        serializer = CreateReviewSerializer(data=request.data, context={'reviewer': request.user})
        if serializer.is_valid():
            review = serializer.save(reviewer=request.user)
            
            # Si c'est un achat vérifié, marquer comme tel
            if request.data.get('order_id'):
                # Vérifier si l'utilisateur a effectué un achat
                from commandes.models import Order
                order = Order.objects.filter(
                    buyer=request.user,
                    listing__user=review.reviewed,
                    status='completed'
                ).first()
                if order:
                    review.is_verified_purchase = True
                    review.save()
            
            # Mettre à jour les statistiques
            review.update_rating_stats()
            
            return Response(
                ReviewSerializer(review, context={'request': request}).data,
                status=status.HTTP_201_CREATED
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ReviewDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Vue pour récupérer, mettre à jour ou supprimer un avis"""
    serializer_class = ReviewSerializer
    permission_classes = [IsAuthenticated]
    
    def get_object(self):
        return get_object_or_404(Review, id=self.kwargs['id'])
    
    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        
        # Vérifier que l'utilisateur est bien l'auteur de l'avis
        if instance.reviewer != request.user:
            return Response(
                {'error': "Vous ne pouvez pas modifier cet avis."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Ne permettre que la modification du commentaire
        data = request.data.copy()
        if 'rating' in data:
            data.pop('rating')  # Ne pas permettre la modification de la note
        
        serializer = self.get_serializer(instance, data=data, partial=True)
        if serializer.is_valid():
            serializer.save(is_edited=True, edit_date=timezone.now())
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        
        # Vérifier que l'utilisateur est bien l'auteur de l'avis
        if instance.reviewer != request.user and not request.user.is_staff:
            return Response(
                {'error': "Vous ne pouvez pas supprimer cet avis."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        self.perform_destroy(instance)
        
        # Mettre à jour les statistiques
        instance.update_rating_stats()
        
        return Response(status=status.HTTP_204_NO_CONTENT)


class UserReviewsView(APIView):
    """Avis sur un utilisateur spécifique"""
    permission_classes = [AllowAny]
    
    def get(self, request, user_id):
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response(
                {'error': 'Utilisateur non trouvé'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        reviews = Review.objects.filter(reviewed=user).order_by('-created_at')
        
        # Statistiques
        stats = reviews.aggregate(
            average_rating=Avg('rating'),
            total_reviews=Count('id'),
            verified_purchases=Count('id', filter=Q(is_verified_purchase=True))
        )
        
        # Distribution des notes
        rating_distribution = {}
        for rating in range(1, 6):
            rating_distribution[rating] = reviews.filter(rating=rating).count()
        
        serializer = ReviewSerializer(reviews, many=True, context={'request': request})
        
        return Response({
            'user': {
                'id': user.id,
                'name': user.get_full_name(),
                'average_rating': stats['average_rating'] or 0,
                'total_reviews': stats['total_reviews'] or 0,
            },
            'stats': {
                **stats,
                'rating_distribution': rating_distribution,
                'verified_percentage': (
                    (stats['verified_purchases'] / stats['total_reviews'] * 100) 
                    if stats['total_reviews'] > 0 else 0
                )
            },
            'reviews': serializer.data,
            'can_review': self._can_user_review(request.user, user)
        })
    
    def _can_user_review(self, current_user, target_user):
        """Vérifier si l'utilisateur connecté peut évaluer cet utilisateur"""
        if not current_user.is_authenticated:
            return False
        
        if current_user == target_user:
            return False
        
        # Vérifier s'il y a eu une transaction entre les deux utilisateurs
        from commandes.models import Order
        has_transaction = Order.objects.filter(
            Q(buyer=current_user, listing__user=target_user) |
            Q(buyer=target_user, listing__user=current_user),
            status='completed'
        ).exists()
        
        return has_transaction


class ReplyToReviewView(APIView):
    """Répondre à un avis (pour les vendeurs)"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request, review_id):
        try:
            review = Review.objects.get(id=review_id)
        except Review.DoesNotExist:
            return Response(
                {'error': 'Avis non trouvé'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Vérifier que l'utilisateur est celui qui a été évalué
        if review.reviewed != request.user:
            return Response(
                {'error': 'Vous ne pouvez répondre qu\'aux avis vous concernant'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        serializer = ReplySerializer(data=request.data)
        if serializer.is_valid():
            review.seller_reply = serializer.validated_data['reply']
            review.reply_date = timezone.now()
            review.save()
            
            return Response(
                ReviewSerializer(review, context={'request': request}).data
            )
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class VoteOnReviewView(APIView):
    """Voter sur l'utilité d'un avis"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request, review_id):
        try:
            review = Review.objects.get(id=review_id)
        except Review.DoesNotExist:
            return Response(
                {'error': 'Avis non trouvé'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Empêcher l'auteur de voter sur son propre avis
        if review.reviewer == request.user:
            return Response(
                {'error': 'Vous ne pouvez pas voter sur votre propre avis'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        serializer = VoteSerializer(data=request.data)
        if serializer.is_valid():
            is_helpful = serializer.validated_data['is_helpful']
            
            # Utiliser un système de cache pour empêcher les votes multiples
            cache_key = f"review_vote_{review_id}_{request.user.id}"
            from django.core.cache import cache
            
            if cache.get(cache_key):
                return Response(
                    {'error': 'Vous avez déjà voté sur cet avis'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Mettre à jour les compteurs
            if is_helpful:
                review.helpful_count += 1
            else:
                review.not_helpful_count += 1
            review.save()
            
            # Mettre en cache le vote (24h)
            cache.set(cache_key, True, 60*60*24)
            
            return Response({
                'message': 'Vote enregistré',
                'helpful_count': review.helpful_count,
                'not_helpful_count': review.not_helpful_count,
                'helpful_percentage': review.helpful_score
            })
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ListingReviewView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, listing_id):
        from listings.models import Listing
        from commandes.models import Order

        listing = get_object_or_404(Listing, id=listing_id)

        # Interdire l’auto-évaluation
        if listing.user == request.user:
            return Response(
                {'error': "Vous ne pouvez pas évaluer votre propre annonce."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Vérifier achat confirmé
        has_bought = Order.objects.filter(
            buyer=request.user,
            listing=listing,
            status__in=Order.COMPLETED_STATUSES
        ).exists()

        if not has_bought:
            return Response(
                {'error': "Vous devez avoir acheté ce produit pour l’évaluer."},
                status=status.HTTP_403_FORBIDDEN
            )

        # Empêcher doublon
        if Review.objects.filter(
            reviewer=request.user,
            listing=listing
        ).exists():
            return Response(
                {'error': "Vous avez déjà évalué cette annonce."},
                status=status.HTTP_400_BAD_REQUEST
            )


        rating = request.data.get('rating')
        comment = request.data.get('comment')

        if not rating or not isinstance(rating, int) or rating < 1 or rating > 5:
            return Response({'error': 'Note invalide'}, status=status.HTTP_400_BAD_REQUEST)

        if not comment or len(comment.strip()) < 5:
            return Response({'error': 'Commentaire trop court'}, status=status.HTTP_400_BAD_REQUEST)

        review = Review.objects.create(
            reviewer=request.user,
            reviewed=listing.user,
            rating=rating,
            listing=listing,
            comment=comment.strip(),
            review_type='product',
            is_verified_purchase=True
        )

        review.update_rating_stats()

        return Response(
            ReviewSerializer(review, context={'request': request}).data,
            status=status.HTTP_201_CREATED
        )
