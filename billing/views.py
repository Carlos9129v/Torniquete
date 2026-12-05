import json
import logging

from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST
from standardwebhooks.webhooks import Webhook

from .models import Service
from .services import current_charge, register_payment

log = logging.getLogger("billing")


def _service_for(request):
    host = request.headers.get("X-Forwarded-Host") or request.get_host()
    return Service.objects.filter(domain=host.split(":")[0].lower()).first()


def check(request):
    """Caddy pregunta aquí antes de dejar pasar cada petición (forward_auth)."""
    service = _service_for(request)
    if service is None:
        return HttpResponse("Servicio no registrado", status=403)
    if service.is_active:
        return HttpResponse(status=204)
    # Solo las páginas muestran el QR; imágenes y llamadas AJAX no crean cobros.
    if "text/html" not in request.headers.get("Accept", ""):
        return HttpResponse("Servicio suspendido por falta de pago", status=402)
    try:
        charge = current_charge(service)
    except Exception:
        log.exception("No se pudo crear el cobro")
        charge = None
    response = render(request, "billing/paywall.html",
                      {"service": service, "charge": charge}, status=402)
    response["Cache-Control"] = "no-store"
    return response


@require_GET
def status(request):
    service = _service_for(request)
    response = JsonResponse({"active": bool(service and service.is_active)})
    response["Cache-Control"] = "no-store"
    return response


@csrf_exempt
@require_POST
def pey_webhook(request):
    if not settings.PEY_WEBHOOK_SECRET:
        return HttpResponse("Webhook sin configurar", status=503)
    try:
        Webhook(settings.PEY_WEBHOOK_SECRET).verify(request.body, dict(request.headers))
    except Exception:
        return HttpResponse("Firma inválida", status=401)
    event = json.loads(request.body)
    if event.get("type") == "codi.qr.payment_received":
        register_payment(event["codiQrId"], event["transactionId"], event["amount"])
    return HttpResponse(status=204)
