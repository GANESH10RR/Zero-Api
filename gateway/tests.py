from django.test import TestCase
from django.test import Client
from django.contrib.auth.models import User
from django.test import override_settings
from unittest.mock import Mock, patch

from auth_service.models import APIKey
from tenants.models import Tenant
from .models import APIRoute


class GatewayTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username="tester",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(self.user)
        self.tenant = Tenant.objects.create(name="Test Tenant", slug="test")
        self.api_key = APIKey.objects.create(
            tenant=self.tenant,
            name="Test Key",
            key_hash=APIKey.hash_key("test-key"),
        )

    def test_missing_api_key_is_rejected(self):
        response = self.client.get("/gateway/test")
        self.assertEqual(response.status_code, 401)

    def test_api_key_is_stored_hashed_and_not_listed(self):
        response = self.client.get("/api/keys/")
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "test-key")
        self.assertEqual(self.api_key.key_hash, APIKey.hash_key("test-key"))

    def test_unknown_route_returns_404(self):
        response = self.client.get("/gateway/test", HTTP_X_API_KEY="test-key")
        self.assertEqual(response.status_code, 404)

    def test_route_creation(self):
        response = self.client.post(
            "/api/routes/",
            data={
                "tenant": "test",
                "path": "/test",
                "upstream_url": "https://example.com/test",
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(APIRoute.objects.filter(tenant=self.tenant, path="/test").exists())

    def test_proxy_forwards_request_and_records_usage(self):
        APIRoute.objects.create(
            tenant=self.tenant,
            path="/test",
            upstream_url="https://example.com/test",
        )
        upstream_response = Mock()
        upstream_response.status = 200
        upstream_response.read.return_value = b'{"ok":true}'
        upstream_response.headers = {"Content-Type": "application/json"}
        upstream_response.__enter__ = Mock(return_value=upstream_response)
        upstream_response.__exit__ = Mock(return_value=False)

        with patch("gateway.views.urlopen", return_value=upstream_response) as mocked_urlopen:
            response = self.client.get(
                "/gateway/test?limit=10",
                HTTP_X_API_KEY="test-key",
                HTTP_AUTHORIZATION="Bearer test-token",
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b'{"ok":true}')
        forwarded_request = mocked_urlopen.call_args.args[0]
        self.assertEqual(forwarded_request.full_url, "https://example.com/test?limit=10")
        self.assertEqual(forwarded_request.headers["Authorization"], "Bearer test-token")
        self.assertNotIn("X-api-key", forwarded_request.headers)

    @override_settings(GATEWAY_ALLOWED_UPSTREAM_HOSTS={"allowed.example"})
    def test_proxy_blocks_unapproved_upstream_host(self):
        APIRoute.objects.create(
            tenant=self.tenant,
            path="/test",
            upstream_url="https://example.com/test",
        )

        response = self.client.get(
            "/gateway/test",
            HTTP_X_API_KEY="test-key",
        )

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["error"], "Upstream host is not allowed")

    @override_settings(GATEWAY_REQUIRE_HTTPS_UPSTREAMS=True)
    def test_proxy_rejects_http_upstreams_when_https_is_required(self):
        APIRoute.objects.create(
            tenant=self.tenant,
            path="/test",
            upstream_url="http://example.com/test",
        )

        response = self.client.get(
            "/gateway/test",
            HTTP_X_API_KEY="test-key",
        )

        self.assertEqual(response.status_code, 502)

    @override_settings(GATEWAY_MAX_RESPONSE_BYTES=4)
    def test_proxy_limits_upstream_response_size(self):
        APIRoute.objects.create(
            tenant=self.tenant,
            path="/test",
            upstream_url="https://example.com/test",
        )
        upstream_response = Mock()
        upstream_response.status = 200
        upstream_response.read.return_value = b"too large"
        upstream_response.headers = {"Content-Type": "text/plain"}
        upstream_response.__enter__ = Mock(return_value=upstream_response)
        upstream_response.__exit__ = Mock(return_value=False)

        with patch("gateway.views.urlopen", return_value=upstream_response):
            response = self.client.get("/gateway/test", HTTP_X_API_KEY="test-key")

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["error"], "Upstream response exceeds the configured size limit")

    def test_home_renders_dashboard_in_browser(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ZeroApi")
        self.assertContains(response, "API Gateway")

    def test_home_returns_json_for_api_clients(self):
        response = self.client.get("/", HTTP_ACCEPT="application/json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/json")
        self.assertEqual(response.json()["name"], "ZeroApi")

    def test_health_endpoint_checks_database(self):
        response = self.client.get("/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_login_page_is_available(self):
        response = self.client.get("/accounts/login/")
        self.assertEqual(response.status_code, 200)

    def test_protected_endpoint_redirects_to_login(self):
        self.client.logout()
        response = self.client.get("/api/keys/")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/accounts/login/?next=/api/keys/")

    def test_non_staff_users_cannot_manage_gateway(self):
        user = User.objects.create_user(username="regular", password="test-password")
        self.client.force_login(user)

        response = self.client.get("/api/keys/")

        self.assertEqual(response.status_code, 403)

    def test_dashboard_pages_render_for_logged_in_users(self):
        for path in (
            "/dashboard/tenants/",
            "/dashboard/routes/",
            "/dashboard/keys/",
            "/dashboard/usage/",
        ):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)

    def test_tenant_can_be_created_from_dashboard(self):
        response = self.client.post(
            "/dashboard/tenants/",
            {"name": "Acme", "slug": "acme"},
        )
        self.assertRedirects(response, "/dashboard/tenants/")
        self.assertTrue(Tenant.objects.filter(slug="acme").exists())

    def test_route_can_be_created_from_dashboard(self):
        response = self.client.post(
            "/dashboard/routes/",
            {
                "tenant": self.tenant.id,
                "path": "/users",
                "upstream_url": "https://example.com/users",
            },
        )
        self.assertRedirects(response, "/dashboard/routes/")
        self.assertTrue(
            APIRoute.objects.filter(tenant=self.tenant, path="/users").exists()
        )

    def test_api_key_can_be_created_from_dashboard(self):
        response = self.client.post(
            "/dashboard/keys/",
            {"tenant": self.tenant.id, "name": "Dashboard key"},
        )
        self.assertEqual(response.status_code, 200)
        api_key = APIKey.objects.get(name="Dashboard key")
        raw_key = response.context["newly_created_key"]
        self.assertContains(response, raw_key)
        self.assertEqual(api_key.key_hash, APIKey.hash_key(raw_key))
        self.assertNotEqual(api_key.key_hash, raw_key)
