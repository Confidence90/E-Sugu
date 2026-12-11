"""Fabriques de données pour les tests (sans dépendance externe).

Une commande porte ses annonces via des lignes OrderItem : OrderFactory accepte
un argument `listing` pratique et crée la ligne correspondante.
"""
import itertools

from django.contrib.auth import get_user_model

from categories.models import Category
from listings.models import Listing

from .models import Order, OrderItem

_seq = itertools.count(1)


def UserFactory(**fields):
    n = next(_seq)
    flags = {k: fields.pop(k) for k in ('is_staff', 'is_superuser') if k in fields}
    user = get_user_model().objects.create_user(
        email=fields.pop('email', f'user{n}@example.com'),
        password=fields.pop('password', 'testpass123!'),
        first_name=fields.pop('first_name', 'Prénom'),
        last_name=fields.pop('last_name', f'Nom{n}'),
        username=fields.pop('username', f'user{n}'),
        phone=fields.pop('phone', f'+2237{n:07d}'),
    )
    for name, value in {**flags, **fields}.items():
        setattr(user, name, value)
    if flags or fields:
        user.save()
    return user


def CategoryFactory(**fields):
    fields.setdefault('name', f'Catégorie {next(_seq)}')
    return Category.objects.create(**fields)


def ListingFactory(**fields):
    fields.setdefault('title', f'Annonce {next(_seq)}')
    fields.setdefault('description', 'Description')
    fields.setdefault('price', 10000)
    fields.setdefault('condition', 'new')
    fields.setdefault('quantity', 10)
    if 'user' not in fields:
        fields['user'] = UserFactory(is_seller=True)
    if 'category' not in fields:
        fields['category'] = CategoryFactory()
    return Listing.objects.create(**fields)


def OrderFactory(listing=None, **fields):
    """Crée une commande et, si `listing` est fourni, sa ligne de commande."""
    created_at = fields.pop('created_at', None)
    fields.setdefault('quantity', 1)
    if 'user' not in fields:
        fields['user'] = UserFactory()
    if listing is not None and 'total_price' not in fields:
        fields['total_price'] = listing.price * fields['quantity']
    order = Order.objects.create(**fields)
    if listing is not None:
        OrderItem.objects.create(order=order, listing=listing, quantity=fields['quantity'], price=listing.price)
    if created_at is not None:  # auto_now_add : on force la date après création
        Order.objects.filter(pk=order.pk).update(created_at=created_at)
        order.refresh_from_db()
    return order
