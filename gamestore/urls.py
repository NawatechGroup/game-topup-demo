from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from django.views.decorators.http import require_GET

from store.urls import api_urlpatterns


@require_GET
def health(request):
    """Liveness check: 200 {"status": "ok"}. /health is what QA tools probe; /healthz is kept for older scripts."""
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("django.contrib.auth.urls")),
    path("health", health, name="health"),
    path("healthz", health, name="healthz"),
    path("api/", include((api_urlpatterns, "api"), namespace="api")),
    path("", include("store.urls")),
]
