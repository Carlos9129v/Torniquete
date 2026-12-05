# Portero

Bloquea una aplicación web cuando el servicio no está pagado y la reactiva
automáticamente al confirmarse el cobro CoDi (API de pey).

    visitante -> Caddy -> ¿pagado? (Django) -> Odoo
                              | no
                              v
                        pantalla con QR -> pago -> webhook de pey -> acceso

## Puesta en marcha

1. Apunta dos subdominios (panel y app) a la IP del servidor. Abre los puertos 80 y 443.
2. `cp .env.example .env` y llena los valores.
3. `docker compose up -d --build`
4. `docker compose exec portero python manage.py createsuperuser`
5. En el portal de pey, crea el webhook de tu API key con la URL
   `https://PANEL_DOMAIN/webhooks/pey`. Copia el secreto a `PEY_WEBHOOK_SECRET`
   y ejecuta `docker compose up -d`.
6. En `https://PANEL_DOMAIN/admin/` crea un servicio con dominio = APP_DOMAIN.
   "Pagado hasta" en el pasado (o ahora) lo deja bloqueado.
7. Abre `https://APP_DOMAIN`, paga el QR y espera la reactivación.

Para la primera prueba usa un precio mínimo. Para repetir la demo, cambia
"Pagado hasta" a una fecha pasada.

Antes de publicar, crea la base de datos de Odoo y usa una contraseña maestra
fuerte: mientras el servicio esté activo, Odoo queda expuesto a internet.

## Pruebas

    pip install -r requirements.txt
    DJANGO_SECRET_KEY=test python manage.py test billing

## Límites actuales

- Una sola API key (un proveedor) y una app en el Caddyfile.
- El bloqueo se aplica a peticiones nuevas; una conexión WebSocket ya abierta
  sigue hasta que se cierre.
- Sin recordatorios previos al vencimiento.
