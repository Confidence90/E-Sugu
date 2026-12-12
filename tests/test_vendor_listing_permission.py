"""Un vendeur approuvé après sa soumission KYC peut publier des produits."""
import pytest
from rest_framework.test import APIClient

from commandes.factories import UserFactory
from users.models import User, VendorProfile

pytestmark = pytest.mark.django_db


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def pending_seller():
    """Vendeur dans l'état laissé par la soumission KYC."""
    user = UserFactory(is_seller=True, role='seller', is_active=True)
    VendorProfile.objects.create(
        user=user, shop_name='Boutique', contact_name='Awa', contact_email=user.email,
        contact_phone='+22370000000', status='pending', verification_status='pending',
    )
    user.is_seller_pending = True
    user.save()
    user.refresh_from_db()
    assert user.is_seller_pending
    return user


def can_list(user):
    res = client_for(user).get('/api/users/check-listing-permission/')
    assert res.status_code == 200
    return res.json()


def test_pending_seller_cannot_list(pending_seller):
    body = can_list(pending_seller)
    assert body['can_create_listings'] is False
    assert 'Votre compte vendeur est en attente de validation' in body['reasons']


def test_explicit_reset_of_pending_is_saved(pending_seller):
    pending_seller.is_seller_pending = False
    pending_seller.save()
    pending_seller.refresh_from_db()
    assert pending_seller.is_seller_pending is False


def test_approval_from_admin_status_route_unblocks_listing(pending_seller):
    admin = UserFactory(is_staff=True, is_superuser=True, is_active=True)
    res = client_for(admin).post(
        f'/api/users/admin/vendors/{pending_seller.id}/status/',
        {'vendor_profile': {'status': 'approved'}}, format='json',
    )
    assert res.status_code == 200, res.content

    pending_seller.refresh_from_db()
    assert pending_seller.is_seller_pending is False
    body = can_list(pending_seller)
    assert body['can_create_listings'] is True, body


def test_approved_profile_clears_pending():
    user = UserFactory(is_seller=True, role='seller', is_active=True)
    User.objects.filter(pk=user.pk).update(is_seller_pending=True)
    VendorProfile.objects.create(user=user, shop_name='B', status='approved', verification_status='verified')
    user.refresh_from_db()
    assert user.is_seller_pending is False
