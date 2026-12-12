from django.urls import path

from .views import PromoCodeCheckView, PromoCodeDetailView, PromoCodeListView

urlpatterns = [
    path('promos/', PromoCodeListView.as_view(), name='promo-codes'),
    path('promos/check/', PromoCodeCheckView.as_view(), name='promo-code-check'),
    path('promos/<int:pk>/', PromoCodeDetailView.as_view(), name='promo-code-detail'),
]
