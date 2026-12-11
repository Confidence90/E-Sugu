"""Statistiques de commandes (utilisateur, vendeur, administrateur)."""
from rest_framework import permissions
from rest_framework.views import APIView
from rest_framework.response import Response
from ..models import Order
from rest_framework.decorators import api_view, permission_classes
from django.utils import timezone
from django.db import models
from datetime import timedelta
from django.db.models import Count, Sum, Avg
from django.db.models.functions import TruncMonth, TruncWeek


class OrderStatsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        
        # Vérifier si l'utilisateur est admin
        is_admin = user.is_staff or user.is_superuser or user.role == 'admin'
        
        if is_admin:
            # 🔥 Admin : voir toutes les commandes
            orders = Order.objects.all()
            stats_type = 'admin'
        else:
            # 🔥 Utilisateur normal : voir seulement ses commandes
            orders = Order.objects.filter(user=user)
            stats_type = 'user'
        
        # Statistiques par statut
        status_stats = {}
        for status_code, status_name in Order.STATUS_CHOICES:
            count = orders.filter(status=status_code).count()
            status_stats[status_name] = count
        
        # Chiffre d'affaires total
        total_revenue = orders.aggregate(total=models.Sum('total_price'))['total'] or 0
        
        # Commandes du mois
        current_month = timezone.now().month
        current_year = timezone.now().year
        monthly_orders = orders.filter(
            created_at__month=current_month,
            created_at__year=current_year
        ).count()
        
        # Préparer la réponse
        response_data = {
            'stats_type': stats_type,
            'total_orders': orders.count(),
            'status_stats': status_stats,
            'total_revenue': float(total_revenue),
            'monthly_orders': monthly_orders,
        }
        
        # Ajouter des statistiques supplémentaires pour l'admin
        if is_admin:
            
            seven_days_ago = timezone.now() - timedelta(days=7)
            
            # Commandes récentes
            recent_orders = orders.filter(
                created_at__gte=seven_days_ago
            ).count()
            
            # Revenue récent
            recent_revenue = orders.filter(
                created_at__gte=seven_days_ago
            ).aggregate(total=Sum('total_price'))['total'] or 0
            
            # Top vendeurs
            
            top_vendors = Order.objects.values(
                'listing__user__email'
            ).annotate(
                order_count=Count('id'),
                total_revenue=Sum('total_price')
            ).order_by('-total_revenue')[:5]
            
            response_data['admin_stats'] = {
                'recent_orders': recent_orders,
                'recent_revenue': float(recent_revenue),
                'average_order_value': float(total_revenue / orders.count()) if orders.count() > 0 else 0,
                'top_vendors': list(top_vendors),
            }
        
        return Response(response_data)  


class AdminOrderStatsView(APIView):
    """Statistiques des commandes pour les administrateurs seulement"""
    permission_classes = [permissions.IsAdminUser]  # 🔥 Admin seulement

    def get(self, request):
        # Récupérer TOUTES les commandes (pas de filtre par user)
        orders = Order.objects.all()
        
        # Statistiques par statut
        status_stats = {}
        for status_code, status_name in Order.STATUS_CHOICES:
            count = orders.filter(status=status_code).count()
            status_stats[status_name] = count
        
        # Chiffre d'affaires total
        total_revenue = orders.aggregate(total=models.Sum('total_price'))['total'] or 0
        
        # Commandes du mois
        current_month = timezone.now().month
        current_year = timezone.now().year
        monthly_orders = orders.filter(
            created_at__month=current_month,
            created_at__year=current_year
        ).count()
        
        # 🔥 Statistiques supplémentaires pour admin
        # Commandes par vendeur
       
        vendor_stats = Order.objects.values(
            'listing__user__email', 
            'listing__user__first_name',
            'listing__user__last_name'
        ).annotate(
            order_count=models.Count('id'),
            total_revenue=models.Sum('total_price')
        ).order_by('-total_revenue')[:10]
        
        # Commandes par période (7 derniers jours)
        from datetime import timedelta
        seven_days_ago = timezone.now() - timedelta(days=7)
        orders_last_7_days = orders.filter(
            created_at__gte=seven_days_ago
        ).count()
        
        revenue_last_7_days = orders.filter(
            created_at__gte=seven_days_ago
        ).aggregate(total=Sum('total_price'))['total'] or 0
        
        return Response({
            'total_orders': orders.count(),
            'status_stats': status_stats,
            'total_revenue': float(total_revenue),
            'monthly_orders': monthly_orders,
            
            # 🔥 Statistiques admin supplémentaires
            'admin_stats': {
                'orders_last_7_days': orders_last_7_days,
                'revenue_last_7_days': float(revenue_last_7_days),
                'average_order_value': float(total_revenue / orders.count()) if orders.count() > 0 else 0,
                'top_vendors': list(vendor_stats),
                'pending_orders': orders.filter(status='pending').count(),
                'completed_orders': orders.filter(status='completed').count(),
                'cancelled_orders': orders.filter(status='cancelled').count(),
            }
        })


