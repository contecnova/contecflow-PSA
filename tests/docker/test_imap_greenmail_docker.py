"""Buzón IMAP del service desk contra GreenMail real (PENDIENTE 47).

Se manda un correo por SMTP a GreenMail y se lee con el código de producción
(`buzones._leer_imap`, `probar_buzon`): IMAPS a la IP fijada, `UID SEARCH UNSEEN`,
`BODY.PEEK[]` (no marca), `+FLAGS (\\Seen)` al procesar y la carpeta inexistente.
GreenMail usa un certificado autofirmado: el test relaja la verificación como haría
un relay interno (`SMTP_TLS_VERIFY=false`) y declara `localhost` como host privado
permitido (`OUTBOUND_PRIVATE_HOSTS_ALLOWED`), igual que lo configuraría un admin.
"""
from __future__ import annotations

import smtplib
import uuid
from email.message import EmailMessage

import pytest

from tests.docker.conftest import PUERTOS, exigir

USUARIO, CLAVE, DIRECCION = "soporte", "clave-de-prueba", "soporte@pruebas.local"


@pytest.fixture
def cfg(monkeypatch):
    from app.core.config import settings
    exigir("greenmail", plazo=60)
    monkeypatch.setattr(settings, "OUTBOUND_PRIVATE_HOSTS_ALLOWED", "localhost", raising=False)
    monkeypatch.setattr(settings, "SMTP_TLS_VERIFY", False, raising=False)
    return {"protocol": "imap", "host": "localhost", "port": PUERTOS["greenmail"], "user": USUARIO,
            "password": CLAVE, "folder": "INBOX"}


def _vaciar(cfg):
    from app.services.service_desk import buzones
    for m in buzones._leer_imap(cfg, 1000):
        m.marcar_leido()


def _contar(cfg) -> int:
    from app.services.service_desk import buzones
    return sum(1 for _ in buzones._leer_imap(cfg, 1000))


def _enviar(asunto: str) -> None:
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = "cliente@externo.test", DIRECCION, asunto
    msg["Message-ID"] = f"<{uuid.uuid4()}@externo.test>"
    msg.set_content("La impresora de la planta 2 no imprime.")
    with smtplib.SMTP("127.0.0.1", 13025, timeout=10) as s:
        s.send_message(msg)


def test_lee_los_no_leidos_sin_marcar_y_los_marca_al_procesar(cfg):
    from app.services.service_desk import buzones, inbound_mail
    _vaciar(cfg)
    asunto = f"Impresora {uuid.uuid4().hex[:6]}"
    _enviar(asunto)
    _enviar(asunto + " (2)")

    # Lectura sin procesar: BODY.PEEK no marca; siguen sin leer.
    crudos = [m.crudo for m in buzones._leer_imap(cfg, 10)]
    assert len(crudos) == 2
    assert _contar(cfg) == 2, "BODY.PEEK[] no debe marcar como leído"
    correo = inbound_mail.desde_mime(crudos[0])
    assert asunto in correo.asunto and correo.remitente == "cliente@externo.test"

    # El tope por pasada (`SD_MAIL_MAX_PER_RUN`) y la marca de leído al procesar, como
    # `leer_buzon`: se marca dentro del bucle, con la conexión aún abierta.
    for m in buzones._leer_imap(cfg, 1):
        m.marcar_leido()
    assert _contar(cfg) == 1
    _vaciar(cfg)
    assert _contar(cfg) == 0


def test_prueba_de_conexion_cuenta_y_falla_bien(cfg, monkeypatch):
    from app.services.service_desk import buzones
    _vaciar(cfg)
    _enviar("Para contar")
    monkeypatch.setattr(buzones, "get_provider_config", lambda db, p, org_id=None: dict(cfg))
    r = buzones.probar_buzon(None, "org-pruebas")
    assert r["ok"] is True and r["unread"] == 1 and r["code"] == "buzon_prueba_ok"

    monkeypatch.setattr(buzones, "get_provider_config", lambda db, p, org_id=None: {**cfg, "password": "mala"})
    assert buzones.probar_buzon(None, "org-pruebas")["ok"] is False

    with pytest.raises(RuntimeError, match="IMAP select"):
        _contar({**cfg, "folder": "NoExiste"})
