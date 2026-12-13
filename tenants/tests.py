from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from auth_service.models import APIKey
from gateway.models import APIRoute
from observability.models import UsageRecord
from tenants.models import Tenant


class TenantDeletionTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.staff_user = user_model.objects.create_user(
            username="staff",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(self.staff_user)
        self.tenant = Tenant.objects.create(name="Demo Team", slug="demo-team")
        APIRoute.objects.create(
            tenant=self.tenant,
            path="/hello",
            upstream_url="https://example.com/hello",
        )
        APIKey.objects.create(
            tenant=self.tenant,
            name="Test key",
            key_hash=APIKey.hash_key("test-api-key"),
        )
        UsageRecord.objects.create(
            tenant=self.tenant,
            method="GET",
            path="/hello",
            status_code=200,
        )

    def test_staff_can_delete_tenant_and_cascaded_records(self):
        response = self.client.post(
            reverse("tenant-delete", args=[self.tenant.pk]),
        )

        self.assertRedirects(response, reverse("tenant-list"))
        self.assertFalse(Tenant.objects.filter(pk=self.tenant.pk).exists())
        self.assertEqual(APIRoute.objects.count(), 0)
        self.assertEqual(APIKey.objects.count(), 0)
        self.assertEqual(UsageRecord.objects.count(), 0)

    def test_tenant_deletion_rejects_get_requests(self):
        response = self.client.get(
            reverse("tenant-delete", args=[self.tenant.pk]),
        )

        self.assertEqual(response.status_code, 405)
        self.assertTrue(Tenant.objects.filter(pk=self.tenant.pk).exists())
