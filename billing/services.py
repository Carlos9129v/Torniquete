import logging
from datetime import timedelta
from decimal import Decimal

import requests
from django.conf import settings
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.utils import timezone

from . import pey
from .models import Charge, Payment, Service

log = logging.getLogger("billing")
QR_SECONDS = 15 * 60


def current_charge(service):
    """Reutiliza el QR vigente para no crear un cobro en cada recarga."""
    margin = timezone.now() + timedelta(minutes=1)
    charge = service.charges.filter(
        expires_at__gt=margin, amount=service.price, payments__isnull=True
    ).order_by("-created_at").first()
    if charge:
        return charge
    expires_at = timezone.now() + timedelta(seconds=QR_SECONDS)
    data = pey.create_qr(service.price, f"Servicio {service.name}", QR_SECONDS,
                         {"serviceId": service.pk})
    return Charge.objects.create(
        service=service, codi_qr_id=data["id"], amount=service.price,
        qr_image=data["qrImage"], expires_at=expires_at,
    )


def register_payment(codi_qr_id, transaction_id, amount):
    """Aplica un pago una sola vez. Devuelve el Payment nuevo o None."""
    charge = Charge.objects.filter(codi_qr_id=codi_qr_id).first()
    if charge is None:
        log.warning("Pago %s de un QR desconocido: %s", transaction_id, codi_qr_id)
        return None
    amount = Decimal(str(amount))
    try:
        with transaction.atomic():
            service = Service.objects.select_for_update().get(pk=charge.service_id)
            payment = Payment.objects.create(
                charge=charge, transaction_id=transaction_id,
                amount=amount, applied=amount >= charge.amount,
            )
            if payment.applied:
                start = max(service.paid_until, timezone.now())
                service.paid_until = start + timedelta(days=service.period_days)
                service.save(update_fields=["paid_until"])
    except IntegrityError:
        return None  # notificación repetida
    notify(service, payment)
    return payment


def notify(service, payment):
    if payment.applied:
        until = timezone.localtime(service.paid_until).strftime("%d/%m/%Y %H:%M")
        text = f"Pago de ${payment.amount} recibido. {service.name} activo hasta {until}."
    else:
        text = (f"Pago de ${payment.amount} para {service.name} menor al cobro "
                f"(${payment.charge.amount}). El servicio no se reactivó.")

    recipients = [e for e in (service.client_email, settings.PROVIDER_EMAIL) if e]
    if recipients:
        try:
            send_mail(f"{service.name}: pago recibido", text, None, recipients)
        except Exception:
            log.exception("No se pudo enviar el correo")

    if settings.TELEGRAM_BOT_TOKEN and service.telegram_chat_id:
        try:
            requests.post(
                f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage",
                json={"chat_id": service.telegram_chat_id, "text": text}, timeout=5,
            ).raise_for_status()
        except requests.RequestException as error:
            # No registrar la URL: contiene el token del bot.
            log.error("No se pudo enviar el Telegram (%s)", type(error).__name__)
