from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path

from store.urls import api_urlpatterns


def healthz(request):
    """Liveness check used by CI and the demo VM."""
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("django.contrib.auth.urls")),
    path("healthz", healthz, name="healthz"),
    path("api/", include((api_urlpatterns, "api"), namespace="api")),
    path("", include("store.urls")),
]
