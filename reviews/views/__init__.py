"""Vues de l'application reviews, regroupées par domaine.

Chaque sous-module contient un groupe cohérent de vues ; ce fichier les
ré-exporte pour que `from .views import ...` (urls.py) continue de fonctionner.
"""
from .reviews import (  # noqa: F401
    ReviewView,
    ReviewDetailView,
    UserReviewsView,
    ReplyToReviewView,
    VoteOnReviewView,
    ListingReviewView,
)
from .platform import (  # noqa: F401
    PlatformReviewsView,
    debug_platform_info,
)
from .seller import (  # noqa: F401
    SellerReviewsView,
    SellerReviewsExportView,
    SellerListingReviewsView,
    SellerPositiveReviewsView,
    SellerPendingReplyView,
    SellerNegativeReviewsView,
)
from .seller_insights import (  # noqa: F401
    SellerAverageRatingView,
    SellerResponseHistoryView,
    SellerReviewAnalyticsView,
)
from .admin_reviews import (  # noqa: F401
    AdminReviewsDashboardView,
    AdminAllReviewsView,
    AdminReviewModerationView,
    AdminUserReviewsView,
    AdminReviewsExportView,
)
from .platform_analytics import (  # noqa: F401
    AdminPlatformAnalyticsView,
)

__all__ = [
    'ReviewView',
    'ReviewDetailView',
    'UserReviewsView',
    'ReplyToReviewView',
    'VoteOnReviewView',
    'ListingReviewView',
    'PlatformReviewsView',
    'debug_platform_info',
    'SellerReviewsView',
    'SellerReviewsExportView',
    'SellerListingReviewsView',
    'SellerAverageRatingView',
    'SellerPositiveReviewsView',
    'SellerPendingReplyView',
    'SellerNegativeReviewsView',
    'SellerResponseHistoryView',
    'SellerReviewAnalyticsView',
    'AdminReviewsDashboardView',
    'AdminAllReviewsView',
    'AdminReviewModerationView',
    'AdminPlatformAnalyticsView',
    'AdminUserReviewsView',
    'AdminReviewsExportView',
]
