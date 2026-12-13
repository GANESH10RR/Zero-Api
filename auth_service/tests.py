from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from auth_service.models import APIKey
from tenants.models import Tenant


class APIKeyDeletionTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        staff_user = user_model.objects.create_user(
            username="staff",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(staff_user)
        tenant = Tenant.objects.create(name="Demo Team", slug="demo-team")
        self.api_key = APIKey.objects.create(
            tenant=tenant,
            name="Test key",
            key_hash=APIKey.hash_key("test-api-key"),
        )

    def test_staff_can_delete_api_key_without_deleting_tenant(self):
        response = self.client.post(
            reverse("api-key-delete", args=[self.api_key.pk]),
        )

        self.assertRedirects(response, reverse("key-list"))
        self.assertFalse(APIKey.objects.filter(pk=self.api_key.pk).exists())
        self.assertTrue(Tenant.objects.filter(slug="demo-team").exists())

    def test_api_key_deletion_rejects_get_requests(self):
        response = self.client.get(
            reverse("api-key-delete", args=[self.api_key.pk]),
        )

        self.assertEqual(response.status_code, 405)
        self.assertTrue(APIKey.objects.filter(pk=self.api_key.pk).exists())
