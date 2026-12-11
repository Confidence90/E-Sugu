"""Vues de l'application listings, regroupées par domaine.

Chaque sous-module contient un groupe cohérent de vues ; ce fichier les
ré-exporte pour que `from .views import ...` (urls.py) continue de fonctionner.
"""
from .listings import (  # noqa: F401
    get_all_subcategories,
    StandardResultsSetPagination,
    IsOwner,
    ListingViewSet,
)
from .orders import (  # noqa: F401
    OrderViewSet,
)
from .tracking import (  # noqa: F401
    track_listing_view,
    get_client_ip,
    test_tracking_view,
)
from .admin_products import (  # noqa: F401
    admin_products_stats,
    admin_bulk_update_products,
    admin_bulk_delete_products,
)

__all__ = [
    'get_all_subcategories',
    'StandardResultsSetPagination',
    'IsOwner',
    'ListingViewSet',
    'OrderViewSet',
    'track_listing_view',
    'get_client_ip',
    'test_tracking_view',
    'admin_products_stats',
    'admin_bulk_update_products',
    'admin_bulk_delete_products',
]
