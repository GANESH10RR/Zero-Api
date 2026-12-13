import json
import time
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from auth_service.models import APIKey
from common.decorators import staff_required
from observability.models import UsageRecord
from tenants.models import Tenant
from .models import APIRoute
from .services.rate_limiter import (
    TenantRateLimiter,
    TenantRateLimitConfigurationError,
)


class _NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def urlopen(request, timeout):
    return build_opener(_NoRedirectHandler).open(request, timeout=timeout)


@staff_required
@require_http_methods(["GET", "POST"])
def routes(request):
    if request.method == "GET":
        data = [
            {
                "id": route.id,
                "tenant": route.tenant.slug,
                "path": route.path,
                "upstream_url": route.upstream_url,
                "is_active": route.is_active,
            }
            for route in APIRoute.objects.select_related("tenant").all()
        ]
        return JsonResponse({"routes": data})

    payload = json.loads(request.body or "{}")
    tenant = Tenant.objects.get(slug=payload["tenant"])
    route = APIRoute.objects.create(
        tenant=tenant,
        path=payload["path"],
        upstream_url=payload["upstream_url"],
        is_active=payload.get("is_active", True),
    )
    return JsonResponse(
        {"id": route.id, "tenant": tenant.slug, "path": route.path},
        status=201,
    )


@staff_required
@require_http_methods(["GET"])
def usage(request):
    data = [
        {
            "tenant": record.tenant.slug,
            "method": record.method,
            "path": record.path,
            "status_code": record.status_code,
            "created_at": record.created_at.isoformat(),
        }
        for record in UsageRecord.objects.select_related("tenant").order_by("-created_at")[:100]
    ]
    return JsonResponse({"usage": data})


@csrf_exempt
@require_http_methods(["GET", "POST", "PUT", "PATCH", "DELETE"])
def proxy(request, path):
    api_key_value = request.headers.get("X-API-Key")
    if not api_key_value:
        return JsonResponse({"error": "Invalid or missing API key"}, status=401)

    try:
        api_key = APIKey.objects.select_related("tenant").get(
            key_hash=APIKey.hash_key(api_key_value),
            is_active=True,
            tenant__is_active=True,
        )
    except APIKey.DoesNotExist:
        return JsonResponse({"error": "Invalid or missing API key"}, status=401)

    route_path = "/" + path
    try:
        route = APIRoute.objects.select_related("tenant").get(
            tenant=api_key.tenant,
            path=route_path,
            is_active=True,
        )
    except APIRoute.DoesNotExist:
        UsageRecord.objects.create(
            tenant=api_key.tenant,
            method=request.method,
            path=route_path,
            status_code=404,
        )
        return JsonResponse({"error": "Route not found"}, status=404)

    try:
        rate_limit = TenantRateLimiter().check(api_key.tenant)
    except TenantRateLimitConfigurationError:
        UsageRecord.objects.create(
            tenant=api_key.tenant,
            method=request.method,
            path=route_path,
            status_code=503,
        )
        return JsonResponse(
            {"error": "Tenant rate limit is not configured correctly"},
            status=503,
        )

    retry_after = max(rate_limit.reset - int(time.time()), 0)

    if rate_limit.fail_closed:
        UsageRecord.objects.create(
            tenant=api_key.tenant,
            method=request.method,
            path=route_path,
            status_code=503,
        )
        response = JsonResponse(
            {"error": "Rate limit service unavailable"},
            status=503,
        )
        response["Retry-After"] = str(max(retry_after, 1))
        response["X-RateLimit-Limit"] = str(rate_limit.limit)
        response["X-RateLimit-Remaining"] = "0"
        response["X-RateLimit-Reset"] = str(rate_limit.reset)
        return response

    if not rate_limit.allowed:
        UsageRecord.objects.create(
            tenant=api_key.tenant,
            method=request.method,
            path=route_path,
            status_code=429,
        )
        response = JsonResponse(
            {
                "error": "Too many requests",
                "code": "rate_limit_exceeded",
            },
            status=429,
        )
        response["Retry-After"] = str(max(retry_after, 1))
        response["X-RateLimit-Limit"] = str(rate_limit.limit)
        response["X-RateLimit-Remaining"] = "0"
        response["X-RateLimit-Reset"] = str(rate_limit.reset)
        return response

    upstream_parts = urlsplit(route.upstream_url)
    upstream_host = (upstream_parts.hostname or "").lower()
    allowed_hosts = settings.GATEWAY_ALLOWED_UPSTREAM_HOSTS
    if (
        (allowed_hosts and upstream_host not in allowed_hosts)
        or (settings.GATEWAY_REQUIRE_HTTPS_UPSTREAMS and upstream_parts.scheme != "https")
    ):
        UsageRecord.objects.create(
            tenant=api_key.tenant,
            method=request.method,
            path=route_path,
            status_code=502,
        )
        return JsonResponse({"error": "Upstream host is not allowed"}, status=502)

    upstream_query = dict(parse_qsl(upstream_parts.query, keep_blank_values=True))
    upstream_query.update(request.GET.lists())
    flat_query = []
    for key, values in upstream_query.items():
        if isinstance(values, (list, tuple)):
            flat_query.extend((key, value) for value in values)
        else:
            flat_query.append((key, values))
    upstream = urlunsplit(
        (
            upstream_parts.scheme,
            upstream_parts.netloc,
            upstream_parts.path,
            urlencode(flat_query),
            upstream_parts.fragment,
        )
    )

    body = request.body if request.method not in ("GET", "HEAD") else None
    hop_by_hop_headers = {
        "connection",
        "host",
        "keep-alive",
        "proxy-authenticate",
        "proxy-authorization",
        "te",
        "trailers",
        "transfer-encoding",
        "upgrade",
    }
    forwarded_headers = {
        name: value
        for name, value in request.headers.items()
        if name.lower() not in hop_by_hop_headers
        and name.lower() not in {"content-length", "cookie", "x-api-key"}
    }
    forwarded_headers["Accept"] = request.headers.get("Accept", "*/*")
    upstream_request = Request(
        upstream,
        data=body,
        method=request.method,
        headers=forwarded_headers,
    )

    try:
        with urlopen(upstream_request, timeout=10) as response:
            response_body = response.read(settings.GATEWAY_MAX_RESPONSE_BYTES + 1)
            status_code = response.status
            content_type = response.headers.get("Content-Type", "application/octet-stream")
            if len(response_body) > settings.GATEWAY_MAX_RESPONSE_BYTES:
                response_body = b'{"error":"Upstream response exceeds the configured size limit"}'
                status_code = 502
                content_type = "application/json"
    except HTTPError as error:
        response_body = error.read(settings.GATEWAY_MAX_RESPONSE_BYTES + 1)
        status_code = error.code
        content_type = error.headers.get("Content-Type", "application/octet-stream")
        if len(response_body) > settings.GATEWAY_MAX_RESPONSE_BYTES:
            response_body = b'{"error":"Upstream response exceeds the configured size limit"}'
            status_code = 502
            content_type = "application/json"
    except URLError:
        response_body = b'{"error":"Upstream service unavailable"}'
        status_code = 502
        content_type = "application/json"

    UsageRecord.objects.create(
        tenant=api_key.tenant,
        method=request.method,
        path=route_path,
        status_code=status_code,
    )
    django_response = HttpResponse(
        response_body,
        status=status_code,
        content_type=content_type,
    )
    django_response["X-RateLimit-Limit"] = str(rate_limit.limit)
    django_response["X-RateLimit-Remaining"] = str(rate_limit.remaining)
    django_response["X-RateLimit-Reset"] = str(rate_limit.reset)
    return django_response
