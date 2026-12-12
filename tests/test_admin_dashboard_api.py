"""Routes utilisées par le tableau de bord d'administration (esugu-zenith)."""
import csv
import io

import pytest
from rest_framework.test import APIClient

from commandes.factories import CategoryFactory, ListingFactory, OrderFactory, UserFactory
from commandes.models import Order
from payments.models import Transaction
from reviews.models import Review

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin_client():
    client = APIClient()
    client.force_authenticate(UserFactory(is_staff=True, is_superuser=True))
    return client


@pytest.fixture
def buyer_client():
    client = APIClient()
    client.force_authenticate(UserFactory())
    return client


def _paid(order):
    item = order.items.first()
    Transaction.objects.create(
        order=order, listing=item.listing, user=order.user, seller=item.listing.user,
        quantity=item.quantity, amount=item.price, total_amount=item.subtotal(), status='held',
    )


def test_detail_includes_all_items(admin_client):
    order = OrderFactory(listing=ListingFactory())
    res = admin_client.get(f'/api/commandes/admin/all/{order.id}/')
    assert res.status_code == 200
    assert res.data['id'] == order.id
    assert len(res.data['items']) == 1


def test_detail_is_admin_only(buyer_client):
    order = OrderFactory(listing=ListingFactory())
    assert buyer_client.get(f'/api/commandes/admin/all/{order.id}/').status_code == 403


def test_status_workflow_through_model_methods(admin_client):
    order = OrderFactory(listing=ListingFactory(), status='pending')
    url = f'/api/commandes/admin/all/{order.id}/'

    # Une commande en attente ne peut pas être expédiée directement.
    assert admin_client.patch(url, {'status': 'shipped'}, format='json').status_code == 400

    assert admin_client.patch(url, {'status': 'confirmed'}, format='json').data['status'] == 'confirmed'
    res = admin_client.patch(url, {'status': 'shipped', 'is_packaged': True}, format='json')
    assert res.data['status'] == 'shipped' and res.data['is_packaged'] is True
    order.refresh_from_db()
    assert order.shipped_at is not None and order.delivery_confirmation_deadline is not None

    assert admin_client.patch(url, {'status': 'delivered'}, format='json').data['status'] == 'delivered'
    order.refresh_from_db()
    assert order.delivery_confirmed_at is not None


def test_unknown_status_rejected(admin_client):
    order = OrderFactory(listing=ListingFactory())
    res = admin_client.patch(f'/api/commandes/admin/all/{order.id}/', {'status': 'n_importe_quoi'}, format='json')
    assert res.status_code == 400


def test_paid_order_cannot_be_deleted(admin_client):
    unpaid = OrderFactory(listing=ListingFactory())
    paid = OrderFactory(listing=ListingFactory())
    _paid(paid)
    assert admin_client.delete(f'/api/commandes/admin/all/{paid.id}/').status_code == 400
    assert admin_client.delete(f'/api/commandes/admin/all/{unpaid.id}/').status_code == 204
    assert list(Order.objects.values_list('id', flat=True)) == [paid.id]


def test_bulk_action_reports_per_order_errors(admin_client):
    pending = OrderFactory(listing=ListingFactory(), status='pending')
    delivered = OrderFactory(listing=ListingFactory(), status='delivered')
    res = admin_client.post('/api/commandes/admin/bulk-action/',
                            {'order_ids': [pending.id, delivered.id], 'status': 'cancelled'}, format='json')
    assert res.status_code == 200
    assert res.data['updated_ids'] == [pending.id]
    assert [e['id'] for e in res.data['errors']] == [delivered.id]
    pending.refresh_from_db()
    assert pending.status == 'cancelled'


def test_bulk_delete(admin_client):
    orders = [OrderFactory(listing=ListingFactory()) for _ in range(2)]
    res = admin_client.post('/api/commandes/admin/bulk-action/',
                            {'order_ids': [o.id for o in orders], 'action': 'delete'}, format='json')
    assert res.data['updated'] == 2 and not Order.objects.exists()


def test_admin_export_contains_all_orders(admin_client):
    OrderFactory(listing=ListingFactory())
    OrderFactory(listing=ListingFactory())
    res = admin_client.get('/api/commandes/export/')
    rows = list(csv.reader(io.StringIO(res.content.decode())))
    assert len(rows) == 3  # en-tête + 2 commandes


def test_categories_export(admin_client, buyer_client):
    parent = CategoryFactory(name='Mode')
    CategoryFactory(name='Chaussures', parent=parent)
    assert buyer_client.get('/api/categories/export/').status_code == 403
    res = admin_client.get('/api/categories/export/', {'type': 'sub'})
    rows = list(csv.reader(io.StringIO(res.content.decode())))
    assert rows[1][1:3] == ['Chaussures', 'Mode']
    assert len(rows) == 2


