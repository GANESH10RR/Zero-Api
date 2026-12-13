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
                "rate_limit": tenant.rate_limit,
                "rate_limit_window_seconds": tenant.rate_limit_window_seconds,
            }
            for tenant in Tenant.objects.all()
        ]
        return JsonResponse({"tenants": data})

    payload = json.loads(request.body or "{}")
    rate_limit = payload.get("rate_limit", 100)
    rate_limit_window_seconds = payload.get("rate_limit_window_seconds", 60)
    if (
        isinstance(rate_limit, bool)
        or not isinstance(rate_limit, int)
        or rate_limit <= 0
        or isinstance(rate_limit_window_seconds, bool)
        or not isinstance(rate_limit_window_seconds, int)
        or rate_limit_window_seconds <= 0
    ):
        return JsonResponse(
            {"error": "rate_limit and rate_limit_window_seconds must be positive integers"},
            status=400,
        )
    tenant = Tenant.objects.create(
        name=payload["name"],
        slug=payload["slug"],
        is_active=payload.get("is_active", True),
        rate_limit=rate_limit,
        rate_limit_window_seconds=rate_limit_window_seconds,
    )
    return JsonResponse(
        {
            "id": tenant.id,
            "name": tenant.name,
            "slug": tenant.slug,
            "rate_limit": tenant.rate_limit,
            "rate_limit_window_seconds": tenant.rate_limit_window_seconds,
        },
        status=201,
    )
