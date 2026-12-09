import json

from common.decorators import staff_required
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods

from .models import Tenant


@staff_required
@require_http_methods(["GET", "POST"])
def tenants(request):
    if request.method == "GET":
        data = [
            {
                "id": tenant.id,
                "name": tenant.name,
                "slug": tenant.slug,
                "is_active": tenant.is_active,
            }
            for tenant in Tenant.objects.all()
        ]
        return JsonResponse({"tenants": data})

    payload = json.loads(request.body or "{}")
    tenant = Tenant.objects.create(
        name=payload["name"],
        slug=payload["slug"],
        is_active=payload.get("is_active", True),
    )
    return JsonResponse(
        {"id": tenant.id, "name": tenant.name, "slug": tenant.slug},
        status=201,
    )
