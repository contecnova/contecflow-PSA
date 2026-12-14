"""Entrada automática de alertas desde fuentes de amenazas (PENDIENTE 76, bloque 6; PORTAL_SERVICIO.md §2.4).

Opcional y apagada por defecto (`PORTAL_ALERTAS_FUENTES` vacío). Fuentes:

- `nvd`: API 2.0 de CVE del NVD (`PORTAL_ALERTAS_FUENTE_NVD_URL`), lo modificado desde la última lectura con CVSS
  ≥ `PORTAL_ALERTAS_CVSS_MINIMO`; sus CPE se cruzan con los productos de la CMDB (`sw_products.cpe_vendor` /
  `cpe_product`) para **proponer** como destinatarios a los clientes con ese producto instalado.
- `cert`: RSS de un CERT (`PORTAL_ALERTAS_FUENTE_CERT_URL`).

Todo entra **solo como borrador** (`automatica`, sin autor): pasa por la revisión y la aprobación de siempre, nunca
llega al portal sin aprobar. Lo ya traído (`fuente_ref`) no se duplica. Las peticiones salen por el cliente HTTP
validado (`app/core/outbound_url.cliente_httpx`) y un fallo de la fuente no para el trabajo.
"""
from __future__ import annotations

import logging
import xml.etree.ElementTree as ET  # noqa: S405 - RSS de una fuente configurada; sin entidades externas (ver _rss)
from datetime import timedelta
from typing import Optional

from app.models.portal_alertas import AlertaDelPortal
from app.services.portal_servicio import comun

logger = logging.getLogger(__name__)


def _descargar(url: str, params: Optional[dict] = None, db=None) -> Optional[bytes]:
    """GET con el cliente de salida validado. Devuelve None si falla (se reintenta en la siguiente vuelta).

    La espera sale del ajuste común `OUTBOUND_HTTP_TIMEOUT_SECONDS` (20 s mientras el operador no lo fije)."""
    from app.core.outbound_url import cliente_httpx, validate_outbound_url
    from app.services.settings_service import outbound_http_timeout
    try:
        destino = validate_outbound_url(url, field="fuente")
        with cliente_httpx(timeout=outbound_http_timeout(db, default=20.0)) as cliente:
            r = cliente.get(destino, params=params or {}, headers={"User-Agent": "contecflow-alertas"})
        if r.status_code != 200:
            logger.warning("fuente de alertas %s -> HTTP %s", url, r.status_code)
            return None
        return r.content
    except Exception:  # noqa: BLE001
        logger.warning("fuente de alertas %s sin respuesta", url, exc_info=True)
        return None


def _ya(db, org: str, refs: list[str]) -> set[str]:
    if not refs:
        return set()
    return {r for (r,) in db.query(AlertaDelPortal.fuente_ref).filter(AlertaDelPortal.organization_id == org,
                                                                      AlertaDelPortal.fuente_ref.in_(refs))}


def _productos_por_cpe(db, org: str, cpes: list[tuple[str, str]]) -> list[str]:
    from sqlalchemy import func
    from app.models.cmdb_software import SoftwareProduct
    ids: set[str] = set()
    for vendor, producto in cpes[:50]:
        for (i,) in db.query(SoftwareProduct.id).filter(
                SoftwareProduct.organization_id == org,
                func.lower(SoftwareProduct.cpe_product) == producto.lower(),
                (SoftwareProduct.cpe_vendor.is_(None)) | (func.lower(SoftwareProduct.cpe_vendor) == vendor.lower())):
            ids.add(i)
    return sorted(ids)


def _cpes(cve: dict) -> list[tuple[str, str]]:
    salida = []
    for conf in cve.get("configurations") or []:
        for nodo in conf.get("nodes") or []:
            for m in nodo.get("cpeMatch") or []:
                partes = str(m.get("criteria") or "").split(":")
                if len(partes) > 5:
                    salida.append((partes[3], partes[4]))
    return list(dict.fromkeys(salida))


def _puntuacion(cve: dict) -> float:
    metricas = cve.get("metrics") or {}
    for clave in ("cvssMetricV40", "cvssMetricV31", "cvssMetricV30", "cvssMetricV2"):
        for m in metricas.get(clave) or []:
            try:
                return float((m.get("cvssData") or {}).get("baseScore") or 0)
            except (TypeError, ValueError):
                continue
    return 0.0


