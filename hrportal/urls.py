from django.contrib import admin
from django.http import JsonResponse
from django.urls import path


def healthz(request):
    """Liveness check used by CI and the demo VM."""
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("healthz", healthz, name="healthz"),
]