class UserOrderStatsView(APIView):
    """Statistiques des commandes pour les utilisateurs normaux seulement"""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        orders = Order.objects.filter(user=user)  # 🔥 Seulement ses commandes
        
        # Statistiques par statut
        status_stats = {}
        for status_code, status_name in Order.STATUS_CHOICES:
            count = orders.filter(status=status_code).count()
            status_stats[status_name] = count
        
        # Chiffre d'affaires total (ses achats)
        total_revenue = orders.aggregate(total=models.Sum('total_price'))['total'] or 0
        
        # Commandes du mois
        current_month = timezone.now().month
        current_year = timezone.now().year
        monthly_orders = orders.filter(
            created_at__month=current_month,
            created_at__year=current_year
        ).count()
        
        # Statistiques spécifiques acheteur
        if user.is_seller or hasattr(user, 'vendor_profile'):
            # Si c'est aussi un vendeur, ajouter ses ventes
            vendor_orders = Order.objects.filter(listing__user=user)
            vendor_revenue = vendor_orders.aggregate(total=Sum('total_price'))['total'] or 0
            
            return Response({
                'user_type': 'seller',
                'total_orders_as_buyer': orders.count(),
                'total_orders_as_seller': vendor_orders.count(),
                'status_stats_as_buyer': status_stats,
                'total_spent': float(total_revenue),
                'total_earned': float(vendor_revenue),
                'monthly_orders': monthly_orders,
                'monthly_sales': vendor_orders.filter(
                    created_at__month=current_month,
                    created_at__year=current_year
                ).count(),
            })
        
        return Response({
            'user_type': 'user',
            'total_orders': orders.count(),
            'status_stats': status_stats,
            'total_revenue': float(total_revenue),
            'monthly_orders': monthly_orders,
        })


