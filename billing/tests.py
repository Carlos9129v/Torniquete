import json
from datetime import datetime, timezone as tz
from unittest.mock import patch

from django.test import TestCase, override_settings
from standardwebhooks.webhooks import Webhook

from .models import Charge, Payment, Service

SECRET = "whsec_dGVzdC1zZWNyZXQtZGUtcHJ1ZWJhLTEyMzQ1Njc4OTA="
HOST = {"HTTP_X_FORWARDED_HOST": "odoo.test", "HTTP_ACCEPT": "text/html"}


@override_settings(PEY_WEBHOOK_SECRET=SECRET, ALLOWED_HOSTS=["testserver"])
class FlowTests(TestCase):
    def setUp(self):
        self.service = Service.objects.create(name="Odoo", domain="odoo.test", price=10)
        patcher = patch("billing.pey.create_qr", return_value={"id": "QR1", "qrImage": "aGk="})
        self.create_qr = patcher.start()
        self.addCleanup(patcher.stop)

    def pay(self, amount=10, tx="TX1", signature=None):
        body = json.dumps({"type": "codi.qr.payment_received", "codiQrId": "QR1",
                           "transactionId": tx, "amount": amount})
        now = datetime.now(tz.utc)
        return self.client.post(
            "/webhooks/pey", body, content_type="application/json",
            HTTP_WEBHOOK_ID="msg_1",
            HTTP_WEBHOOK_TIMESTAMP=str(int(now.timestamp())),
            HTTP_WEBHOOK_SIGNATURE=signature or Webhook(SECRET).sign("msg_1", now, body),
        )

    def check(self):
        return self.client.get("/_portero/check", **HOST)

    def test_block_pay_and_reactivate(self):
        self.assertContains(self.check(), "data:image/png", status_code=402)
        self.check()
        self.assertEqual(self.create_qr.call_count, 1)  # reutiliza el QR
        self.assertEqual(self.pay().status_code, 204)
        self.assertEqual(self.check().status_code, 204)
        self.assertTrue(self.client.get("/_portero/status", **HOST).json()["active"])

    def test_repeated_notification_extends_once(self):
        self.check()
        self.pay()
        self.service.refresh_from_db()
        first = self.service.paid_until
        self.assertEqual(self.pay().status_code, 204)
        self.service.refresh_from_db()
        self.assertEqual(self.service.paid_until, first)
        self.assertEqual(Payment.objects.count(), 1)

    def test_bad_signature_is_rejected(self):
        self.check()
        self.assertEqual(self.pay(signature="v1,bm9wZQ==").status_code, 401)
        self.assertEqual(self.check().status_code, 402)

    def test_underpayment_does_not_reactivate(self):
        self.check()
        self.pay(amount=1)
        self.create_qr.return_value = {"id": "QR2", "qrImage": "aGk="}
        self.assertEqual(self.check().status_code, 402)

    def test_unknown_domain_and_assets(self):
        r = self.client.get("/_portero/check", HTTP_X_FORWARDED_HOST="otro.test")
        self.assertEqual(r.status_code, 403)
        r = self.client.get("/_portero/check", HTTP_X_FORWARDED_HOST="odoo.test")
        self.assertEqual(r.status_code, 402)
        self.assertEqual(Charge.objects.count(), 0)
