"""Pasarelas de pago del portal (PENDIENTE 76, bloque 2; docs/portal/PORTAL_DE_VALOR.md §5).

Interfaz común (`Pasarela.iniciar(db, factura, pago) -> url`) y dos implementaciones:

- `stripe`: la Checkout Session de siempre (`stripe_service`), con las claves de la empresa; el cobro lo confirma el
  webhook firmado de Stripe (`payments_service`), que marca la factura pagada. Aquí solo se abre la sesión.
- `doble`: doble de pruebas SIN dinero real (demo, Docker local, pruebas). Devuelve una página del propio portal que
  confirma el pago en el acto. **Nunca en producción**: `ENVIRONMENT=production` lo rechaza siempre.

La pasarela la elige el ajuste en vivo `PORTAL_PASARELA_DE_PAGO` (vacío = `stripe` si está configurado; si no, sin pago
online). Una nueva pasarela es una clase más en `PASARELAS`: nada fijo en el portal.
"""
from __future__ import annotations

from typing import Optional

from app.core.codigos_de_error import error
from app.services.portal_valor import comun
import secrets
from app.services.cobros_service import por_cobrar
from app.services.settings_service.por_empresa import moneda_de_empresa


class Pasarela:
    clave = ""

    def disponible(self, db, org: str) -> bool:
        raise NotImplementedError

    def iniciar(self, db, factura, pago, *, volver: str) -> str:
        raise NotImplementedError


class PasarelaStripe(Pasarela):
    clave = "stripe"

    def disponible(self, db, org: str) -> bool:
        from app.services import stripe_service
        return stripe_service.is_configured(db, org)

    def iniciar(self, db, factura, pago, *, volver: str) -> str:
        from app.services import stripe_service
        try:
            sesion = stripe_service.create_checkout_session(
                invoice_id=factura.id, invoice_number=factura.number, amount=por_cobrar(factura),
                currency=factura.currency or moneda_de_empresa(db, registro=factura), success_url=f"{volver}&pago=ok", cancel_url=f"{volver}&pago=cancelado",
                customer_email=factura.client_email, db=db, org_id=factura.organization_id)
        except stripe_service.StripeError:
            raise error(502, "servicio_externo_fallo", servicio="Stripe")
        factura.stripe_payment_link_url, factura.stripe_payment_link_id = sesion["url"], sesion["id"]
        if sesion.get("payment_intent"):
            factura.stripe_payment_intent_id = sesion["payment_intent"]
        pago.referencia_externa = sesion["id"]
        return sesion["url"]


class PasarelaDoble(Pasarela):
    """Doble de pruebas: el pago se confirma desde el propio portal, sin dinero. Nunca en producción."""
    clave = "doble"

    def disponible(self, db, org: str) -> bool:
        from app.core.config import settings
        return (settings.ENVIRONMENT or "").lower() != "production"

    def iniciar(self, db, factura, pago, *, volver: str) -> str:
        pago.referencia_externa = f"doble_{secrets.token_hex(8)}"
        return f"{volver}&pago_doble={pago.codigo}"


PASARELAS = {p.clave: p for p in (PasarelaStripe(), PasarelaDoble())}


def elegida(db, org: str) -> Optional[Pasarela]:
    """La pasarela de la empresa si está disponible; None = sin pago online."""
    clave = (comun.ajustes(db, org).PORTAL_PASARELA_DE_PAGO or "").strip().lower()
    if clave:
        p = PASARELAS.get(clave)
        return p if p is not None and p.disponible(db, org) else None
    stripe = PASARELAS["stripe"]
    return stripe if stripe.disponible(db, org) else None
