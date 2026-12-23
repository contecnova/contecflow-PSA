"""Punto de control de la cadena de auditoría (PENDIENTE 71, 10-12-2026; docs/DECISIONES.md §11).

El informe de cumplimiento verificaba la cadena HMAC `audit_logs` ENTERA en cada apertura (~35 µs por fila, lineal).
Ahora:

- `verificar_y_avanzar(db, org)`: la verificación COMPLETA programada (tarea del beat `auditoria_verificar_cadena`,
  a diario a `AUDIT_CHAIN_CHECKPOINT_HOUR`:`AUDIT_CHAIN_CHECKPOINT_MINUTE`). Recorre la cadena entera de la empresa y,
  si sale sin roturas, avanza el punto de control (`audit_chain_checkpoints`: última `seq` y su huella). Si encuentra
  roturas el punto NO avanza, queda el resultado (`ultima_ok = False`, cuántas y la primera) y se avisa a los
  administradores con la alerta de seguridad de siempre (`seguridad_de_cuentas.alertas`). La cabeza guardada se pasa
  como `cabeza_esperada`: una cadena más corta que el punto de control (borrado del final) es una rotura.
- `para_el_informe(db, org)`: verifica solo el tramo posterior al punto, enlazándolo con la huella guardada (y
  comprobando que la fila del punto sigue ahí y casa); el control queda en «atención» también si la última
  verificación completa encontró roturas (una fila vieja cambiada no está en el tramo). Sin punto de control, con la
  firma del punto inválida o con la última verificación completa más antigua que
  `AUDIT_CHAIN_CHECKPOINT_MAX_AGE_HOURS` (beat parado), verifica entera como antes.

El punto va firmado con HMAC (clave del llavero `AUDIT_CHAIN_KEYS`, la que firma la cadena; `chain_key_id` dice cuál):
quien solo tiene la base no puede adelantarlo. Rotar el llavero no lo invalida mientras la clave anterior siga en
el llavero (lo mismo que la cadena); la siguiente verificación lo firma ya con la nueva.

Cada verificación programada deja `VERIFY audit_chain` en la cadena de la empresa (resultado, filas y roturas).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional
from app.db import cadena_auditoria
from app.db.cadena_auditoria import claves
from app.models.enterprise import PuntoDeControlDeLaCadena
from app.services.seguridad_de_cuentas import alertas
from app.services.textos_de_salida import texto

logger = logging.getLogger(__name__)

RECURSO = "audit_chain"


# ── Firma del punto ───────────────────────────────────────────────────────────

def _instante(v) -> Optional[str]:
    if v is None:
        return None
    if v.tzinfo is None:          # SQLite devuelve sin zona: se guardó en UTC
        v = v.replace(tzinfo=timezone.utc)
    return v.astimezone(timezone.utc).isoformat(timespec="seconds")


def _canon(p) -> bytes:
    datos = {"organization_id": str(p.organization_id), "seq": p.seq, "entry_hash": p.entry_hash,
             "verificado_en": _instante(p.verificado_en), "ultima_en": _instante(p.ultima_en),
             "ultima_ok": p.ultima_ok, "ultima_filas": p.ultima_filas, "ultima_roturas": p.ultima_roturas,
             "ultima_rotura_seq": p.ultima_rotura_seq}
    return json.dumps(datos, sort_keys=True, separators=(",", ":")).encode()


def _firmar(p) -> None:
    clave_id, clave = next(iter(claves().items()))
    p.chain_key_id = clave_id
    p.firma = hmac.new(clave, b"contecflow/audit-checkpoint/v1|" + _canon(p), hashlib.sha256).hexdigest()


def firma_valida(p) -> bool:
    clave = claves().get(p.chain_key_id or "")
    if clave is None or not p.firma:
        return False
    esperada = hmac.new(clave, b"contecflow/audit-checkpoint/v1|" + _canon(p), hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperada, p.firma)


def de_la_empresa(db, org: str):
    return db.query(PuntoDeControlDeLaCadena).filter(PuntoDeControlDeLaCadena.organization_id == org).first()


def _ahora() -> datetime:
    # Segundos enteros: lo firmado es lo que se guarda (y lo que devuelve la base).
    # import tardío: los tests sustituyen `utcnow_aware`
    from app.core.timeutil import utcnow_aware  # PENDIENTE 146: un único reloj
    return utcnow_aware().replace(microsecond=0)


# ── Verificación completa programada ──────────────────────────────────────────

def verificar_y_avanzar(db, org: str) -> dict:
    """Verifica la cadena entera de `org` y avanza el punto de control solo si sale sin roturas.

    No confirma (lo hace quien llama: `en_cada_organizacion` confirma tras cada empresa).
    """
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log

    p = de_la_empresa(db, org)
    punto_valido = p is None or firma_valida(p)
    esperada = ({"seq": p.seq, "entry_hash": p.entry_hash} if p is not None and punto_valido and p.seq else None)
    r = cadena_auditoria.verificar(db, org, esperada)
    if p is None:
        p = PuntoDeControlDeLaCadena(organization_id=org)
        db.add(p)
    anterior = p.seq if punto_valido else None
    ahora = _ahora()
    ok = bool(r["ok"]) and punto_valido
    roturas = list(r["breaks"])
    if r.get("expected_head") and not r["expected_head"]["found"]:
        # La cadena ya no llega hasta el punto de control (o esa fila cambió): truncamiento.
        roturas.insert(0, {"id": None, "seq": r["expected_head"]["seq"], "reason": "checkpoint_missing"})
    if not punto_valido:
        roturas.insert(0, {"id": None, "seq": p.seq, "reason": "checkpoint_signature_invalid"})
    total = r["breaks_total"] + (len(roturas) - len(r["breaks"]))
    p.ultima_en, p.ultima_ok, p.ultima_filas = ahora, ok, r["rows_checked"]
    p.ultima_roturas = total
    p.ultima_rotura_seq = next((b.get("seq") for b in roturas if b.get("seq") is not None), None)
    if not punto_valido:
        # Descartado: un punto que no casa con su firma no sirve de referencia. Se avisa y, hasta la siguiente
        # verificación completa sin roturas, el informe verifica entera.
        p.seq = p.entry_hash = p.verificado_en = None
        alertas.a_los_admins(db, org, "seguridad.alerta.cadena_punto_no_valido")
    if ok and r["head"]["seq"]:
        p.seq, p.entry_hash, p.verificado_en = r["head"]["seq"], r["head"]["entry_hash"], ahora
    elif not ok and punto_valido:
        alertas.a_los_admins(db, org, "seguridad.alerta.cadena_rota", n=total, fila=p.ultima_rotura_seq or "—")
    _firmar(p)
    resultado = {"ok": ok, "rows_checked": r["rows_checked"], "breaks_total": total,
                 "checkpoint_seq": p.seq, "previous_checkpoint_seq": anterior, "advanced": bool(ok and p.seq)}
    audit_log(db, None, "VERIFY", RECURSO, resource_name="scheduled full verification", organization_id=org,
              metadata={**resultado, "breaks": roturas[:20]})
    db.flush()
    if not ok:
        logger.warning("cadena de auditoría de %s: %d roturas; el punto de control no avanza", org, total)
    return resultado


# ── Informe de cumplimiento ───────────────────────────────────────────────────

def _fecha(v) -> str:
    if v.tzinfo is None:
        v = v.replace(tzinfo=timezone.utc)
    return v.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def para_el_informe(db, org: str) -> dict:
    """Lo que el control `audit_chain` del informe mide: tramo nuevo desde el punto de control, o entera."""
    from app.core.config import settings

    p = de_la_empresa(db, org)
    valido = p is not None and firma_valida(p)
    horas = int(settings.AUDIT_CHAIN_CHECKPOINT_MAX_AGE_HOURS or 0)
    caducado = bool(valido and horas and p.ultima_en is not None and (
        datetime.now(timezone.utc) - (p.ultima_en if p.ultima_en.tzinfo else p.ultima_en.replace(tzinfo=timezone.utc))
        > timedelta(hours=horas)))
    usable = valido and p.seq and p.entry_hash and p.ultima_en is not None and not caducado
    if not usable:
        esperada = {"seq": p.seq, "entry_hash": p.entry_hash} if valido and p.seq else None
        r = cadena_auditoria.verificar(db, org, esperada)
        clave = ("cumplimiento.cadena.completa_caducado" if caducado else
                 "cumplimiento.cadena.completa_no_valido" if p is not None and not valido else
                 "cumplimiento.cadena.completa")
        return {"ok": r["ok"], "rows_checked": r["rows_checked"], "rows_verified_now": r["rows_checked"],
                "breaks_total": r["breaks_total"], "head": r["head"], "mode": "full", "checkpoint": None,
                "evidence": texto(clave, n=r["rows_checked"], horas=horas)}

    r = cadena_auditoria.verificar(db, org, desde={"seq": p.seq, "entry_hash": p.entry_hash})
    evidencia = [texto("cumplimiento.cadena.incremental", seq=p.seq, fecha=_fecha(p.verificado_en),
                       n=r["rows_checked"])]
    roturas = r["breaks_total"]
    if not p.ultima_ok:
        roturas += int(p.ultima_roturas or 0)
        evidencia.append(texto("cumplimiento.cadena.ultima_rota", fecha=_fecha(p.ultima_en), n=p.ultima_roturas or 0))
    return {"ok": bool(r["ok"] and p.ultima_ok), "rows_checked": int(p.seq) + r["rows_checked"],
            "rows_verified_now": r["rows_checked"], "breaks_total": roturas, "head": r["head"], "mode": "incremental",
            "checkpoint": {"seq": int(p.seq), "verified_at": _instante(p.verificado_en),
                           "last_full_run_at": _instante(p.ultima_en), "last_full_run_ok": bool(p.ultima_ok)},
            "evidence": " ".join(evidencia)}
