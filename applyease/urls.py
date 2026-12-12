"""Root URL configuration for the ApplyEase project."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('django-admin/', admin.site.urls),
    path('', include('accounts.urls')),
    path('api/auth/', include('accounts.api_urls')),
]
