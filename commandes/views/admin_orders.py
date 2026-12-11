"""Listes de commandes pour l'administrateur et confirmation de commandes."""
from rest_framework import permissions, status
from rest_framework.response import Response
from ..models import Order, OrderItem
from .. import analytics
from rest_framework.decorators import api_view, permission_classes
from django.utils import timezone
from datetime import timedelta
from django.db.models import Count, Sum, Avg, Q, Prefetch


# Les annonces sont portées par les lignes de commande (OrderItem).
ITEMS_PREFETCH = Prefetch('items', queryset=OrderItem.objects.select_related('listing__user', 'listing__category'))

ORDERING_FIELDS = {'created_at', 'updated_at', 'total_price', 'quantity', 'status', 'order_number'}


def _safe_ordering(value, default='-created_at'):
    """N'accepte que des champs de tri connus (évite une erreur 500 sur un paramètre invalide)."""
    return value if value and value.lstrip('-') in ORDERING_FIELDS else default


def _distinct(orders):
    return Order.objects.filter(id__in=orders.values('id')).select_related('user').prefetch_related(ITEMS_PREFETCH, 'transactions')


def admin_order_data(order):
    """Représentation d'une commande pour le tableau de bord admin (liste et détail)."""
    listing = order.first_listing()
    # Trouver la transaction associée
    transaction = None
    if hasattr(order, 'transactions') and order.transactions.exists():
        transaction_obj = order.transactions.first()
        transaction = {
            'id': transaction_obj.id,
            'status': transaction_obj.status,
            'payment_method': getattr(transaction_obj, 'payment_method', getattr(transaction_obj, 'paymenet_method', '')),
        }

    return {
        'id': order.id,
        'order_number': order.order_number,
        'user': {
            'id': order.user.id,
            'email': order.user.email,
            'first_name': order.user.first_name,
            'last_name': order.user.last_name,
            'phone': getattr(order.user, 'phone', '')
        },
        'listing': {
            'id': listing.id if listing else None,
            'title': listing.title if listing else 'Produit supprimé',
            'price': float(listing.price) if listing else 0,
            'user': {
                'id': listing.user.id if listing else None,
                'email': listing.user.email if listing else '',
                'first_name': listing.user.first_name if listing else '',
                'last_name': listing.user.last_name if listing else ''
            },
            'category': listing.category.name if listing and listing.category else None
        },
        'status': order.status,
        'total_price': float(order.total_price),
        'quantity': order.quantity,
        'shipping_country': order.shipping_country,
        'shipping_method': order.shipping_method,
        'is_packaged': order.is_packaged,
        'created_at': order.created_at.isoformat() if order.created_at else None,
        'updated_at': order.updated_at.isoformat() if order.updated_at else None,
        'customer_notes': order.customer_notes,
        'shipping_address': order.shipping_address,
        'transaction': transaction,
        'items': [
            {
                'id': item.id,
                'listing_id': item.listing_id,
                'title': item.listing.title if item.listing else 'Produit supprimé',
                'quantity': item.quantity,
                'price': float(item.price),
                'seller_email': item.listing.user.email if item.listing and item.listing.user else '',
            }
            for item in order.items.all()
        ],
    }


