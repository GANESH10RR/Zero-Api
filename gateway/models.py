from django.db import models
from tenants.models import Tenant


class APIRoute(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="routes")
    path = models.CharField(max_length=255)
    upstream_url = models.URLField(max_length=500)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("tenant", "path")

    def __str__(self):
        return f"{self.path} -> {self.upstream_url}"
