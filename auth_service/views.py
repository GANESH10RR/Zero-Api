import json
import secrets

from common.decorators import staff_required
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods

from tenants.models import Tenant
from .models import APIKey


@staff_required
@require_http_methods(["GET", "POST"])
def api_keys(request):
    if request.method == "GET":
        data = [
            {
                "id": api_key.id,
                "tenant": api_key.tenant.slug,
                "name": api_key.name,
                "is_active": api_key.is_active,
            }
            for api_key in APIKey.objects.select_related("tenant").all()
        ]
        return JsonResponse({"api_keys": data})

    payload = json.loads(request.body or "{}")
    tenant = Tenant.objects.get(slug=payload["tenant"])
    raw_key = secrets.token_urlsafe(36)
    api_key = APIKey.objects.create(
        tenant=tenant,
        name=payload["name"],
        key_hash=APIKey.hash_key(raw_key),
        is_active=payload.get("is_active", True),
    )
    return JsonResponse(
        {
            "id": api_key.id,
            "tenant": tenant.slug,
            "name": api_key.name,
            "key": raw_key,
        },
        status=201,
    )