# Ajoutez cette vue à votre views.py
@api_view(['GET'])
@permission_classes([permissions.IsAdminUser])
def admin_all_orders(request):
    """Toutes les commandes pour l'admin avec pagination"""
    
    # Récupérer les paramètres
    status = request.GET.get('status')
    search = request.GET.get('search')
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')
    ordering = request.GET.get('ordering', '-created_at')
    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    
    # Construire le queryset
    orders = Order.objects.all().select_related('user').prefetch_related(ITEMS_PREFETCH, 'transactions')
    
    # Appliquer les filtres
    if status and status != 'all':
        orders = orders.filter(status=status)
    
    if search:
        orders = orders.filter(
            Q(order_number__icontains=search) |
            Q(user__email__icontains=search) |
            Q(user__first_name__icontains=search) |
            Q(user__last_name__icontains=search) |
            Q(items__listing__title__icontains=search)
        )
    
    if date_from:
        orders = orders.filter(created_at__gte=date_from)
    
    if date_to:
        orders = orders.filter(created_at__lte=date_to)
    
    # Les filtres sur les articles peuvent dupliquer les commandes : on repart des ids.
    orders = _distinct(orders)

    # Ordonner
    orders = orders.order_by(_safe_ordering(ordering))
    
    # Pagination
    total_count = orders.count()
    start = (page - 1) * page_size
    end = start + page_size
    paginated_orders = orders[start:end]
    
    # Préparer les données
    orders_data = []
    for order in paginated_orders:
        orders_data.append(admin_order_data(order))
    
    return Response({
        'count': total_count,
        'next': f'{request.build_absolute_uri(request.path)}?page={page + 1}' if end < total_count else None,
        'previous': f'{request.build_absolute_uri(request.path)}?page={page - 1}' if page > 1 else None,
        'results': orders_data
    })



