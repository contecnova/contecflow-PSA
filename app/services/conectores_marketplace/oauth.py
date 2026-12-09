"""Tokens OAuth 2.0 de los conectores, con renovación y guardado cifrado (09-12-2026, PENDIENTE 42).

El token de acceso y su caducidad se guardan en la configuración cifrada de la instalación
(`access_token`, `token_caduca_en`, segundos epoch). Se renueva cuando falta o caduca en menos de
`MARGEN` segundos, o si la fuente respondió 401 (`forzar=True`). Si el proveedor rota el
`refresh_token` (Workday, Salesforce con rotación, NetSuite), el nuevo se guarda también: si no, la
siguiente renovación fallaría.
"""
from __future__ import annotations

import time
from typing import Optional

from app.services.conectores_marketplace.base import Contexto, ErrorDeConector

MARGEN = 60


def token_vigente(ctx: Contexto) -> Optional[str]:
    tok, caduca = ctx.config.get("access_token"), ctx.config.get("token_caduca_en")
    try:
        if tok and caduca and float(caduca) - MARGEN > time.time():
            return str(tok)
    except (TypeError, ValueError):
        return None
    return None


def renovar(ctx: Contexto, token_url: str, cuerpo: dict, *, auth=None, headers: Optional[dict] = None) -> str:
    r = ctx.http.json("POST", token_url, data=cuerpo, auth=auth, headers=headers or {})
    acceso = (r or {}).get("access_token")
    if not acceso:
        raise ErrorDeConector("AUTH_FAILED", "El proveedor no devolvió un token")
    nuevo = {"access_token": acceso, "token_caduca_en": time.time() + int(r.get("expires_in") or 3600)}
    if r.get("refresh_token"):
        nuevo["refresh_token"] = r["refresh_token"]
    if r.get("instance_url"):          # Salesforce
        nuevo["instance_url"] = r["instance_url"]
    ctx.config.update(nuevo)
    ctx.guardar(nuevo)
    return str(acceso)


def token(ctx: Contexto, token_url: str, cuerpo: dict, *, forzar: bool = False, auth=None,
          headers: Optional[dict] = None) -> str:
    if not forzar:
        vigente = token_vigente(ctx)
        if vigente:
            return vigente
    return renovar(ctx, token_url, cuerpo, auth=auth, headers=headers)


def con_renovacion(ctx: Contexto, obtener, llamar):
    """`llamar(token)`; si la fuente responde 401, renueva una vez (`obtener(forzar=True)`) y repite."""
    try:
        return llamar(obtener(False))
    except ErrorDeConector as exc:
        if exc.estado_http != 401:
            raise
        return llamar(obtener(True))
