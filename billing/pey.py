"""Cliente mínimo del API de pey."""
import requests
from django.conf import settings

API_URL = "https://api.pey.mx"


def create_qr(amount, concept, expiration, metadata):
    response = requests.post(
        f"{API_URL}/codi/qr",
        headers={"Authorization": f"Bearer {settings.PEY_API_KEY}"},
        json={
            "amount": float(amount),
            "concept": concept[:40],
            "expiration": expiration,
            "generateImage": True,
            "metadata": metadata,
        },
        timeout=15,
    )
    response.raise_for_status()
    data = response.json()
    if not data.get("qrImage"):
        raise ValueError("pey creó el cobro pero no devolvió la imagen del QR")
    return data