@api_view(['GET'])
@permission_classes([permissions.IsAdminUser])
def admin_recent_orders(request):
    """
    Commandes récentes pour l'admin avec filtres avancés
    """
    
    # Paramètres de filtrage
    days = int(request.GET.get('days', 7))  # Par défaut 7 derniers jours
    status = request.GET.get('status')
    seller_email = request.GET.get('seller')
    buyer_email = request.GET.get('user')
    min_amount = request.GET.get('min_amount')
    max_amount = request.GET.get('max_amount')
    category = request.GET.get('category')
    search = request.GET.get('search')
    
    # Pagination
    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    ordering = request.GET.get('ordering', '-created_at')
    
    # Date de début (X derniers jours)
    end_date = timezone.now()
    start_date = end_date - timedelta(days=days)
    
    # Construire le queryset
    orders = Order.objects.filter(
        created_at__gte=start_date,
        created_at__lte=end_date
    ).select_related('user').prefetch_related(ITEMS_PREFETCH, 'transactions')
    
    # Appliquer les filtres
    if status and status != 'all':
        orders = orders.filter(status=status)
    
    if seller_email:
        orders = orders.filter(items__listing__user__email__icontains=seller_email)
    
    if buyer_email:
        orders = orders.filter(user__email__icontains=buyer_email)
    
    if min_amount:
        orders = orders.filter(total_price__gte=min_amount)
    
    if max_amount:
        orders = orders.filter(total_price__lte=max_amount)
    
    if category:
        orders = orders.filter(items__listing__category__name__icontains=category)
    
    if search:
        orders = orders.filter(
            Q(order_number__icontains=search) |
            Q(user__email__icontains=search) |
            Q(user__first_name__icontains=search) |
            Q(user__last_name__icontains=search) |
            Q(items__listing__title__icontains=search) |
            Q(items__listing__description__icontains=search) |
            Q(shipping_country__icontains=search) |
            Q(shipping_method__icontains=search)
        )
    
    # Ordonner
    order_by_mapping = {
        'newest': '-created_at',
        'oldest': 'created_at',
        'price_high': '-total_price',
        'price_low': 'total_price',
        'quantity_high': '-quantity',
        'quantity_low': 'quantity'
    }
    
    orders = _distinct(orders)
    order_field = _safe_ordering(order_by_mapping.get(ordering, ordering))
    orders = orders.order_by(order_field)
    
    # Statistiques avant pagination
    total_count = orders.count()
    total_revenue = orders.aggregate(total=Sum('total_price'))['total'] or 0
    avg_order_value = orders.aggregate(avg=Avg('total_price'))['avg'] or 0
    
    # Distribution par statut
    status_distribution = orders.order_by().values('status').annotate(
        count=Count('id'),
        revenue=Sum('total_price')
    )
    
    # Top vendeurs récents
    top_vendors = analytics.top_vendors(
        orders,
        fields=('listing__user__email', 'listing__user__first_name', 'listing__user__last_name'),
        limit=5,
    )
    
    # Pagination
    start = (page - 1) * page_size
    end = start + page_size
    paginated_orders = orders[start:end]
    
    # Préparer les données de réponse
    orders_data = []
    for order in paginated_orders:
        listing = order.first_listing()
        # Récupérer la transaction
        transaction = None
        if hasattr(order, 'transactions') and order.transactions.exists():
            t = order.transactions.first()
            transaction = {
                'id': t.id,
                'status': t.status,
                'payment_method': getattr(t, 'payment_method', getattr(t, 'paymenet_method', '')),
                'amount': float(t.amount) if t.amount else None,
                'created_at': t.created_at.isoformat() if t.created_at else None
            }
        
        # Récupérer tous les items
        items = []
        for item in order.items.all():
            items.append({
                'id': item.id,
                'listing_title': item.listing.title if item.listing else 'Produit supprimé',
                'quantity': item.quantity,
                'unit_price': float(item.price),
                'subtotal': float(item.subtotal()),
                'category': item.listing.category.name if item.listing and item.listing.category else None
            })
        
        # Calculer les jours depuis création
        days_since_creation = (timezone.now() - order.created_at).days if order.created_at else None
        
        orders_data.append({
            'id': order.id,
            'order_number': order.order_number,
            'user': {
                'id': order.user.id,
                'email': order.user.email,
                'first_name': order.user.first_name,
                'last_name': order.user.last_name,
                'phone': getattr(order.user, 'phone', ''),
                'location': getattr(order.user, 'location', '')
            },
            'seller': {
                'id': listing.user.id if listing else None,
                'email': listing.user.email if listing else '',
                'first_name': listing.user.first_name if listing else '',
                'last_name': listing.user.last_name if listing else '',
                'phone': getattr(listing.user, 'phone', '') if listing else ''
            },
            'listing': {
                'id': listing.id if listing else None,
                'title': listing.title if listing else 'Produit supprimé',
                'price': float(listing.price) if listing else 0,
                'category': listing.category.name if listing and listing.category else None,
                'image_url': listing.get_first_image_url() if listing and hasattr(listing, 'get_first_image_url') else None
            },
            'status': order.status,
            'status_display': order.get_status_display(),
            'total_price': float(order.total_price),
            'quantity': order.quantity,
            'items': items,
            'shipping_info': {
                'country': order.shipping_country,
                'method': order.shipping_method,
                'address': order.shipping_address
            },
            'is_packaged': order.is_packaged,
            'created_at': order.created_at.isoformat() if order.created_at else None,
            'updated_at': order.updated_at.isoformat() if order.updated_at else None,
            'customer_notes': order.customer_notes,
            'days_since_creation': days_since_creation,
            'requires_attention': (
                order.status == 'pending' and 
                order.created_at and 
                (timezone.now() - order.created_at).days >= 2
            ) if order.created_at else False,
            'transaction': transaction,
            'actions': {
                'can_update_status': True,
                'can_mark_packaged': not order.is_packaged and order.status in ['confirmed', 'ready_to_ship'],
                'can_cancel': order.status in ['pending', 'confirmed']
            }
        })
    
    # Préparer les métriques
    metrics = {
        'total_orders': total_count,
        'total_revenue': float(total_revenue),
        'avg_order_value': float(avg_order_value),
        'time_period': {
            'days': days,
            'start_date': start_date.strftime('%Y-%m-%d'),
            'end_date': end_date.strftime('%Y-%m-%d')
        },
        'status_distribution': {
            item['status']: {
                'count': item['count'],
                'revenue': float(item['revenue']) if item['revenue'] else 0
            }
            for item in status_distribution
        },
        'top_vendors': [
            {
                'email': vendor['listing__user__email'],
                'name': f"{vendor['listing__user__first_name'] or ''} {vendor['listing__user__last_name'] or ''}".strip(),
                'order_count': vendor['order_count'],
                'total_revenue': float(vendor['total_revenue'] or 0),
                'avg_order_value': float(vendor['total_revenue'] or 0) / vendor['order_count'] if vendor['order_count'] else 0
            }
            for vendor in top_vendors
        ]
    }
    
    # Lien pour la page suivante
    next_url = None
    if end < total_count:
        next_url = request.build_absolute_uri(
            f'{request.path}?page={page + 1}&page_size={page_size}'
        )
    
    previous_url = None
    if page > 1:
        previous_url = request.build_absolute_uri(
            f'{request.path}?page={page - 1}&page_size={page_size}'
        )
    
    return Response({
        'metadata': metrics,
        'pagination': {
            'count': total_count,
            'next': next_url,
            'previous': previous_url,
            'current_page': page,
            'total_pages': (total_count + page_size - 1) // page_size,
            'page_size': page_size
        },
        'filters_applied': {
            'days': days,
            'status': status,
            'seller': seller_email,
            'user': buyer_email,
            'min_amount': min_amount,
            'max_amount': max_amount,
            'category': category,
            'search': search,
            'ordering': ordering
        },
        'orders': orders_data
    })


