"""Calcul des statistiques du tableau de bord vendeur.

Les vues (users/views/vendor_stats.py) ne font que vérifier l'accès et renvoyer
le résultat de ces fonctions.
"""
from .dashboard import build_vendor_dashboard
from .performance import build_performance_report
from .quick import build_quick_stats
from .sales_report import build_sales_report
from .wallet import build_wallet

__all__ = ['build_vendor_dashboard', 'build_performance_report', 'build_quick_stats', 'build_sales_report', 'build_wallet']
