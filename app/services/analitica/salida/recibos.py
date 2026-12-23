"""Recibo verificable de una respuesta: la evidencia de CÓMO se obtuvo un número (docs/MOTOR_ANALITICO.md §7).

Documento firmado con Ed25519 (D8: una clave por despliegue, `ANALITICA_CLAVE_FIRMA`,
con `kid` para la rotación) que dice qué se preguntó, qué SQL se ejecutó, de qué métrica
salió y en qué versión, qué uniones recorrió, en qué motor y con qué frescura, con qué
alcance, la HUELLA de los datos (y el valor solo si es un único número) y su posición en
la cadena de auditoría. Se verifica SIN acceso al sistema con la clave pública
(`GET /analitica/recibos/clave-publica`).

Lo que NO dice, y va escrito dentro: no certifica que el número sea correcto, sino cómo
se obtuvo. Sin clave configurada se emite con `firma: null` explícito.

Nunca lleva filas: un recibo se comparte por correo (RGPD: solo la huella).
"""
from __future__ import annotations

import base64
import hashlib
import json
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Optional
from app.services.textos_de_salida import texto

FORMATO = 1
#: 30-11-2026: el aviso sale del catálogo (`recibo.aviso`) en el idioma de quien pide el recibo.
AVISO_CLAVE = "recibo.aviso"


def canonico(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode("utf-8")


def _valor_normal(v: Any) -> Any:
    """Misma fila → misma huella, venga de PostgreSQL o de DuckDB (decimales, fechas, booleanos)."""
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, (int, float, Decimal)):
        return round(float(v), 6)
    if isinstance(v, datetime):
        v = v.astimezone(timezone.utc).replace(tzinfo=None) if v.tzinfo else v
        return v.isoformat()
    if isinstance(v, date):
        return v.isoformat()
    return str(v)


def huella_datos(columnas: list[str], filas: list[list[Any]]) -> dict:
    normalizadas = [[_valor_normal(v) for v in f] for f in filas]
    sha = hashlib.sha256(canonico({"c": [str(c).lower() for c in columnas], "f": normalizadas})).hexdigest()
    huella = {"filas": len(filas), "columnas": list(columnas), "sha256": sha, "valor": None}
    if len(filas) == 1 and len(filas[0]) == 1:
        huella["valor"] = normalizadas[0][0]
    return huella


# ── Claves ────────────────────────────────────────────────────────────────────

def _clave_privada(material: Optional[str] = None):
    # import tardío: cryptography.hazmat.primitives no se carga al arrancar
    from cryptography.hazmat.primitives import serialization
    # import tardío: cryptography.hazmat.primitives.asymmetric.ed25519 no se carga al arrancar
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    if material is None:
        from app.core.config import settings
        material = settings.ANALITICA_CLAVE_FIRMA
    material = (material or "").strip()
    if not material:
        return None
    if material.startswith("-----BEGIN"):
        return serialization.load_pem_private_key(material.encode(), password=None)
    crudo = base64.b64decode(material)
    return Ed25519PrivateKey.from_private_bytes(crudo[:32])


def _publica_cruda(privada) -> bytes:
    # import tardío: cryptography.hazmat.primitives no se carga al arrancar
    from cryptography.hazmat.primitives import serialization
    return privada.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)


def kid_de(publica_cruda: bytes) -> str:
    return hashlib.sha256(publica_cruda).hexdigest()[:16]


def clave_publica(material: Optional[str] = None) -> Optional[dict]:
    """{kid, algoritmo, clave (base64 cruda)} de la clave actual, más las anteriores aceptadas."""
    privada = _clave_privada(material)
    if privada is None:
        return None
    cruda = _publica_cruda(privada)
    return {"kid": kid_de(cruda), "algoritmo": "Ed25519", "clave": base64.b64encode(cruda).decode(),
            "anteriores": _anteriores()}


def _anteriores() -> list[dict]:
    from app.core.config import settings
    salida = []
    for par in (settings.ANALITICA_CLAVES_ANTERIORES or "").split(","):
        kid, _, clave = par.strip().partition(":")
        if kid and clave:
            salida.append({"kid": kid.strip(), "clave": clave.strip()})
    return salida


def firmar(payload: dict, material: Optional[str] = None) -> tuple[Optional[str], Optional[str]]:
    """(firma base64, kid) o (None, None) si el despliegue no tiene clave."""
    privada = _clave_privada(material)
    if privada is None:
        return None, None
    return base64.b64encode(privada.sign(canonico(payload))).decode(), kid_de(_publica_cruda(privada))


def verificar(payload: dict, firma: Optional[str], clave_publica_b64: str) -> bool:
    """Lo que ejecuta un tercero, sin acceso al sistema."""
    if not firma:
        return False
    # import tardío: cryptography.exceptions no se carga al arrancar
    from cryptography.exceptions import InvalidSignature
    # import tardío: cryptography.hazmat.primitives.asymmetric.ed25519 no se carga al arrancar
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    try:
        Ed25519PublicKey.from_public_bytes(base64.b64decode(clave_publica_b64)).verify(
            base64.b64decode(firma), canonico(payload))
        return True
    except (InvalidSignature, ValueError, TypeError):
        return False


def verificar_con_despliegue(payload: dict, firma: Optional[str], kid: Optional[str]) -> dict:
    """Verifica con la clave actual o con una anterior del mismo `kid` (rotación)."""
    actual = clave_publica()
    candidatas = []
    if actual:
        candidatas.append((actual["kid"], actual["clave"]))
        candidatas += [(a["kid"], a["clave"]) for a in actual["anteriores"]]
    else:
        candidatas += [(a["kid"], a["clave"]) for a in _anteriores()]
    for k, clave in candidatas:
        if kid and k != kid:
            continue
        if verificar(payload, firma, clave):
            return {"valido": True, "kid": k}
    return {"valido": False, "kid": kid, "motivo": texto("recibo.sin_firma" if not firma else "recibo.firma_no_corresponde")}


# ── Contenido ────────────────────────────────────────────────────────────────

def construir(*, org_id: str, usuario_id: Optional[str], pregunta: str, modo: str, sql: Optional[str],
              decision: Optional[dict], alcance: Optional[dict], columnas: list[str], filas: list[list[Any]],
              metrica: Optional[dict] = None, verificacion: Optional[dict] = None,
              auditoria: Optional[dict] = None, emitido: Optional[datetime] = None) -> dict:
    origen: dict = {"modo": modo}
    if metrica:
        origen["metrica"] = metrica
        origen["compuesto_por"] = "el sistema, desde la definición de la métrica"
    elif modo == "sql":
        origen["compuesto_por"] = "el modelo (SQL validado por la política, sin métrica)"
    elif modo == "calculada":
        origen["compuesto_por"] = "el cálculo de dominio registrado de la métrica"
    return {
        "formato": FORMATO,
        "emitido_en": (emitido or datetime.now(timezone.utc)).isoformat(),
        "organizacion": org_id,
        "usuario": usuario_id,
        "pregunta": pregunta,
        "origen_del_numero": origen,
        "sql_ejecutado": sql,
        "motor": decision or {},
        "alcance": alcance or {},
        "resultado": huella_datos(columnas, filas),
        "verificacion": verificacion or {"resumen": texto("recibo.sin_verificacion")},
        "auditoria": auditoria or {},
        "aviso": texto(AVISO_CLAVE),
    }
