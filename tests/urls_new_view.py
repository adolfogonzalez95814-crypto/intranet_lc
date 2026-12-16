"""URLconf solo para tests: una vista nueva que no declara nada (FR-010)."""

from django.http import HttpResponse
from django.urls import path

from config.urls import urlpatterns as base_patterns


def secreto(request):
    return HttpResponse("secreto")


urlpatterns = [*base_patterns, path("nueva/", secreto)]