class AdminDashboardStatsView(APIView):
    """Statistiques complètes pour le dashboard admin"""
    permission_classes = [permissions.IsAdminUser]
    
    def get(self, request):
        
        
        orders = Order.objects.all()
        today = timezone.now()
        
        # Statistiques de base
        total_orders = orders.count()
        total_revenue = orders.aggregate(total=Sum('total_price'))['total'] or 0
        
        # Statistiques par période
        last_7_days = today - timedelta(days=7)
        last_30_days = today - timedelta(days=30)
        
        orders_last_7_days = orders.filter(created_at__gte=last_7_days).count()
        revenue_last_7_days = orders.filter(
            created_at__gte=last_7_days
        ).aggregate(total=Sum('total_price'))['total'] or 0
        
        # Distribution par statut
        status_distribution = {}
        for status_code, status_name in Order.STATUS_CHOICES:
            count = orders.filter(status=status_code).count()
            status_distribution[status_name] = count
        
        # Tendances quotidiennes (7 derniers jours)
        daily_trends = []
        for i in range(7):
            date = today - timedelta(days=i)
            day_start = date.replace(hour=0, minute=0, second=0, microsecond=0)
            day_end = date.replace(hour=23, minute=59, second=59, microsecond=999999)
            
            day_orders = orders.filter(created_at__range=[day_start, day_end])
            daily_trends.append({
                'date': date.strftime('%Y-%m-%d'),
                'orders': day_orders.count(),
                'revenue': float(day_orders.aggregate(total=Sum('total_price'))['total'] or 0)
            })
        
        # Top vendeurs
        top_vendors = Order.objects.values(
            'listing__user__email',
            'listing__user__first_name',
            'listing__user__last_name'
        ).annotate(
            total_orders=Count('id'),
            total_revenue=Sum('total_price'),
            avg_order_value=Avg('total_price')
        ).order_by('-total_revenue')[:10]
        
        # Top produits
        top_products = Order.objects.values(
            'listing__title',
            'listing__category__name'
        ).annotate(
            times_ordered=Count('id'),
            total_quantity=Sum('quantity'),
            total_revenue=Sum('total_price')
        ).order_by('-total_revenue')[:10]
        
        # Métriques de performance
        avg_order_value = float(total_revenue / total_orders) if total_orders > 0 else 0
        
        # Convertissez les QuerySets en listes
        top_vendors_list = []
        for vendor in top_vendors:
            top_vendors_list.append({
                'email': vendor['listing__user__email'],
                'name': f"{vendor['listing__user__first_name'] or ''} {vendor['listing__user__last_name'] or ''}".strip(),
                'total_orders': vendor['total_orders'],
                'total_revenue': float(vendor['total_revenue'] or 0),
                'avg_order_value': float(vendor['avg_order_value'] or 0)
            })
        
        top_products_list = []
        for product in top_products:
            top_products_list.append({
                'title': product['listing__title'],
                'category': product['listing__category__name'],
                'times_ordered': product['times_ordered'],
                'total_quantity': product['total_quantity'],
                'total_revenue': float(product['total_revenue'] or 0)
            })
        
        return Response({
            'overview': {
                'total_orders': total_orders,
                'total_revenue': float(total_revenue),
                'orders_last_7_days': orders_last_7_days,
                'revenue_last_7_days': float(revenue_last_7_days),
                'avg_order_value': avg_order_value,
            },
            'status_distribution': status_distribution,
            'daily_trends': daily_trends[::-1],  # Inverser pour avoir du plus ancien au plus récent
            'top_vendors': top_vendors_list,
            'top_products': top_products_list,
            'period': {
                'start_date': last_30_days.strftime('%Y-%m-%d'),
                'end_date': today.strftime('%Y-%m-%d')
            }
        })


@api_view(['GET'])
@permission_classes([permissions.IsAdminUser])
def admin_orders_analytics(request):
   
    
    # Commandes par mois
    monthly_stats = Order.objects.annotate(
        month=TruncMonth('created_at')
    ).values('month').annotate(
        orders=Count('id'),
        revenue=Sum('total_price'),
        avg_order_value=Avg('total_price')
    ).order_by('month')
    
    # Commandes par semaine
    weekly_stats = Order.objects.annotate(
        week=TruncWeek('created_at')
    ).values('week').annotate(
        orders=Count('id'),
        revenue=Sum('total_price')
    ).order_by('-week')[:12]
    
    # Conversion des QuerySets
    monthly_data = []
    for stat in monthly_stats:
        monthly_data.append({
            'month': stat['month'].strftime('%Y-%m'),
            'orders': stat['orders'],
            'revenue': float(stat['revenue'] or 0),
            'avg_order_value': float(stat['avg_order_value'] or 0)
        })
    
    weekly_data = []
    for stat in weekly_stats:
        weekly_data.append({
            'week': stat['week'].strftime('%Y-%m-%d'),
            'orders': stat['orders'],
            'revenue': float(stat['revenue'] or 0)
        })
    
    return Response({
        'monthly_analytics': monthly_data,
        'weekly_analytics': weekly_data,
    })