@api_view(['GET'])
@permission_classes([permissions.IsAdminUser])
def admin_dashboard_recent_orders(request):
    """
    Commandes récentes simplifiées pour le dashboard
    """
    limit = int(request.GET.get('limit', 10))
    days = int(request.GET.get('days', 7))
    
    end_date = timezone.now()
    start_date = end_date - timedelta(days=days)
    
    orders = Order.objects.filter(
        created_at__gte=start_date,
        created_at__lte=end_date
    ).select_related('user').prefetch_related(ITEMS_PREFETCH).order_by('-created_at')[:limit]
    
    orders_data = []
    for order in orders:
        listing = order.first_listing()
        orders_data.append({
            'id': order.id,
            'order_number': order.order_number,
            'user': {
                'email': order.user.email,
                'name': f"{order.user.first_name or ''} {order.user.last_name or ''}".strip()
            },
            'listing_title': listing.title if listing else 'Produit supprimé',
            'total_price': float(order.total_price),
            'quantity': order.quantity,
            'status': order.status,
            'status_display': order.get_status_display(),
            'created_at': order.created_at.isoformat() if order.created_at else None,
            'requires_attention': (
                order.status == 'pending' and 
                order.created_at and 
                (timezone.now() - order.created_at).days >= 2
            ) if order.created_at else False,
            'is_packaged': order.is_packaged,
            'days_ago': (timezone.now() - order.created_at).days if order.created_at else None
        })
    
    return Response({
        'period': {
            'days': days,
            'start_date': start_date.strftime('%Y-%m-%d'),
            'end_date': end_date.strftime('%Y-%m-%d')
        },
        'total_recent_orders': Order.objects.filter(
            created_at__gte=start_date
        ).count(),
        'recent_orders': orders_data
    })


