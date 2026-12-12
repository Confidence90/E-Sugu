"""Données des pages Finances, Transactions, Modération, Événements et Sécurité du tableau de bord admin."""
import csv
from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Max, Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from discussion.models import Discussion
from events.models import Event
from payments.models import Transaction
from users.models import User

from .models import AdminLog, SecurityEvent

# Regroupement des nombreux statuts Stripe / séquestre en quatre familles lisibles.
STATUS_GROUPS = {
    'paid': ['completed', 'held', 'released', 'transferred'],
    'pending': ['pending', 'processing', 'requires_payment_method', 'requires_confirmation', 'requires_action'],
    'failed': ['failed', 'canceled'],
    'refunded': ['refunded'],
}
GROUP_OF_STATUS = {s: group for group, statuses in STATUS_GROUPS.items() for s in statuses}

PERIODS = {'week': timedelta(days=7), 'month': timedelta(days=30), 'year': timedelta(days=365)}


def _money(value):
    return float(value or Decimal('0'))


def _display_name(user):
    if user is None:
        return ''
    full_name = f"{user.first_name or ''} {user.last_name or ''}".strip()
    return full_name or user.email


def _seller_name(user):
    profile = getattr(user, 'vendor_profile', None)
    return getattr(profile, 'shop_name', None) or _display_name(user)


def _paginate(queryset, params, default_size=20):
    try:
        page = max(int(params.get('page', 1)), 1)
        page_size = min(max(int(params.get('page_size', default_size)), 1), 100)
    except (TypeError, ValueError):
        page, page_size = 1, default_size
    count = queryset.count()
    start = (page - 1) * page_size
    return queryset[start:start + page_size], {
        'count': count,
        'page': page,
        'page_size': page_size,
        'total_pages': (count + page_size - 1) // page_size,
    }


def _filter_transactions(params):
    transactions = Transaction.objects.select_related(
        'user', 'seller', 'seller__vendor_profile', 'order', 'listing'
    ).order_by('-created_at')
    period = PERIODS.get(params.get('period', ''))
    if period:
        transactions = transactions.filter(created_at__gte=timezone.now() - period)
    group = params.get('status')
    if group in STATUS_GROUPS:
        transactions = transactions.filter(status__in=STATUS_GROUPS[group])
    method = params.get('method')
    if method and method != 'all':
        transactions = transactions.filter(payment_method=method)
    search = (params.get('search') or '').strip()
    if search:
        transactions = transactions.filter(
            Q(order__order_number__icontains=search)
            | Q(user__email__icontains=search)
            | Q(seller__email__icontains=search)
            | Q(seller__vendor_profile__shop_name__icontains=search)
            | Q(listing__title__icontains=search)
        )
    return transactions


def _transaction_row(t):
    return {
        'id': t.id,
        'created_at': t.created_at,
        'order_number': t.order.order_number if t.order else None,
        'listing': t.listing.title if t.listing_id else '',
        'buyer': _display_name(t.user),
        'seller': _seller_name(t.seller),
        'amount': _money(t.total_amount if t.total_amount is not None else t.amount),
        'commission': _money(t.commission),
        'net_amount': _money(t.net_amount),
        'method': t.payment_method or '',
        'status': t.status,
        'status_label': t.get_status_display(),
        'status_group': GROUP_OF_STATUS.get(t.status, 'pending'),
    }


def _transaction_summary(transactions):
    paid = transactions.filter(status__in=STATUS_GROUPS['paid'])
    totals = paid.aggregate(amount=Sum('total_amount'), commission=Sum('commission'), net=Sum('net_amount'))
    pending = transactions.filter(status__in=STATUS_GROUPS['pending']).aggregate(amount=Sum('total_amount'))
    count = transactions.count()
    settled = transactions.filter(status__in=STATUS_GROUPS['paid'] + STATUS_GROUPS['failed']).count()
    return {
        'total_amount': _money(totals['amount']),
        'commission': _money(totals['commission']),
        'net_amount': _money(totals['net']),
        'pending_amount': _money(pending['amount']),
        'transactions': count,
        'paid_transactions': paid.count(),
        # Part des paiements aboutis parmi ceux qui ont abouti ou échoué.
        'success_rate': round(paid.count() * 100 / settled, 1) if settled else None,
    }


