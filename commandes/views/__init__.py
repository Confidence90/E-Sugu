"""Vues de l'application commandes, regroupées par domaine.

Chaque sous-module contient un groupe cohérent de vues ; ce fichier les
ré-exporte pour que `from .views import ...` (urls.py) continue de fonctionner.
"""
from .orders import (  # noqa: F401
    OrderViewSet,
    CreateOrderView,
    BulkOrderActionView,
    ExportOrdersView,
    BuyerOrdersViewSet,
    SellerOrdersViewSet,
)
from .stats import (  # noqa: F401
    OrderStatsView,
    AdminOrderStatsView,
    UserOrderStatsView,
    AdminDashboardStatsView,
    admin_orders_analytics,
)
from .vendor import (  # noqa: F401
    VendorOrdersView,
    VendorOrderDetailView,
    vendor_orders_debug,
    VendorOrderStatusUpdateView,
)
from .admin_analytics import (  # noqa: F401
    admin_time_series_stats,
    admin_performance_metrics,
    admin_geographic_analysis,
    admin_product_analysis,
    admin_alerts,
    admin_comprehensive_dashboard,
)
from .admin_orders import (  # noqa: F401
    admin_all_orders,
    admin_recent_orders,
    admin_dashboard_recent_orders,
    admin_urgent_orders,
    admin_delivery_alerts,
    admin_confirm_order,
)
from .admin_order_actions import (  # noqa: F401
    admin_order_detail,
    admin_bulk_order_action,
)
from .invoices import (  # noqa: F401
    InvoiceView,
    InvoiceURLView,
)
from .delivery import (  # noqa: F401
    ConfirmDeliveryView,
    DeliveryConfirmationStatusView,
    MarkAsShippedView,
)

__all__ = [
    'OrderViewSet',
    'CreateOrderView',
    'BulkOrderActionView',
    'ExportOrdersView',
    'BuyerOrdersViewSet',
    'SellerOrdersViewSet',
    'OrderStatsView',
    'AdminOrderStatsView',
    'UserOrderStatsView',
    'AdminDashboardStatsView',
    'admin_orders_analytics',
    'VendorOrdersView',
    'VendorOrderDetailView',
    'vendor_orders_debug',
    'VendorOrderStatusUpdateView',
    'admin_time_series_stats',
    'admin_performance_metrics',
    'admin_geographic_analysis',
    'admin_product_analysis',
    'admin_alerts',
    'admin_comprehensive_dashboard',
    'admin_all_orders',
    'admin_recent_orders',
    'admin_dashboard_recent_orders',
    'admin_urgent_orders',
    'admin_delivery_alerts',
    'admin_confirm_order',
    'admin_order_detail',
    'admin_bulk_order_action',
    'InvoiceView',
    'InvoiceURLView',
    'ConfirmDeliveryView',
    'DeliveryConfirmationStatusView',
    'MarkAsShippedView',
]
