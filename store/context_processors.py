from django.conf import settings


def demo(request):
    return {"DEMO_MODE": settings.DEMO_MODE}
