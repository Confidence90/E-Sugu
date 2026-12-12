from django.urls import path

from .admin_pages import (
    AdminDiscussionModerationView,
    AdminDiscussionsView,
    AdminEventsView,
    AdminFinancesView,
    AdminSecurityView,
    AdminTransactionsExportView,
    AdminTransactionsView,
)
from .views import (
    KYCApproveView,
    AdminStatsView,
    AdminListingDeleteView,
    AdminEventDeleteView,
    AdminLogListView
)

urlpatterns = [
    path('kyc-approve/<int:pk>/', KYCApproveView.as_view(), name='kyc-approve'),
    path('admin-stats/', AdminStatsView.as_view(), name='admin-stats'),
    path('admin-delete-listing/<int:id>/', AdminListingDeleteView.as_view(), name='admin-delete-listing'),
    path('admin-delete-event/<int:id>/', AdminEventDeleteView.as_view(), name='admin-delete-event'),
    path('admin-logs/', AdminLogListView.as_view(), name='admin-logs'),
    path('finances/', AdminFinancesView.as_view(), name='admin-finances'),
    path('transactions/', AdminTransactionsView.as_view(), name='admin-transactions'),
    path('transactions/export/', AdminTransactionsExportView.as_view(), name='admin-transactions-export'),
    path('discussions/', AdminDiscussionsView.as_view(), name='admin-discussions'),
    path('discussions/<int:pk>/', AdminDiscussionModerationView.as_view(), name='admin-discussion-moderation'),
    path('events/', AdminEventsView.as_view(), name='admin-events'),
    path('security/', AdminSecurityView.as_view(), name='admin-security'),
]
