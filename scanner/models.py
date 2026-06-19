from django.db import models
from django.contrib.auth.models import User


class ScanSession(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pendiente'),
        ('running', 'Ejecutando'),
        ('completed', 'Completado'),
        ('error', 'Error'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    ip_range = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    total_hosts = models.IntegerField(default=0)
    online_hosts = models.IntegerField(default=0)
    offline_hosts = models.IntegerField(default=0)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Scan {self.ip_range} - {self.created_at.strftime('%d/%m/%Y %H:%M')}"


class ScanResult(models.Model):
    session = models.ForeignKey(ScanSession, on_delete=models.CASCADE, related_name='results')
    ip_address = models.GenericIPAddressField()
    hostname = models.CharField(max_length=255, blank=True, default='')
    is_online = models.BooleanField(default=False)
    response_time = models.FloatField(null=True, blank=True)
    scanned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['ip_address']

    def __str__(self):
        status = 'Online' if self.is_online else 'Offline'
        return f"{self.ip_address} ({status})"