class AdminFinancesView(APIView):
    """GET : totaux payés / commissions / en attente sur la période, et dernières transactions."""
    permission_classes = [IsAuthenticated, IsAdminUser]

    def get(self, request):
        transactions = _filter_transactions(request.query_params)
        return Response({
            'summary': _transaction_summary(transactions),
            'results': [_transaction_row(t) for t in transactions[:100]],
        })


class AdminTransactionsView(APIView):
    """GET : liste paginée et filtrable des paiements (payments.Transaction)."""
    permission_classes = [IsAuthenticated, IsAdminUser]

    def get(self, request):
        transactions = _filter_transactions(request.query_params)
        page, meta = _paginate(transactions, request.query_params)
        methods = (
            Transaction.objects.exclude(payment_method__isnull=True).exclude(payment_method='')
            .values_list('payment_method', flat=True).distinct().order_by('payment_method')
        )
        return Response({
            **meta,
            'summary': _transaction_summary(transactions),
            'methods': list(methods),
            'results': [_transaction_row(t) for t in page],
        })


class AdminTransactionsExportView(APIView):
    """GET : export CSV des transactions, avec les mêmes filtres que la liste."""
    permission_classes = [IsAuthenticated, IsAdminUser]

    def get(self, request):
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = f'attachment; filename="transactions_{timezone.now():%Y%m%d_%H%M%S}.csv"'
        writer = csv.writer(response)
        writer.writerow(['ID', 'Date', 'Commande', 'Annonce', 'Acheteur', 'Vendeur', 'Montant',
                         'Commission', 'Net vendeur', 'Méthode', 'Statut'])
        for t in _filter_transactions(request.query_params):
            row = _transaction_row(t)
            writer.writerow([
                row['id'], t.created_at.strftime('%Y-%m-%d %H:%M'), row['order_number'] or '', row['listing'],
                row['buyer'], row['seller'], row['amount'], row['commission'], row['net_amount'],
                row['method'], row['status_label'],
            ])
        return response


def _discussion_row(d):
    participants = [p for p in (d.participant1, d.participant2) if p is not None]
    last = d.messages.order_by('-created_at').first()
    return {
        'id': d.id,
        'title': d.title or '',
        'discussion_type': d.discussion_type,
        'participants': [{'id': p.id, 'name': _display_name(p), 'email': p.email} for p in participants],
        'last_message': last.content[:200] if last else '',
        'last_message_at': last.created_at if last else None,
        'message_count': d.message_count,
        'is_active': d.is_active,
        'updated_at': d.updated_at,
    }


class AdminDiscussionsView(APIView):
    """GET : discussions à modérer (recherche, filtre actives / bloquées)."""
    permission_classes = [IsAuthenticated, IsAdminUser]

    def get(self, request):
        params = request.query_params
        discussions = Discussion.objects.select_related('participant1', 'participant2').annotate(
            message_count=Count('messages'), last_activity=Max('messages__created_at'),
        ).order_by('-updated_at')
        state = params.get('status')
        if state == 'active':
            discussions = discussions.filter(is_active=True)
        elif state == 'blocked':
            discussions = discussions.filter(is_active=False)
        search = (params.get('search') or '').strip()
        if search:
            discussions = discussions.filter(
                Q(title__icontains=search)
                | Q(participant1__email__icontains=search) | Q(participant2__email__icontains=search)
                | Q(messages__content__icontains=search)
            ).distinct()
        page, meta = _paginate(discussions, params)
        week_ago = timezone.now() - timedelta(days=7)
        return Response({
            **meta,
            'stats': {
                'total': Discussion.objects.count(),
                'active': Discussion.objects.filter(is_active=True).count(),
                'blocked': Discussion.objects.filter(is_active=False).count(),
                'messages_last_7_days': Discussion.objects.filter(messages__created_at__gte=week_ago).aggregate(
                    n=Count('messages'))['n'],
            },
            'results': [_discussion_row(d) for d in page],
        })


