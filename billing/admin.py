from django.contrib import admin

from .models import Charge, Payment, Service


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ("name", "domain", "price", "paid_until", "active")

    @admin.display(boolean=True, description="activo")
    def active(self, obj):
        return obj.is_active


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Charge)
class ChargeAdmin(ReadOnlyAdmin):
    list_display = ("service", "amount", "created_at", "expires_at")
    exclude = ("qr_image",)


@admin.register(Payment)
class PaymentAdmin(ReadOnlyAdmin):
    list_display = ("transaction_id", "charge", "amount", "applied", "received_at")
