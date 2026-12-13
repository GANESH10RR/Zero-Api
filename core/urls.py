"""
URL configuration for core project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.contrib import admin
from django.urls import include, path

from auth_service.views import api_keys
from core.views import delete_api_key, delete_tenant, health, home, key_list, route_list, tenant_list, usage_list
from gateway.views import proxy, routes, usage
from tenants.views import tenants

urlpatterns = [
    path("health/", health, name="health"),
    path("", home, name="home"),
    path("accounts/", include("django.contrib.auth.urls")),
    path("admin/", admin.site.urls),
    path("dashboard/tenants/", tenant_list, name="tenant-list"),
    path("dashboard/tenants/<int:tenant_id>/delete/", delete_tenant, name="tenant-delete"),
    path("dashboard/routes/", route_list, name="route-list"),
    path("dashboard/keys/", key_list, name="key-list"),
    path("dashboard/keys/<int:api_key_id>/delete/", delete_api_key, name="api-key-delete"),
    path("dashboard/usage/", usage_list, name="usage-list"),
    path("api/tenants/", tenants),
    path("api/routes/", routes),
    path("api/usage/", usage),
    path("api/keys/", api_keys),
    path("gateway/<path:path>", proxy),
]
