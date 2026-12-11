"""Statistiques, rapports de ventes et performances du tableau de bord vendeur."""
from rest_framework.views import APIView
from rest_framework.decorators import api_view, permission_classes
from django.db.models import F
from django.utils import timezone
from datetime import timedelta
from commandes.models import Order
from listings.models import Listing, Category
from transactions.models import Transaction, Revenue
from reviews.models import Review
from reviews.serializers import ReviewSerializer
from django.db.models import Sum, Count, Avg, Q
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from ..models import *
from ..serializers import *
import logging
from django.http import JsonResponse
import random
logger = logging.getLogger(__name__)


class VendorStatsView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        """Récupérer toutes les statistiques du vendeur"""
        user = request.user
         # 🔥 AJOUT: Logs de débogage
        logger.info(f"📊 Récupération des stats pour le vendeur: {user.email}")
        # Vérifier que l'utilisateur est un vendeur
        if not user.is_seller:
            return Response(
                {'error': 'Accès réservé aux vendeurs'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Période pour les comparaisons
        today = timezone.now()
        last_30_days = today - timedelta(days=30)
        previous_30_days = last_30_days - timedelta(days=30)
        
        # 🔥 STATISTIQUES DE VENTES
        # Commandes récentes du vendeur
        vendor_orders = Order.objects.filter(listing__user=user)
        
        # Chiffre d'affaires
        current_period_revenue = vendor_orders.filter(
            created_at__gte=last_30_days,
            status='completed'
        ).aggregate(total=Sum('total_price'))['total'] or 0
        
        previous_period_revenue = vendor_orders.filter(
            created_at__range=[previous_30_days, last_30_days],
            status='completed'
        ).aggregate(total=Sum('total_price'))['total'] or 0
        
        revenue_change = self._calculate_percentage_change(
            current_period_revenue, previous_period_revenue
        )
        
        # Nombre de ventes
        current_sales_count = vendor_orders.filter(
            created_at__gte=last_30_days,
            status='completed'
        ).count()
        
        previous_sales_count = vendor_orders.filter(
            created_at__range=[previous_30_days, last_30_days],
            status='completed'
        ).count()
        
        sales_change = self._calculate_percentage_change(
            current_sales_count, previous_sales_count
        )
        
        # 🔥 STATISTIQUES DES PRODUITS
        vendor_listings = Listing.objects.filter(user=user)
        logger.info(f"📈 Vendeur a {vendor_listings.count()} annonces")
        from listings.models import ListingView
        total_views = ListingView.objects.filter(listing__user=user).count()
        logger.info(f"👀 Total des vues pour ce vendeur: {total_views}")
        products_stats = {
            'total': vendor_listings.count(),
            'active': vendor_listings.filter(status='active').count(),
            'out_of_stock': vendor_listings.filter(status='out_of_stock').count(),
            'sold_out': vendor_listings.filter(
                Q(quantity_sold__gte=F('quantity')) | 
                Q(quantity=0)
            ).count(),
            'draft': vendor_listings.filter(status='expired').count(),
        }
        
        # 🔥 STATISTIQUES DES COMMANDES
        orders_stats = {
            'total': vendor_orders.count(),
            'pending': vendor_orders.filter(status='pending').count(),
            'confirmed': vendor_orders.filter(status='confirmed').count(),
            'shipped': vendor_orders.filter(status='shipped').count(),
            'completed': vendor_orders.filter(status='completed').count(),
            'cancelled': vendor_orders.filter(status='cancelled').count(),
        }
        
        # 🔥 AVIS CLIENTS
        vendor_reviews = Review.objects.filter(reviewed=user)
        
        reviews_stats = {
            'total': vendor_reviews.count(),
            'average_rating': vendor_reviews.aggregate(avg=Avg('rating'))['avg'] or 0,
            'rating_distribution': self._get_rating_distribution(vendor_reviews),
            'recent_reviews': self._get_recent_reviews_serialized(vendor_reviews)
        }
        
        # 🔥 PERFORMANCE
        performance_stats = {
            'conversion_rate': self._calculate_conversion_rate(vendor_listings, vendor_orders),
            'average_delivery_time': self._calculate_average_delivery_time(vendor_orders),
            'customer_satisfaction': reviews_stats['average_rating'],
        }
        
        # 🔥 REVENUS ET PORTEFEUILLE
        wallet_stats = {
            'available_balance': self._get_available_balance(user),
            'pending_payouts': self._get_pending_payouts(user),
            'total_earnings': self._get_total_earnings(user),
            'commission_paid': self._get_total_commissions(user),
        }
        
        # 🔥 DONNÉES POUR GRAPHIQUES
        chart_data = {
            'revenue_trend': self._get_revenue_trend(user, 30),
            'sales_trend': self._get_sales_trend(user, 30),
            'top_products': self._get_top_products(user, 5),
        }
        visitor_stats = self._get_visitor_stats(user)
        popular_listings = self._get_popular_listings(user)
        category_stats = self._get_category_stats(user)
        return Response({
            'overview': {
                'revenue': {
                    'current': current_period_revenue,
                    'previous': previous_period_revenue,
                    'change': revenue_change,
                    'currency': 'XOF'
                },
                'sales_count': {
                    'current': current_sales_count,
                    'previous': previous_sales_count,
                    'change': sales_change
                }
            },
            'products': products_stats,
            'orders': orders_stats,
            'reviews': reviews_stats,
            'performance': performance_stats,
            'wallet': wallet_stats,
            'charts': chart_data,
            'visitors': visitor_stats,
            'popular_listings': popular_listings,
            'category_analytics': category_stats,
            'last_updated': timezone.now()
        })
    def _get_recent_reviews_serialized(self, reviews):
        """Sérialiser les avis récents"""
        try:
            from reviews.serializers import ReviewSerializer
            return ReviewSerializer(
                reviews.order_by('-created_at')[:5], 
                many=True
            ).data
        except:
            return []
    
    def _calculate_percentage_change(self, current, previous):
        """Calculer le pourcentage de changement"""
        if previous == 0:
            return 100 if current > 0 else 0
        return round(((current - previous) / previous) * 100, 2)
    
    def _get_rating_distribution(self, reviews):
        """Distribution des notes"""
        distribution = {5: 0, 4: 0, 3: 0, 2: 0, 1: 0}
        for review in reviews:
            if review.rating in distribution:
                distribution[review.rating] += 1
        return distribution
    
    def _calculate_conversion_rate(self, listings, orders):
        """Calculer le taux de conversion"""
        # Si vous n'avez pas de compteur de vues, utilisez une estimation
        total_listings = listings.count()
        total_orders = orders.count()
        
        if total_listings == 0:
            return 0
        
        # Estimation basée sur le nombre de produits vs commandes
        return round((total_orders / total_listings) * 100, 2)
    
    def _calculate_average_delivery_time(self, orders):
        """Calculer le délai moyen de livraison"""
        completed_orders = orders.filter(status='completed')
        if not completed_orders.exists():
            return 0
        
        total_days = 0
        count = 0
        
        for order in completed_orders:
            if order.created_at and hasattr(order, 'delivered_at') and order.delivered_at:
                delivery_time = (order.delivered_at - order.created_at).days
                total_days += delivery_time
                count += 1
        
        return round(total_days / count, 1) if count > 0 else 0
    
    def _get_available_balance(self, user):
        """Solde disponible pour retrait"""
        try:
            completed_transactions = Transaction.objects.filter(
                order__listing__user=user,
                status='success'
            )
            return completed_transactions.aggregate(total=Sum('net_amount'))['total'] or 0
        except:
            return 0
    
    def _get_pending_payouts(self, user):
        """Paiements en attente"""
        try:
            pending_orders = Order.objects.filter(
                listing__user=user,
                status='completed'
            ).exclude(transaction__status='success')
            return pending_orders.aggregate(total=Sum('total_price'))['total'] or 0
        except:
            return 0
    
    def _get_total_earnings(self, user):
        """Revenus totaux"""
        try:
            revenues = Revenue.objects.filter(seller=user)
            return revenues.aggregate(total=Sum('amount'))['total'] or 0
        except:
            return 0
    
    def _get_total_commissions(self, user):
        """Commissions totales payées"""
        try:
            transactions = Transaction.objects.filter(order__listing__user=user)
            return transactions.aggregate(total=Sum('commission'))['total'] or 0
        except:
            return 0
    
    def _get_revenue_trend(self, user, days=30):
        """Tendance des revenus sur X jours"""
        try:
            end_date = timezone.now()
            start_date = end_date - timedelta(days=days)
            
            daily_revenue = []
            for i in range(days):
                date = start_date + timedelta(days=i)
                next_date = date + timedelta(days=1)
                
                revenue = Order.objects.filter(
                    listing__user=user,
                    status='completed',
                    created_at__range=[date, next_date]
                ).aggregate(total=Sum('total_price'))['total'] or 0
                
                daily_revenue.append({
                    'date': date.strftime('%Y-%m-%d'),
                    'revenue': float(revenue)
                })
            
            return daily_revenue
        except:
            return []
    
    def _get_sales_trend(self, user, days=30):
        """Tendance des ventes sur X jours"""
        try:
            end_date = timezone.now()
            start_date = end_date - timedelta(days=days)
            
            daily_sales = []
            for i in range(days):
                date = start_date + timedelta(days=i)
                next_date = date + timedelta(days=1)
                
                sales_count = Order.objects.filter(
                    listing__user=user,
                    status='completed',
                    created_at__range=[date, next_date]
                ).count()
                
                daily_sales.append({
                    'date': date.strftime('%Y-%m-%d'),
                    'sales': sales_count
                })
            
            return daily_sales
        except:
            return []
    
    def _get_top_products(self, user, limit=5):
        """Produits les plus vendus"""
        try:
            from django.db.models import Count
            
            top_products = Listing.objects.filter(
                user=user
            ).annotate(
                total_orders=Count('orders')
            ).order_by('-total_orders')[:limit]
            
            # Serializer basique si le ListingSerializer n'est pas disponible
            return [{
                'id': product.id,
                'title': product.title,
                'price': float(product.price),
                'total_orders': product.total_orders,
                'available_quantity': product.available_quantity
            } for product in top_products]
        except:
            return []
        
        
    def _get_visitor_stats(self, user):
        """Statistiques des visiteurs - VERSION CORRIGÉE"""
        try:
            from listings.models import ListingView
            from django.utils import timezone
            from datetime import timedelta
            
            # IDs des annonces du vendeur
            vendor_listing_ids = Listing.objects.filter(user=user).values_list('id', flat=True)
            
            if not vendor_listing_ids:
                return self._get_empty_visitor_stats()
            
            # Périodes pour la comparaison
            today = timezone.now()
            current_period_start = today - timedelta(days=30)
            previous_period_start = current_period_start - timedelta(days=30)
            previous_period_end = current_period_start
            
            # Vues pour la période actuelle (30 derniers jours)
            current_views = ListingView.objects.filter(
                listing_id__in=vendor_listing_ids,
                viewed_at__gte=current_period_start
            )
            
            # Vues pour la période précédente (30 jours avant)
            previous_views = ListingView.objects.filter(
                listing_id__in=vendor_listing_ids,
                viewed_at__range=[previous_period_start, previous_period_end]
            )
            
            # Calculs réels
            current_total_views = current_views.count()
            current_unique_visitors = current_views.values('ip_address').distinct().count()
            
            previous_total_views = previous_views.count()
            previous_unique_visitors = previous_views.values('ip_address').distinct().count()
            
            # Calcul des pourcentages de changement
            views_change = self._calculate_percentage_change(current_total_views, previous_total_views)
            visitor_change = self._calculate_percentage_change(current_unique_visitors, previous_unique_visitors)
            
            # Vues aujourd'hui
            views_today = ListingView.objects.filter(
                listing_id__in=vendor_listing_ids,
                viewed_at__date=today.date()
            ).count()
            
            return {
                'unique_visitors': {
                    'current': current_unique_visitors,
                    'previous': previous_unique_visitors,
                    'change': visitor_change
                },
                'total_views': {
                    'current': current_total_views,
                    'previous': previous_total_views,
                    'change': views_change
                },
                'views_today': views_today,
                'avg_time_on_site': 2.5  # Vous pouvez implémenter cette logique plus tard
            }
            
        except Exception as e:
            logger.error(f"❌ Erreur stats visiteurs: {str(e)}")
            return self._get_empty_visitor_stats()
            
    #def _get_visitor_stats(self, user):
        """Version temporaire avec données simulées pour testing"""
        # TEMPORAIRE: Simuler des données
        import random
        return {
            'unique_visitors': {
                'current': random.randint(50, 200),
                'previous': random.randint(40, 180),
                'change': random.randint(-20, 50)
            },
            'total_views': {
                'current': random.randint(100, 500),
                'previous': random.randint(80, 450),
                'change': random.randint(-15, 40)
            },
            'views_today': random.randint(5, 25),
            'avg_time_on_site': round(random.uniform(1.5, 4.5), 1)
        }       

    
    def _get_empty_visitor_stats(self):
        """Retourne des stats vides en cas d'erreur"""
        return {
            'unique_visitors': {'current': 0, 'previous': 0, 'change': 0},
            'total_views': {'current': 0, 'previous': 0, 'change': 0},
            'views_today': 0,
            'avg_time_on_site': 0
        }
    
    def _get_popular_listings(self, user, limit=5):
        """Annonces les plus populaires"""
        try:
            from listings.models import ListingView
            
            popular_listings = Listing.objects.filter(user=user).annotate(
                total_views=Count('views'),
                unique_visitors_count=Count('views__ip_address', distinct=True)
            ).order_by('-total_views')[:limit]
            
            return [{
                'id': listing.id,
                'title': listing.title,
                'price': float(listing.price),
                'total_views': listing.total_views or 0,
                'unique_visitors': listing.unique_visitors_count or 0,
                'conversion_rate': self._calculate_listing_conversion_rate(listing),
                'status': listing.status,
                 # Méthode à implémenter
            } for listing in popular_listings]
            
        except Exception as e:
            logger.error(f"Erreur annonces populaires: {str(e)}")
            return []
    
    def _get_category_stats(self, user):
        """Statistiques par catégorie"""
        try:
            from django.db.models import Count, Sum, F
           
            
            # Catégories les plus vendues
            top_categories = Listing.objects.filter(
                user=user,
                orders__status='completed'
            ).values(
                'category__name',
                'category__id'
            ).annotate(
                total_sales=Count('orders'),
                total_revenue=Sum('orders__total_price'),
                #total_views=Sum('views_count'),
                total_listings=Count('id'),
                listings_with_views=Count('id', filter=Q(views_count__gt=0)) ,
                unique_visitors=Sum('unique_visitors')
            ).order_by('-total_sales')[:10]
            
            # Catégories les plus vues
            most_viewed_categories = Listing.objects.filter(
                user=user
            ).values(
                'category__name',
                'category__id'
            ).annotate(
                total_listings=Count('id'),
                listings_with_views=Count('id', filter=Q(views_count__gt=0)),
                total_orders=Count('orders', filter=Q(orders__status='completed'))
            ).order_by('-listings_with_views')[:10] 
            
            return {
                'top_selling_categories': list(top_categories),
                'most_viewed_categories': list(most_viewed_categories),
               
            }
            
        except Exception as e:
            logger.error(f"Erreur stats catégories: {str(e)}")
            return {
                'top_selling_categories': [],
                'most_viewed_categories': []
            }
    
    def _calculate_listing_conversion_rate(self, listing):
        """Taux de conversion d'une annonce"""
        try:
            orders_count = listing.orders.filter(status='completed').count()
            if listing.views_count > 0:
                return round((orders_count / listing.views_count) * 100, 2)
            return 0
        except:
            return 0
    
    def _get_category_performance_metrics(self, user):
        """Métriques de performance par catégorie"""
        try:
            categories = Category.objects.filter(
                listings__user=user
            ).distinct().annotate(
                total_listings=Count('listings', filter=Q(listings__user=user)),
                active_listings=Count('listings', filter=Q(listings__user=user, listings__status='active')),
                total_sales=Count('listings__orders', filter=Q(listings__user=user, listings__orders__status='completed')),
                total_revenue=Sum('listings__orders__total_price', filter=Q(listings__user=user, listings__orders__status='completed')),
                avg_views=Avg('listings__views_count', filter=Q(listings__user=user))
            )
            
            return [{
                'category_id': cat.id,
                'category_name': cat.name,
                'total_listings': cat.total_listings,
                'active_listings': cat.active_listings,
                'total_sales': cat.total_sales or 0,
                'total_revenue': float(cat.total_revenue or 0),
                'average_views': round(cat.avg_views or 0, 1),
                'performance_score': self._calculate_category_performance_score(cat)
            } for cat in categories]
            
        except Exception as e:
            logger.error(f"Erreur métriques catégories: {str(e)}")
            return []
    
    def _calculate_category_performance_score(self, category):
        """Calculer un score de performance pour la catégorie"""
        try:
            score = 0
            if category.total_sales:
                score += category.total_sales * 10
            if category.total_revenue:
                score += float(category.total_revenue) * 0.01
            if category.avg_views:
                score += category.avg_views * 0.5
            return round(score, 2)
        except:
            return 0
    
    def _calculate_avg_time_on_site(self, user):
        """Calculer le temps moyen sur le site (simulation)"""
        # Pour l'instant, retourner une valeur simulée
        # Dans une implémentation réelle, vous utiliseriez des analytics détaillés
        return 2.5  # minutes


class VendorSalesReportView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        """Générer un rapport de ventes personnalisable"""
        user = request.user
        
        if not user.is_seller:
            return Response(
                {'error': 'Accès réservé aux vendeurs'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Paramètres de filtre
        start_date = request.GET.get('start_date')
        end_date = request.GET.get('end_date')
        period = request.GET.get('period', '30d')
        
        # Appliquer les filtres de date
        orders_queryset = Order.objects.filter(listing__user=user)
        
        if start_date and end_date:
            orders_queryset = orders_queryset.filter(
                created_at__range=[start_date, end_date]
            )
        else:
            # Période par défaut : 30 derniers jours
            default_end = timezone.now()
            default_start = default_end - timedelta(days=30)
            orders_queryset = orders_queryset.filter(
                created_at__range=[default_start, default_end]
            )
        
        # Statistiques détaillées
        report_data = {
            'period': {
                'start': start_date or default_start.isoformat(),
                'end': end_date or default_end.isoformat()
            },
            'summary': {
                'total_orders': orders_queryset.count(),
                'completed_orders': orders_queryset.filter(status='completed').count(),
                'total_revenue': orders_queryset.filter(status='completed').aggregate(
                    total=Sum('total_price')
                )['total'] or 0,
                'average_order_value': orders_queryset.filter(status='completed').aggregate(
                    avg=Avg('total_price')
                )['avg'] or 0,
            },
            'orders_by_status': list(orders_queryset.values('status').annotate(
                count=Count('id')
            )),
            'top_products': self._get_top_products_report(user, orders_queryset),
            'daily_breakdown': self._get_daily_breakdown(orders_queryset)
        }
        
        return Response(report_data)
    
    def _get_top_products_report(self, user, orders_queryset):
        """Produits les plus vendus pour le rapport"""
        try:
            top_products = Listing.objects.filter(
                user=user,
                orders__in=orders_queryset
            ).annotate(
                units_sold=Count('orders'),
                revenue=Sum('orders__total_price')
            ).order_by('-revenue')[:10]
            
            return [{
                'id': product.id,
                'title': product.title,
                'units_sold': product.units_sold,
                'revenue': float(product.revenue or 0),
                'price': float(product.price)
            } for product in top_products]
        except:
            return []
    
    def _get_daily_breakdown(self, orders_queryset):
        """Récupérer la répartition quotidienne"""
        try:
            from django.db.models.functions import TruncDate
            
            daily_data = orders_queryset.filter(status='completed').annotate(
                date=TruncDate('created_at')
            ).values('date').annotate(
                orders=Count('id'),
                revenue=Sum('total_price')
            ).order_by('date')
            
            return list(daily_data)
        except:
            return []


# users/views.py - Correction de VendorPerformanceView

class VendorPerformanceView(APIView):
    """Vue pour les indicateurs de performance détaillés"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        user = request.user
        
        if not user.is_seller:
            return Response(
                {'error': 'Accès réservé aux vendeurs'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Périodes de comparaison
        today = timezone.now()  # ✅ CORRECTION : Définir today ici
        periods = {
            'current_month': today.replace(day=1),
            'last_month': (today.replace(day=1) - timedelta(days=1)).replace(day=1),
            'current_quarter': today.replace(month=((today.month-1)//3)*3+1, day=1),
            'last_quarter': (today.replace(month=((today.month-1)//3)*3+1, day=1) - timedelta(days=1)).replace(day=1),
        }
        
        performance_data = {
            'sales_performance': self._get_sales_performance(user, periods, today),  # ✅ Passer today en paramètre
            'product_performance': self._get_product_performance(user),
            'customer_metrics': self._get_customer_metrics(user),
            'financial_metrics': self._get_financial_metrics(user, periods, today),  # ✅ Passer today en paramètre
        }
        
        return Response(performance_data)
    
    def _get_sales_performance(self, user, periods, today):  # ✅ Ajouter today comme paramètre
        """Performance des ventes par période"""
        sales_data = {}
        
        for period_name, start_date in periods.items():
            # ✅ CORRECTION : Utiliser today passé en paramètre
            end_date = today if period_name.startswith('current') else start_date + timedelta(days=32)
            
            orders = Order.objects.filter(
                listing__user=user,
                created_at__range=[start_date, end_date],
                status='completed'
            )
            
            sales_data[period_name] = {
                'total_orders': orders.count(),
                'total_revenue': orders.aggregate(total=Sum('total_price'))['total'] or 0,
                'average_order_value': orders.aggregate(avg=Avg('total_price'))['avg'] or 0,
                'unique_customers': orders.values('buyer').distinct().count(),
            }
        
        return sales_data
    
    def _get_product_performance(self, user):
        """Performance des produits"""
        products = Listing.objects.filter(user=user)
        
        return {
            'total_products': products.count(),
            'products_with_sales': products.filter(orders__isnull=False).distinct().count(),
            'conversion_rate': self._calculate_product_conversion_rate(products),
            'inventory_turnover': self._calculate_inventory_turnover(products),
        }
    
    def _get_customer_metrics(self, user):
        """Métriques clients"""
        orders = Order.objects.filter(listing__user=user, status='completed')
        reviews = Review.objects.filter(listing__user=user)
        
        return {
            'repeat_customers': self._get_repeat_customers_count(orders),
            'customer_satisfaction': reviews.aggregate(avg=Avg('rating'))['avg'] or 0,
            'response_rate': self._calculate_response_rate(reviews),
            'negative_feedback_rate': self._calculate_negative_feedback_rate(reviews),
        }
    
    def _get_financial_metrics(self, user, periods, today):  # ✅ Ajouter today comme paramètre
        """Métriques financières"""
        financial_data = {}
        
        for period_name, start_date in periods.items():
            # ✅ CORRECTION : Utiliser today passé en paramètre
            end_date = today if period_name.startswith('current') else start_date + timedelta(days=32)
            
            transactions = Transaction.objects.filter(
                order__listing__user=user,
                created_at__range=[start_date, end_date],
                status='success'
            )
            
            financial_data[period_name] = {
                'gross_revenue': transactions.aggregate(total=Sum('amount'))['total'] or 0,
                'net_revenue': transactions.aggregate(total=Sum('net_amount'))['total'] or 0,
                'commission_paid': transactions.aggregate(total=Sum('commission'))['total'] or 0,
                'profit_margin': self._calculate_profit_margin(transactions),
            }
        
        return financial_data
    
    def _calculate_product_conversion_rate(self, products):
        """Taux de conversion des produits"""
        # Si vous avez un champ views_count, utilisez-le, sinon estimation
        products_with_views = products.filter(views_count__gt=0) if hasattr(products.first(), 'views_count') else products
        if not products_with_views.exists():
            return 0
        
        if hasattr(products.first(), 'views_count'):
            total_views = sum(product.views_count for product in products_with_views)
        else:
            # Estimation basée sur le nombre de produits
            total_views = products.count() * 100  # Estimation arbitraire
        
        total_orders = sum(product.orders.count() for product in products)
        
        return round((total_orders / total_views) * 100, 2) if total_views > 0 else 0
    
    def _calculate_inventory_turnover(self, products):
        """Rotation des stocks"""
        products_with_sales = products.filter(quantity_sold__gt=0)
        if not products_with_sales.exists():
            return 0
        
        avg_inventory = sum(product.quantity for product in products) / products.count()
        total_sold = sum(product.quantity_sold for product in products_with_sales)
        
        return round(total_sold / avg_inventory, 2) if avg_inventory > 0 else 0
    
    def _get_repeat_customers_count(self, orders):
        """Nombre de clients récurrents"""
        from django.db.models import Count
        customer_orders = orders.values('buyer').annotate(
            order_count=Count('id')
        ).filter(order_count__gt=1)
        
        return customer_orders.count()
    
    def _calculate_response_rate(self, reviews):
        """Taux de réponse aux avis"""
        if not reviews.exists():
            return 0
            
        # Vérifier si le modèle Review a un champ seller_response
        if hasattr(reviews.first(), 'seller_response'):
            responded_reviews = reviews.exclude(seller_response__isnull=True).exclude(seller_response='')
        else:
            # Si le champ n'existe pas, retourner 0
            return 0
            
        return round((responded_reviews.count() / reviews.count()) * 100, 2) if reviews.count() > 0 else 0
    
    def _calculate_negative_feedback_rate(self, reviews):
        """Taux de feedback négatif"""
        if not reviews.exists():
            return 0
            
        negative_reviews = reviews.filter(rating__lte=2)
        return round((negative_reviews.count() / reviews.count()) * 100, 2) if reviews.count() > 0 else 0
    
    def _calculate_profit_margin(self, transactions):
        """Marge bénéficiaire"""
        gross_revenue = transactions.aggregate(total=Sum('amount'))['total'] or 0
        net_revenue = transactions.aggregate(total=Sum('net_amount'))['total'] or 0
        
        return round((net_revenue / gross_revenue) * 100, 2) if gross_revenue > 0 else 0


    
# users/views.py - Statistiques avec accès élargi

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def vendor_quick_stats(request):
    """Statistiques rapides pour le vendeur"""
    user = request.user
    
    # 🔥 ACCÈS ÉLARGI: Autoriser si is_seller OU a un profil vendeur
    if not user.is_seller and not hasattr(user, 'vendor_profile'):
        return JsonResponse({
            'error': 'Accès réservé aux vendeurs',
            'detail': 'Créez d\'abord un profil vendeur pour accéder aux statistiques.',
            'solution': 'POST /api/users/vendor/create-profile/ avec {"shop_name": "Votre boutique"}'
        }, status=403)
    
    try:
        # Commandes du vendeur
        vendor_orders = Order.objects.filter(listing__user=user)
        vendor_listings = Listing.objects.filter(user=user)
        from listings.models import ListingView
        from django.utils import timezone
        from datetime import timedelta
        vendor_listing_ids = vendor_listings.values_list('id', flat=True)

        today = timezone.now()
        last_30_days = today - timedelta(days=30)
        
        current_views = ListingView.objects.filter(
            listing_id__in=vendor_listing_ids,
            viewed_at__gte=last_30_days
        )
        
        # Période précédente (30-60 jours)
        previous_period_start = last_30_days - timedelta(days=30)
        previous_views = ListingView.objects.filter(
            listing_id__in=vendor_listing_ids,
            viewed_at__range=[previous_period_start, last_30_days]
        )
        
        # Calculs
        current_total_views = current_views.count()
        current_unique_visitors = current_views.values('ip_address').distinct().count()
        
        previous_total_views = previous_views.count()
        previous_unique_visitors = previous_views.values('ip_address').distinct().count()
        
        # Pourcentages de changement
        def calculate_change(current, previous):
            if previous == 0:
                return 100 if current > 0 else 0
            return round(((current - previous) / previous) * 100, 2)
        
        views_change = calculate_change(current_total_views, previous_total_views)
        visitor_change = calculate_change(current_unique_visitors, previous_unique_visitors)
        
        # Vues aujourd'hui
        views_today = ListingView.objects.filter(
            listing_id__in=vendor_listing_ids,
            viewed_at__date=today.date()
        ).count()

        # Calcul des statistiques
        stats = {
            'user_status': {
                'is_seller': user.is_seller,
                'has_vendor_profile': hasattr(user, 'vendor_profile'),
                'role': user.role,
                'shop_name': user.vendor_profile.shop_name if hasattr(user, 'vendor_profile') else None
            },
            'orders': {
                'total': vendor_orders.count(),
                'pending': vendor_orders.filter(status='pending').count(),
                'confirmed': vendor_orders.filter(status='confirmed').count(),
                'completed': vendor_orders.filter(status='completed').count(),
                'cancelled': vendor_orders.filter(status='cancelled').count(),
            },
            'products': {
                'total': vendor_listings.count(),
                'active': vendor_listings.filter(status='active').count(),
                'out_of_stock': vendor_listings.filter(status='out_of_stock').count(),
                'draft': vendor_listings.filter(status='expired').count(),
            },
            'financial': {
                'total_revenue': float(vendor_orders.filter(status='completed').aggregate(
                    total=Sum('total_price')
                )['total'] or 0),
                'currency': 'XOF'
            },
            'visitors': {
                'unique_visitors': {
                    'current': current_unique_visitors,
                    'previous': previous_unique_visitors,
                    'change': visitor_change
                },
                'total_views': {
                    'current': current_total_views,
                    'previous': previous_total_views,
                    'change': views_change
                },
                'views_today': views_today,
                'avg_time_on_site': 2.5
            }
        
        }
        
        return JsonResponse(stats)
    
    except Exception as e:
        return JsonResponse({
            'error': str(e)
        }, status=500)


# Dans users/views.py - AJOUTEZ cette vue
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def track_dashboard_view(request):
    """Tracker la vue du dashboard vendeur"""
    user = request.user
    
    try:
        # Incrémenter un compteur de vues dashboard
        # Vous pouvez créer un modèle DashboardView si nécessaire
        from django.core.cache import cache
        cache_key = f"vendor_dashboard_views_{user.id}"
        current_views = cache.get(cache_key, 0)
        cache.set(cache_key, current_views + 1, 60*60*24) # Cache pour 24h
        
        logger.info(f"📊 Dashboard view tracked for vendor {user.email}")
        
        return Response({
            'message': 'Dashboard view tracked',
            'total_dashboard_views': current_views + 1
        })
        
    except Exception as e:
        logger.error(f"Error tracking dashboard view: {str(e)}")
        return Response({'error': str(e)}, status=500)
