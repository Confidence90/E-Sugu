"""Routes des pages Finances, Transactions, Modération, Événements et Sécurité (tableau de bord admin)."""
import csv
import io
from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from administration.models import AdminLog, SecurityEvent
from commandes.factories import ListingFactory, OrderFactory, UserFactory
from discussion.models import Discussion, Message
from events.models import Event
from payments.models import Transaction

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin_client():
    client = APIClient()
    client.force_authenticate(UserFactory(is_staff=True, is_superuser=True))
    return client


def _transaction(status, amount='10000', method='card'):
    order = OrderFactory(listing=ListingFactory())
    item = order.items.first()
    return Transaction.objects.create(
        order=order, listing=item.listing, user=order.user, seller=item.listing.user,
        quantity=1, amount=Decimal(amount), total_amount=Decimal(amount),
        commission=Decimal(amount) * Decimal('0.07'), net_amount=Decimal(amount) * Decimal('0.93'),
        status=status, payment_method=method,
    )


@pytest.mark.parametrize('url', [
    '/api/administration/finances/', '/api/administration/transactions/',
    '/api/administration/discussions/', '/api/administration/events/', '/api/administration/security/',
])
def test_admin_pages_are_staff_only(url):
    client = APIClient()
    client.force_authenticate(UserFactory())
    assert client.get(url).status_code == 403


def test_finances_totals_only_count_paid(admin_client):
    _transaction('held', '10000')
    _transaction('pending', '4000')
    _transaction('failed', '9000')
    summary = admin_client.get('/api/administration/finances/').json()['summary']
    assert summary['total_amount'] == 10000
    assert summary['commission'] == 700
    assert summary['pending_amount'] == 4000
    assert summary['transactions'] == 3
    assert summary['success_rate'] == 50.0


def test_transactions_filters_and_export(admin_client):
    _transaction('held', method='card')
    _transaction('failed', method='mobile_money')
    res = admin_client.get('/api/administration/transactions/?status=failed').json()
    assert res['count'] == 1 and res['results'][0]['status_group'] == 'failed'
    assert res['methods'] == ['card', 'mobile_money']
    assert admin_client.get('/api/administration/transactions/?method=card').json()['count'] == 1
    export = admin_client.get('/api/administration/transactions/export/?status=paid')
    rows = list(csv.reader(io.StringIO(export.content.decode())))
    assert len(rows) == 2


def test_block_and_unblock_discussion(admin_client):
    a, b = UserFactory(), UserFactory()
    discussion = Discussion.objects.create(participant1=a, participant2=b, title='Sujet')
    Message.objects.create(discussion=discussion, sender=a, content='Bonjour')
    res = admin_client.patch(f'/api/administration/discussions/{discussion.id}/', {'is_active': False}, format='json')
    assert res.status_code == 200 and res.json()['is_active'] is False
    data = admin_client.get('/api/administration/discussions/?status=blocked').json()
    assert data['count'] == 1 and data['results'][0]['last_message'] == 'Bonjour'
    assert data['stats']['blocked'] == 1
    assert AdminLog.objects.filter(action='Blocage discussion').exists()


def test_events_listing_and_counts(admin_client):
    organizer = UserFactory()
    Event.objects.create(title='Vente flash', description='x', start_time=timezone.now() + timedelta(days=2),
                         user=organizer, status='planned')
    Event.objects.create(title='Passé', description='x', start_time=timezone.now() - timedelta(days=2),
                         user=organizer, status='ended')
    data = admin_client.get('/api/administration/events/?status=planned').json()
    assert data['count'] == 1 and data['results'][0]['title'] == 'Vente flash'
    assert data['stats'] == {'total': 2, 'planned': 1, 'live': 0, 'ended': 1, 'cancelled': 0}


def test_failed_logins_are_recorded_without_password(admin_client):
    user = UserFactory(email='cible@example.com')
    anonymous = APIClient()
    for _ in range(5):
        anonymous.post('/api/users/login/', {'email': user.email, 'password': 'mauvais'}, format='json')
    events = SecurityEvent.objects.filter(email=user.email)
    assert events.count() == 5
    assert events.filter(event_type='repeated_login_failures', severity='high').count() == 1
    assert not events.filter(details__icontains='mauvais').exists()
    data = admin_client.get('/api/administration/security/?severity=high').json()
    assert data['count'] == 1 and data['stats']['failed_logins_24h'] == 5