def test_reviews_export(admin_client, buyer_client):
    Review.objects.create(reviewer=UserFactory(), reviewed=UserFactory(), rating=5, comment='Parfait', review_type='seller')
    Review.objects.create(reviewer=UserFactory(), reviewed=UserFactory(), rating=1, comment='Mauvais', review_type='seller')
    assert buyer_client.get('/api/reviews/admin/export/').status_code == 403
    res = admin_client.get('/api/reviews/admin/export/', {'rating': 5})
    rows = list(csv.reader(io.StringIO(res.content.decode())))
    assert len(rows) == 2 and rows[1][4] == 'Parfait'


def test_reviews_admin_list_filters(admin_client):
    Review.objects.create(reviewer=UserFactory(), reviewed=UserFactory(), rating=4, comment='Bien', review_type='seller')
    res = admin_client.get('/api/reviews/admin/all/', {'rating': 4, 'search': 'Bien'})
    assert res.status_code == 200
    assert res.data['filters']['rating'] == '4' and res.data['stats']['total'] == 1


def test_kyc_approval_sums_confidence_score(admin_client, settings, tmp_path):
    from django.core.files.uploadedfile import SimpleUploadedFile

    from users.models import VendorKYCRecord, VendorProfile

    settings.MEDIA_ROOT = tmp_path
    seller = UserFactory(role='seller')
    profile, _ = VendorProfile.objects.get_or_create(user=seller, defaults={'shop_name': 'Boutique'})
    image = lambda name: SimpleUploadedFile(name, b'x', content_type='image/png')  # noqa: E731
    record = VendorKYCRecord.objects.create(
        vendor=seller, vendor_profile=profile, id_type='passport',
        id_front_image=image('front.png'), id_back_image=image('back.png'),
        selfie_with_id=image('selfie.png'),
    )

    res = admin_client.post(f'/api/users/admin/kyc/{seller.id}/approve/', {}, format='json')

    assert res.status_code == 200, res.content
    record.refresh_from_db()
    assert record.status == 'approved'
    assert record.confidence_score == 50


def _seller_client(order):
    client = APIClient()
    client.force_authenticate(order.items.first().listing.user)
    return client


def test_seller_cannot_mark_order_delivered():
    order = OrderFactory(listing=ListingFactory())
    order.confirm_order()
    res = _seller_client(order).patch(
        f'/api/commandes/vendor/orders/{order.id}/update-status/', {'status': 'delivered'}, format='json')
    assert res.status_code == 400
    order.refresh_from_db()
    assert order.status == 'confirmed'


def test_seller_ships_confirmed_order():
    order = OrderFactory(listing=ListingFactory())
    order.confirm_order()
    res = _seller_client(order).patch(
        f'/api/commandes/vendor/orders/{order.id}/update-status/', {'status': 'shipped'}, format='json')
    assert res.status_code == 200, res.content
    order.refresh_from_db()
    assert order.status == 'shipped'


def test_vendor_check_status_exposes_shop_status():
    from users.models import VendorProfile

    seller = UserFactory(role='seller')
    VendorProfile.objects.get_or_create(user=seller, defaults={'shop_name': 'Boutique'})
    client = APIClient()
    client.force_authenticate(seller)
    res = client.get('/api/users/vendor/check-status/')
    assert res.status_code == 200
    assert res.json()['vendor_status'] == 'pending'
    assert res.json()['shop_name'] == 'Boutique'
    assert res.json()['kyc_submitted'] is False


def test_login_does_not_log_password(caplog):
    import logging
    UserFactory(email='vendeur.log@example.com')
    with caplog.at_level(logging.DEBUG):
        APIClient().post('/api/users/login/', {'email': 'vendeur.log@example.com', 'password': 'MotDePasseSecret!9'}, format='json')
    assert 'MotDePasseSecret!9' not in caplog.text


def test_seller_reviews_export_only_own_reviews():
    seller, other = UserFactory(), UserFactory()
    buyer = UserFactory()
    Review.objects.create(reviewer=buyer, reviewed=seller, rating=5, comment='Parfait', review_type='seller')
    Review.objects.create(reviewer=buyer, reviewed=other, rating=1, comment='Autre vendeur', review_type='seller')
    client = APIClient()
    client.force_authenticate(seller)
    res = client.get('/api/reviews/seller/export/')
    assert res.status_code == 200
    rows = list(csv.reader(io.StringIO(res.content.decode())))
    assert len(rows) == 2 and rows[1][4] == 'Parfait'
