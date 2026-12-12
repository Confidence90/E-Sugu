from django.db import models
from users.models import User

class AdminLog(models.Model):
    admin = models.ForeignKey(User, on_delete=models.CASCADE, related_name='admin_logs')
    action = models.CharField(max_length=255)
    details = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)


class SecurityEvent(models.Model):
    """Événement de sécurité (échec de connexion…) affiché dans la page Sécurité de l'admin."""
    TYPE_CHOICES = [
        ('login_failed', 'Échec de connexion'),
        ('repeated_login_failures', 'Échecs de connexion répétés'),
    ]
    SEVERITY_CHOICES = [
        ('low', 'Faible'),
        ('medium', 'Moyen'),
        ('high', 'Élevé'),
        ('critical', 'Critique'),
    ]

    event_type = models.CharField(max_length=40, choices=TYPE_CHOICES)
    severity = models.CharField(max_length=10, choices=SEVERITY_CHOICES, default='medium')
    email = models.CharField(max_length=255, blank=True)
    user = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='security_events')
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True)
    details = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['email', 'created_at'])]

    def __str__(self):
        return f"{self.get_event_type_display()} - {self.email} ({self.created_at:%Y-%m-%d %H:%M})"
