from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Service(models.Model):
    name = models.CharField("nombre", max_length=80)
    domain = models.CharField("dominio", max_length=200, unique=True,
                              help_text="Sin https://, por ejemplo odoo.midominio.com")
    price = models.DecimalField("precio (MXN)", max_digits=10, decimal_places=2,
                                validators=[MinValueValidator(0.01)])
    period_days = models.PositiveIntegerField("días por pago", default=30)
    paid_until = models.DateTimeField("pagado hasta", default=timezone.now)
    client_email = models.EmailField("correo del cliente", blank=True)
    telegram_chat_id = models.CharField("chat de Telegram", max_length=40, blank=True)

    class Meta:
        verbose_name = "servicio"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.domain = self.domain.strip().lower()
        super().save(*args, **kwargs)

    @property
    def is_active(self):
        return self.paid_until > timezone.now()


class Charge(models.Model):
    service = models.ForeignKey(Service, on_delete=models.CASCADE, related_name="charges")
    codi_qr_id = models.CharField(max_length=64, unique=True)
    amount = models.DecimalField("monto", max_digits=10, decimal_places=2)
    qr_image = models.TextField()
    expires_at = models.DateTimeField("vence")
    created_at = models.DateTimeField("creado", auto_now_add=True)

    class Meta:
        verbose_name = "cobro"

    def __str__(self):
        return f"{self.service} ${self.amount}"


class Payment(models.Model):
    charge = models.ForeignKey(Charge, on_delete=models.PROTECT, related_name="payments")
    transaction_id = models.CharField("transacción", max_length=64, unique=True)
    amount = models.DecimalField("monto", max_digits=10, decimal_places=2)
    applied = models.BooleanField("aplicado")
    received_at = models.DateTimeField("recibido", auto_now_add=True)

    class Meta:
        verbose_name = "pago"

    def __str__(self):
        return self.transaction_id
