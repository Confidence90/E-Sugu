"""Routes des pages Portefeuille, Avis, Messages et Marketing de l'espace vendeur."""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from commandes.factories import ListingFactory, OrderFactory, UserFactory
from discussion.models import Discussion
from marketing.models import PromoCode
from payments.models import Transaction
from reviews.models import Review
from users.models import VendorProfile

pytestmark = pytest.mark.django_db


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def seller():
    user = UserFactory(is_seller=True, role='seller', is_active=True)
    VendorProfile.objects.create(user=user, shop_name='Boutique test', status='approved', verification_status='verified')
    return user


def _payment(seller, status, amount='10000'):
    listing = ListingFactory(user=seller)
    order = OrderFactory(listing=listing)
    return Transaction.objects.create(
        order=order, listing=listing, user=order.user, seller=seller, quantity=1,
        amount=Decimal(amount), total_amount=Decimal(amount), status=status,
    )


# --- Portefeuille -------------------------------------------------------------

def test_wallet_splits_paid_out_and_escrow(seller):
    _payment(seller, 'released', '10000')   # versé
    _payment(seller, 'held', '20000')       # en séquestre
    _payment(seller, 'pending', '5000')     # pas encore payé
    _payment(UserFactory(is_seller=True), 'released', '99000')  # autre vendeur

    res = client_for(seller).get('/api/users/vendor/wallet/')
    assert res.status_code == 200
    summary = res.json()['summary']
    assert summary['available_balance'] == 9500.0      # 10000 - 5 %
    assert summary['pending_payouts'] == 19000.0       # 20000 - 5 %
    assert summary['commission_paid'] == 1500.0
    assert summary['commission_rate'] == 5.0
    rows = res.json()['results']
    assert len(rows) == 3
    assert {r['stage'] for r in rows} == {'paid_out', 'on_hold', 'pending'}


def test_wallet_is_for_sellers_only():
    assert client_for(UserFactory()).get('/api/users/vendor/wallet/').status_code == 403


# --- Avis ---------------------------------------------------------------------

def test_seller_reviews_include_shop_reviews(seller):
    buyer = UserFactory()
    Review.objects.create(reviewer=buyer, reviewed=seller, rating=4, comment='Vendeur sérieux', review_type='seller')
    Review.objects.create(reviewer=buyer, reviewed=seller, listing=ListingFactory(user=seller), rating=2,
                          comment='Produit moyen', review_type='product')
    client = client_for(seller)
    rating = client.get('/api/reviews/seller/average-rating/').json()
    assert rating['summary']['total_reviews'] == 2
    listing = client.get('/api/reviews/seller/').json()
    assert len(listing['reviews']) == 2


# --- Messages -----------------------------------------------------------------

def test_vendor_message_without_recipient_goes_to_support(seller):
    UserFactory(is_staff=True, is_active=True)                      # simple membre du staff
    admin = UserFactory(is_staff=True, is_superuser=True, is_active=True)
    res = client_for(seller).post('/api/discussion/send-message/', {'content': 'Bonjour le support'}, format='json')
    assert res.status_code == 201
    discussion = Discussion.objects.get(id=res.json()['discussion_id'])
    assert {discussion.participant1, discussion.participant2} == {seller, admin}
    # La discussion apparaît ensuite dans la liste du vendeur.
    assert client_for(seller).get('/api/discussion/discussions/').json()['count'] == 1


def test_message_to_support_without_any_admin_is_explained(seller):
    res = client_for(seller).post('/api/discussion/send-message/', {'content': 'Bonjour'}, format='json')
    assert res.status_code == 503


# --- Codes promo --------------------------------------------------------------

def test_promo_code_crud(seller):
    client = client_for(seller)
    res = client.post('/api/marketing/promos/', {'code': 'soldes2027', 'discount_percent': 20, 'usage_limit': 100},
                      format='json')
    assert res.status_code == 201
    promo_id = res.json()['id']
    assert res.json()['code'] == 'SOLDES2027'
    assert res.json()['status'] == 'active'

    res = client.patch(f'/api/marketing/promos/{promo_id}/', {'is_active': False}, format='json')
    assert res.json()['status'] == 'paused'

    listing = client.get('/api/marketing/promos/').json()
    assert listing['stats'] == {'total': 1, 'active': 0, 'total_uses': 0, 'average_discount': 20.0}

    assert client.delete(f'/api/marketing/promos/{promo_id}/').status_code == 204
    assert not PromoCode.objects.exists()


@pytest.mark.parametrize('payload, field', [
    ({'code': 'a', 'discount_percent': 10}, 'code'),
    ({'code': 'TROPFORT', 'discount_percent': 95}, 'discount_percent'),
    ({'code': 'PASSE', 'discount_percent': 10, 'expires_at': '2000-01-01'}, 'expires_at'),
])
def test_promo_code_validation(seller, payload, field):
    res = client_for(seller).post('/api/marketing/promos/', payload, format='json')
    assert res.status_code == 400
    assert field in res.json()


def test_promo_code_must_be_unique(seller):
    PromoCode.objects.create(seller=UserFactory(is_seller=True), code='UNIQUE', discount_percent=10)
    res = client_for(seller).post('/api/marketing/promos/', {'code': 'unique', 'discount_percent': 10}, format='json')
    assert res.status_code == 400 and 'code' in res.json()


def test_seller_cannot_touch_another_sellers_code(seller):
    other = PromoCode.objects.create(seller=UserFactory(is_seller=True), code='AUTRE', discount_percent=10)
    client = client_for(seller)
    assert client.patch(f'/api/marketing/promos/{other.id}/', {'is_active': False}, format='json').status_code == 404
    assert client.delete(f'/api/marketing/promos/{other.id}/').status_code == 404


def test_promo_codes_are_for_sellers_only():
    assert client_for(UserFactory()).get('/api/marketing/promos/').status_code == 403


def test_buyer_can_check_a_code(seller):
    PromoCode.objects.create(seller=seller, code='BIENVENUE', discount_percent=10)
    PromoCode.objects.create(seller=seller, code='VIEUX', discount_percent=10,
                             expires_at=timezone.localdate() - timedelta(days=1))
    buyer = client_for(UserFactory())
    ok = buyer.get('/api/marketing/promos/check/?code=bienvenue')
    assert ok.status_code == 200 and ok.json()['discount_percent'] == 10
    assert buyer.get('/api/marketing/promos/check/?code=VIEUX').status_code == 404


# --- Statistiques -------------------------------------------------------------

def test_sales_report_includes_orders_of_the_end_date(seller):
    order = OrderFactory(listing=ListingFactory(user=seller))
    order.status = 'delivered'
    order.save()
    today = timezone.localdate().isoformat()
    res = client_for(seller).get(f'/api/users/vendor/sales-report/?start_date={today}&end_date={today}')
    assert res.json()['summary']['total_orders'] == 1
