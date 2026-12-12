"""Enregistrement des événements de sécurité à partir des signaux d'authentification."""
from datetime import timedelta

from django.contrib.auth.signals import user_login_failed
from django.dispatch import receiver
from django.utils import timezone

# Au-delà de ce nombre d'échecs pour un même e-mail dans la fenêtre, l'événement passe en « élevé ».
REPEATED_FAILURES_THRESHOLD = 5
REPEATED_FAILURES_WINDOW = timedelta(minutes=15)


def client_ip(request):
    if request is None:
        return None
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR', '')
    ip = forwarded.split(',')[0].strip() if forwarded else request.META.get('REMOTE_ADDR')
    return ip or None


@receiver(user_login_failed)
def record_login_failure(sender, credentials, request=None, **kwargs):
    from users.models import User

    from .models import SecurityEvent

    # Seul l'identifiant est conservé, jamais le mot de passe.
    email = (credentials.get('email') or credentials.get('username') or '')[:255]
    since = timezone.now() - REPEATED_FAILURES_WINDOW
    previous = SecurityEvent.objects.filter(
        email__iexact=email, created_at__gte=since,
        event_type__in=['login_failed', 'repeated_login_failures'],
    ).count() if email else 0
    attempts = previous + 1
    repeated = attempts >= REPEATED_FAILURES_THRESHOLD
    SecurityEvent.objects.create(
        event_type='repeated_login_failures' if repeated else 'login_failed',
        severity='high' if repeated else 'medium',
        email=email,
        user=User.objects.filter(email__iexact=email).first() if email else None,
        ip_address=client_ip(request),
        user_agent=(request.META.get('HTTP_USER_AGENT', '') if request else '')[:255],
        details=f"{attempts} échec(s) en 15 min" if repeated else 'Mot de passe ou e-mail incorrect',
    )
