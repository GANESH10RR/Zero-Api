import re
import secrets

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import connection
from django.core.validators import URLValidator
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from auth_service.models import APIKey
from common.decorators import staff_required
from gateway.models import APIRoute
from observability.models import UsageRecord
from tenants.models import Tenant


@require_http_methods(["GET"])
def health(request):
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return JsonResponse({"status": "ok"})


@staff_required
def home(request):
    project = {
        "name": "ZeroApi",
        "message": "API Gateway is running",
        "counts": {
            "tenants": Tenant.objects.count(),
            "routes": APIRoute.objects.count(),
            "keys": APIKey.objects.count(),
            "requests": UsageRecord.objects.count(),
        },
    }

    if "application/json" in request.headers.get("Accept", ""):
        return JsonResponse(project)

    return render(request, "core/home.html", project)


@staff_required
@require_http_methods(["GET", "POST"])
def tenant_list(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        slug = request.POST.get("slug", "").strip()
        if not name or not slug:
            messages.error(request, "Tenant name and slug are required.")
        elif len(name) > 100 or not re.fullmatch(r"[A-Za-z0-9_-]+", slug) or len(slug) > 100:
            messages.error(request, "Enter a tenant name up to 100 characters and a slug using letters, numbers, hyphens, or underscores.")
        elif Tenant.objects.filter(slug=slug).exists():
            messages.error(request, "That tenant slug is already in use.")
        else:
            Tenant.objects.create(name=name, slug=slug)
            messages.success(request, "Tenant created.")
            return redirect("tenant-list")
    return render(request, "core/tenants.html", {"tenants": Tenant.objects.order_by("name")})


@staff_required
@require_http_methods(["GET", "POST"])
def route_list(request):
    if request.method == "POST":
        tenant_id = request.POST.get("tenant")
        path = request.POST.get("path", "").strip()
        upstream_url = request.POST.get("upstream_url", "").strip()
        tenant = Tenant.objects.filter(pk=tenant_id).first()
        try:
            URLValidator(schemes=["http", "https"])(upstream_url)
            valid_upstream = True
        except ValidationError:
            valid_upstream = False
        if (
            not tenant
            or not path.startswith("/")
            or len(path) > 255
            or not valid_upstream
        ):
            messages.error(request, "Select a tenant and enter a slash-prefixed path and valid HTTP(S) upstream URL.")
        elif APIRoute.objects.filter(tenant=tenant, path=path).exists():
            messages.error(request, "That path already exists for this tenant.")
        else:
            APIRoute.objects.create(tenant=tenant, path=path, upstream_url=upstream_url)
            messages.success(request, "Route created.")
            return redirect("route-list")
    return render(
        request,
        "core/routes.html",
        {
            "routes": APIRoute.objects.select_related("tenant").order_by("tenant__name", "path"),
            "tenants": Tenant.objects.filter(is_active=True).order_by("name"),
        },
    )


@staff_required
@require_http_methods(["GET", "POST"])
def key_list(request):
    newly_created_key = None
    if request.method == "POST":
        tenant = Tenant.objects.filter(
            pk=request.POST.get("tenant"),
            is_active=True,
        ).first()
        name = request.POST.get("name", "").strip()
        if tenant and name:
            raw_key = secrets.token_urlsafe(36)
            api_key = APIKey.objects.create(
                tenant=tenant,
                name=name,
                key_hash=APIKey.hash_key(raw_key),
            )
            newly_created_key = raw_key
            messages.success(request, "API key created. Copy it now; this is the only time it will be shown.")
        else:
            messages.error(request, "Select an active tenant and enter a key name.")
    return render(
        request,
        "core/keys.html",
        {
            "keys": APIKey.objects.select_related("tenant").order_by("-created_at"),
            "tenants": Tenant.objects.filter(is_active=True).order_by("name"),
            "newly_created_key": newly_created_key,
        },
    )


@staff_required
@require_http_methods(["GET"])
def usage_list(request):
    return render(
        request,
        "core/usage.html",
        {
            "records": UsageRecord.objects.select_related("tenant").order_by("-created_at")[:100],
        },
    )