@api_view(['GET'])
@permission_classes([permissions.IsAdminUser])
def admin_urgent_orders(request):
    """
    Commandes nécessitant une attention urgente
    """
    # Commandes en attente depuis plus de 2 jours
    urgent_cutoff = timezone.now() - timedelta(days=2)
    
    urgent_orders = Order.objects.filter(
        Q(status='pending', created_at__lte=urgent_cutoff) |
        Q(status='confirmed', is_packaged=False, created_at__lte=timezone.now() - timedelta(days=1))
    ).select_related('user').prefetch_related(ITEMS_PREFETCH).order_by('created_at')
    
    orders_data = []
    for order in urgent_orders:
        listing = order.first_listing()
        urgency_level = 'high' if order.status == 'pending' and order.created_at <= urgent_cutoff else 'medium'
        
        orders_data.append({
            'id': order.id,
            'order_number': order.order_number,
            'buyer_email': order.user.email,
            'listing_title': listing.title if listing else 'Produit supprimé',
            'status': order.status,
            'total_price': float(order.total_price),
            'created_at': order.created_at.isoformat(),
            'days_pending': (timezone.now() - order.created_at).days,
            'urgency_level': urgency_level,
            'issue': 'pending_too_long' if order.status == 'pending' else 'not_packaged',
            'required_action': 'Approuver la commande' if order.status == 'pending' else 'Emballer la commande'
        })
    
    # Statistiques
    pending_old = Order.objects.filter(
        status='pending', 
        created_at__lte=urgent_cutoff
    ).count()
    
    confirmed_not_packaged = Order.objects.filter(
        status='confirmed', 
        is_packaged=False, 
        created_at__lte=timezone.now() - timedelta(days=1)
    ).count()
    
    return Response({
        'total_urgent': len(orders_data),
        'breakdown': {
            'pending_old': pending_old,
            'confirmed_not_packaged': confirmed_not_packaged
        },
        'urgent_orders': orders_data,
        'last_checked': timezone.now().isoformat()
    })


@api_view(['GET'])
@permission_classes([permissions.IsAdminUser])
def admin_delivery_alerts(request):
    """Alertes pour l'admin sur les livraisons"""
    
    # Commandes expédiées depuis plus de 5 jours sans confirmation
    five_days_ago = timezone.now() - timedelta(days=5)
    late_confirmations = Order.objects.filter(
        status='shipped',
        shipped_at__lte=five_days_ago,
        delivery_confirmed_at__isnull=True
    ).select_related('user').prefetch_related(ITEMS_PREFETCH)
    
    # Commandes qui seront auto-confirmées dans les 24h
    tomorrow = timezone.now() + timedelta(days=1)
    soon_auto_confirm = Order.objects.filter(
        status='shipped',
        delivery_confirmation_deadline__lte=tomorrow,
        delivery_confirmation_deadline__gt=timezone.now(),
        delivery_confirmed_at__isnull=True
    )
    
    return Response({
        'late_confirmations_count': late_confirmations.count(),
        'late_confirmations': [
            {
                'order_id': o.id,
                'order_number': o.order_number,
                'buyer_email': o.user.email,
                'seller_email': (o.first_listing().user.email if o.first_listing() else None),
                'shipped_at': o.shipped_at,
                'days_ago': (timezone.now() - o.shipped_at).days
            }
            for o in late_confirmations[:10]
        ],
        'soon_auto_confirm_count': soon_auto_confirm.count(),
        'soon_auto_confirm': [
            {
                'order_id': o.id,
                'order_number': o.order_number,
                'auto_confirm_date': o.delivery_confirmation_deadline,
                'hours_left': int((o.delivery_confirmation_deadline - timezone.now()).total_seconds() / 3600)
            }
            for o in soon_auto_confirm[:10]
        ]
    })


@api_view(['POST'])
@permission_classes([permissions.IsAdminUser])
def admin_confirm_order(request, order_id):
    try:
        order = Order.objects.get(id=order_id)
        
        if order.status != 'pending':
            return Response({
                'error': f'La commande ne peut pas être confirmée. Statut actuel: {order.status}'
            }, status=400)
        
        # Appeler la méthode de confirmation
        if order.confirm_order():
            return Response({
                'success': True,
                'message': 'Commande confirmée avec succès',
                'order_id': order.id,
                'new_status': order.status
            })
        else:
            return Response({
                'error': 'Impossible de confirmer la commande (stock peut-être insuffisant)'
            }, status=400)
            
    except Order.DoesNotExist:
        return Response({'error': 'Commande non trouvée'}, status=404)
