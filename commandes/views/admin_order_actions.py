"""Détail, modification et actions groupées sur les commandes, pour l'administrateur.

Les changements de statut passent par les méthodes du modèle (confirmation,
annulation avec restockage, expédition, confirmation de livraison qui libère
le séquestre) plutôt que par une écriture directe du champ.
"""
from django.db import transaction as db_transaction
from rest_framework import permissions, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from ..models import Order
from .admin_orders import ITEMS_PREFETCH, admin_order_data


def apply_admin_status(order, new_status, admin):
    """Applique un changement de statut demandé par l'admin. Renvoie un message d'erreur ou None."""
    if new_status == order.status:
        return None
    if new_status == 'confirmed':
        return None if order.confirm_order() else f"Impossible de confirmer une commande « {order.status} »."
    if new_status == 'cancelled':
        return None if order.cancel_order() else f"Impossible d'annuler une commande « {order.status} »."
    if new_status == 'shipped':
        if order.status not in ('confirmed', 'ready_to_ship'):
            return f"Seule une commande confirmée peut être expédiée (statut actuel : « {order.status} »)."
        order.mark_as_shipped()
        return None
    if new_status == 'delivered':
        ok, message = order.confirm_delivery(confirmed_by=admin)
        return None if ok else message
    if new_status == 'ready_to_ship':
        if order.status != 'confirmed':
            return "Seule une commande confirmée peut être prête à expédier."
        order.status = new_status
        order.save(update_fields=['status', 'updated_at'])
        return None
    return f"Statut non pris en charge : « {new_status} »."


def apply_admin_update(order, data, admin):
    """Applique `status` et/ou `is_packaged`. Renvoie un message d'erreur ou None."""
    if 'status' in data and data['status']:
        error = apply_admin_status(order, data['status'], admin)
        if error:
            return error
    if 'is_packaged' in data:
        order.is_packaged = bool(data['is_packaged'])
        order.save(update_fields=['is_packaged', 'updated_at'])
    return None


def delete_error(order):
    """Une commande payée garde sa trace comptable : on l'annule au lieu de la supprimer."""
    if order.transactions.filter(status__in=Order.PAID_TRANSACTION_STATUSES).exists():
        return f"La commande {order.order_number} a été payée : annulez-la au lieu de la supprimer."
    return None


def _get_order(pk):
    return Order.objects.select_related('user').prefetch_related(ITEMS_PREFETCH, 'transactions').filter(pk=pk).first()


@api_view(['GET', 'PATCH', 'DELETE'])
@permission_classes([permissions.IsAdminUser])
def admin_order_detail(request, pk):
    order = _get_order(pk)
    if order is None:
        return Response({'error': 'Commande non trouvée'}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'DELETE':
        error = delete_error(order)
        if error:
            return Response({'error': error}, status=status.HTTP_400_BAD_REQUEST)
        order.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    if request.method == 'PATCH':
        with db_transaction.atomic():
            error = apply_admin_update(order, request.data, request.user)
        if error:
            return Response({'error': error}, status=status.HTTP_400_BAD_REQUEST)
        order = _get_order(pk)

    return Response(admin_order_data(order))


@api_view(['POST'])
@permission_classes([permissions.IsAdminUser])
def admin_bulk_order_action(request):
    """Actions groupées : {order_ids, status?, is_packaged?} ou {order_ids, action: 'delete'}."""
    order_ids = request.data.get('order_ids') or []
    orders = list(Order.objects.filter(id__in=order_ids))
    updated, errors = [], []

    for order in orders:
        with db_transaction.atomic():
            if request.data.get('action') == 'delete':
                error = delete_error(order)
                if not error:
                    order.delete()
            else:
                error = apply_admin_update(order, request.data, request.user)
        if error:
            errors.append({'id': order.id, 'error': error})
        else:
            updated.append(order.id)

    return Response({'updated': len(updated), 'updated_ids': updated, 'errors': errors})
