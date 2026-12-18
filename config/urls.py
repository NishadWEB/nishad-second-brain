"""Root URL configuration for nishad.exe portfolio."""

from django.urls import include, path

urlpatterns = [
    path("", include("core.urls")),
]
