"""Serializers de l'application users, regroupés par domaine.

Les vues font `from ..serializers import *` : ce module ré-exporte donc les
serializers de chaque sous-module ainsi que les noms que l'ancien fichier
users/serializers.py importait (modèles, utilitaires...), pour ne rien casser.
"""
# Imports de l'ancien users/serializers.py, conservés pour la compatibilité de `import *`.
from rest_framework import serializers  # noqa: F401
from rest_framework.exceptions import AuthenticationFailed  # noqa: F401
from ..models import *
import logging  # noqa: F401
from django.utils.encoding import force_bytes  # noqa: F401
from django.core.mail import send_mail  # noqa: F401
from django.contrib.auth import authenticate  # noqa: F401
from rest_framework_simplejwt.tokens import RefreshToken, TokenError  # noqa: F401
from django.contrib.auth.tokens import PasswordResetTokenGenerator  # noqa: F401
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode  # noqa: F401
from django.utils.encoding import force_str, smart_bytes  # noqa: F401
from django.contrib.sites.shortcuts import get_current_site  # noqa: F401
from django.urls import reverse  # noqa: F401
from ..utils import *
from django.conf import settings  # noqa: F401
from django.contrib.auth.tokens import default_token_generator  # noqa: F401
from django.core.validators import validate_email  # noqa: F401
from django.core.exceptions import ValidationError  # noqa: F401
import time  # noqa: F401

from .auth import *  # noqa: F401,F403
from .account import *  # noqa: F401,F403
from .vendor import *  # noqa: F401,F403
from .kyc import *  # noqa: F401,F403
from .admin_users import *  # noqa: F401,F403

# Les noms des sous-modules ne sont pas ré-exportés par `import *` (ils masqueraient des noms dans les vues).
__all__ = [n for n in dir() if not n.startswith("_") and n not in {"auth", "account", "vendor", "kyc", "admin_users"}]