class AdminDiscussionModerationView(APIView):
    """PATCH {is_active} : bloque ou réactive une discussion (journalisé)."""
    permission_classes = [IsAuthenticated, IsAdminUser]

    def patch(self, request, pk):
        discussion = get_object_or_404(
            Discussion.objects.select_related('participant1', 'participant2').annotate(message_count=Count('messages')),
            pk=pk,
        )
        if 'is_active' not in request.data:
            return Response({'error': 'Champ is_active requis'}, status=status.HTTP_400_BAD_REQUEST)
        is_active = request.data['is_active'] in (True, 'true', 'True', 1, '1')
        discussion.is_active = is_active
        discussion.save(update_fields=['is_active', 'updated_at'])
        AdminLog.objects.create(
            admin=request.user,
            action='Réactivation discussion' if is_active else 'Blocage discussion',
            details=f"Discussion #{discussion.id} ({discussion.title or 'sans sujet'})",
        )
        return Response(_discussion_row(discussion))


class AdminEventsView(APIView):
    """GET : événements (recherche, filtre de statut) et compteurs par statut."""
    permission_classes = [IsAuthenticated, IsAdminUser]

    def get(self, request):
        params = request.query_params
        events = Event.objects.select_related('user', 'user__vendor_profile').annotate(
            listings_count=Count('event_listings', distinct=True),
            messages_count=Count('chat_messages', distinct=True),
        ).order_by('-start_time')
        state = params.get('status')
        if state in dict(Event.STATUS_CHOICES):
            events = events.filter(status=state)
        search = (params.get('search') or '').strip()
        if search:
            events = events.filter(
                Q(title__icontains=search) | Q(user__email__icontains=search)
                | Q(user__vendor_profile__shop_name__icontains=search)
            )
        page, meta = _paginate(events, params)
        counts = dict(Event.objects.values_list('status').annotate(n=Count('id')))
        return Response({
            **meta,
            'stats': {
                'total': sum(counts.values()),
                **{key: counts.get(key, 0) for key, _ in Event.STATUS_CHOICES},
            },
            'results': [{
                'id': e.id,
                'title': e.title,
                'organizer': _seller_name(e.user),
                'organizer_email': e.user.email,
                'start_time': e.start_time,
                'end_time': e.end_time,
                'status': e.status,
                'status_label': e.get_status_display(),
                'listings_count': e.listings_count,
                'messages_count': e.messages_count,
                'stream_url': e.stream_url,
            } for e in page],
        })


class AdminSecurityView(APIView):
    """GET : journal des événements de sécurité, actions admin récentes et compteurs."""
    permission_classes = [IsAuthenticated, IsAdminUser]

    def get(self, request):
        params = request.query_params
        events = SecurityEvent.objects.all()
        severity = params.get('severity')
        if severity in dict(SecurityEvent.SEVERITY_CHOICES):
            events = events.filter(severity=severity)
        page, meta = _paginate(events, params)
        now = timezone.now()
        week_ago = now - timedelta(days=7)
        return Response({
            **meta,
            'stats': {
                'failed_logins_24h': SecurityEvent.objects.filter(created_at__gte=now - timedelta(hours=24)).count(),
                'high_severity_7d': SecurityEvent.objects.filter(
                    created_at__gte=week_ago, severity__in=['high', 'critical']).count(),
                'inactive_accounts': User.objects.filter(is_active=False).count(),
                'admin_actions_7d': AdminLog.objects.filter(created_at__gte=week_ago).count(),
            },
            'results': [{
                'id': e.id,
                'type': e.event_type,
                'type_label': e.get_event_type_display(),
                'severity': e.severity,
                'email': e.email,
                'ip_address': e.ip_address,
                'details': e.details,
                'created_at': e.created_at,
            } for e in page],
            'admin_logs': [{
                'id': log.id,
                'admin': log.admin.email,
                'action': log.action,
                'details': log.details,
                'created_at': log.created_at,
            } for log in AdminLog.objects.select_related('admin').order_by('-created_at')[:20]],
        })
