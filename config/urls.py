from django.contrib import admin
from django.urls import path

from billing import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("_portero/check", views.check),
    path("_portero/status", views.status),
    path("webhooks/pey", views.pey_webhook),
]