def leer_nvd(db, org: str, aj, desde) -> int:
    import json
    url = str(aj.PORTAL_ALERTAS_FUENTE_NVD_URL or "")
    if not url:
        return 0
    crudo = _descargar(url, {"lastModStartDate": desde.strftime("%Y-%m-%dT%H:%M:%S.000"),
                             "lastModEndDate": comun.ahora().strftime("%Y-%m-%dT%H:%M:%S.000")}, db=db)
    if not crudo:
        return 0
    try:
        datos = json.loads(crudo)
    except ValueError:
        return 0
    minimo = float(aj.PORTAL_ALERTAS_CVSS_MINIMO or 0)
    vulns = [v.get("cve") or {} for v in datos.get("vulnerabilities") or []]
    ya = _ya(db, org, [v.get("id") for v in vulns if v.get("id")])
    n = 0
    for cve in vulns[:200]:
        ref = cve.get("id")
        puntos = _puntuacion(cve)
        if not ref or ref in ya or puntos < minimo:
            continue
        texto = next((d.get("value") for d in cve.get("descriptions") or [] if d.get("lang") == "en"), "") or ""
        productos = _productos_por_cpe(db, org, _cpes(cve))
        propuesta = {"modo": "afectados", "productos": productos} if productos else {"modo": "todos"}
        from app.services.portal_servicio.alertas import crear
        crear(db, None, {"_org": org, "tipo": "vulnerabilidad", "gravedad": "critica" if puntos >= 9 else "aviso",
                         "idioma": "en", "titulo": f"{ref} (CVSS {puntos:g})", "cuerpo": texto[:4000],
                         "fuente": "cve", "fuente_ref": ref, "pide_medida": True,
                         "fuente_url": f"https://nvd.nist.gov/vuln/detail/{ref}", "destino": propuesta},
              automatica=True, propuesta=propuesta)
        n += 1
    return n


def _rss(crudo: bytes) -> list[dict]:
    if b"<!ENTITY" in crudo or b"<!DOCTYPE" in crudo:   # sin DTD ni entidades (XXE / billion laughs)
        return []
    try:
        raiz = ET.fromstring(crudo)  # noqa: S314 - sin DTD (comprobado arriba)
    except ET.ParseError:
        return []
    salida = []
    for item in raiz.iter("item"):
        salida.append({"titulo": (item.findtext("title") or "").strip(), "enlace": (item.findtext("link") or "").strip(),
                       "texto": (item.findtext("description") or "").strip(),
                       "ref": (item.findtext("guid") or item.findtext("link") or "").strip()[:80]})
    return salida


def leer_cert(db, org: str, aj) -> int:
    url = str(aj.PORTAL_ALERTAS_FUENTE_CERT_URL or "")
    if not url:
        return 0
    crudo = _descargar(url, db=db)
    if not crudo:
        return 0
    items = [i for i in _rss(crudo) if i["ref"] and i["titulo"]]
    ya = _ya(db, org, [i["ref"] for i in items])
    n = 0
    from app.services.portal_servicio.alertas import crear
    for i in items[:50]:
        if i["ref"] in ya:
            continue
        crear(db, None, {"_org": org, "tipo": "amenaza", "gravedad": "aviso", "titulo": i["titulo"][:300],
                         "cuerpo": i["texto"][:4000], "fuente": "cert", "fuente_ref": i["ref"],
                         "fuente_url": i["enlace"][:500] or None}, automatica=True)
        n += 1
    return n


def leer(db, org: str) -> int:
    aj = comun.ajustes(db, org)
    fuentes = {f.strip() for f in str(aj.PORTAL_ALERTAS_FUENTES or "").split(",") if f.strip()}
    if not fuentes:
        return 0
    horas = max(1, int(aj.PORTAL_ALERTAS_FUENTES_HORAS or 6))
    n = 0
    if "nvd" in fuentes:
        n += leer_nvd(db, org, aj, comun.ahora() - timedelta(hours=horas))
    if "cert" in fuentes:
        n += leer_cert(db, org, aj)
    return n


def leer_si_toca(db, org: str, hora: int) -> int:
    aj = comun.ajustes(db, org)
    if not str(aj.PORTAL_ALERTAS_FUENTES or "").strip():
        return 0
    horas = max(1, int(aj.PORTAL_ALERTAS_FUENTES_HORAS or 6))
    return leer(db, org) if hora % horas == 0 else 0
