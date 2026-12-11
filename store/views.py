"""Web pages. They use the same rules as the API."""

from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from .catalog import catalog


def no_access(request):
    return render(request, "store/no_access.html", status=403)


@login_required
def home(request):
    if not hasattr(request.user, "profile"):
        return no_access(request)
    return render(request, "store/home.html", {"catalog": catalog()})
