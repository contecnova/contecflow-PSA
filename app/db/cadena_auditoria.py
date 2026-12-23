"""Registro de auditoría a prueba de manipulación (revisión 2026-11, lo que ya tenía el gestor documental).

Cada fila de `audit_logs` se encadena con la anterior de SU empresa:

- `seq`: posición en la cadena de la empresa (1, 2, 3…; sin huecos);
- `prev_hash`: la huella de la fila anterior (64 ceros en la primera);
- `entry_hash`: HMAC-SHA256 de los campos de la fila más `seq` y `prev_hash`;
- `chain_key_id`: huella corta de la clave con la que se firmó.

La clave del HMAC no está en la base: quien sólo tenga acceso a la base puede
cambiar una fila, pero no recalcular su huella, y la verificación lo encuentra.

Llavero propio (PENDIENTE 21, 06-12-2026): las claves están en `AUDIT_CHAIN_KEYS`
(base64, separadas por comas; la primera firma, todas verifican), independientes
de `SECRET_KEY`. Antes se derivaban de `SECRET_KEY` y rotarla sin dejar la vieja en
`SECRET_KEY_PREVIOUS` dejaba todas las filas anteriores como `unknown_key`. El setup
crea el llavero si falta con una clave nueva y la que se usaba hasta entonces
(derivada de `SECRET_KEY`). Las claves derivadas de `SECRET_KEY` y de
`SECRET_KEY_PREVIOUS` siguen verificando (instalaciones sin llavero o lo firmado
antes). Rotar la cadena: poner una clave nueva DELANTE en `AUDIT_CHAIN_KEYS` y no
quitar las anteriores (`python scripts/llavero_de_auditoria.py rotar`).

Lo que detecta: una fila cambiada (huella), una fila borrada del medio (hueco en
`seq` o `prev_hash` que no casa) y una fila inventada (no se puede firmar sin la
clave). Lo que NO detecta solo: que se borren las últimas filas. Para eso está
la exportación firmada: guarda la cabeza (`seq` y huella), y la verificación
puede comprobar que esa cabeza sigue en la cadena (`cabeza_esperada`). El punto de control
de la verificación programada (PENDIENTE 71, `app/services/punto_de_control_de_la_cadena.py`)
es otra cabeza guardada: `verificar(..., desde=punto)` recorre solo el tramo posterior.

`user_id` no entra en la huella: la clave ajena es `ON DELETE SET NULL` y borrar
un usuario lo cambia legítimamente. Su nombre (`user_name`) sí entra.

La exportación se firma con Ed25519 (clave derivada de la clave actual del llavero); la
pública está en `GET /enterprise/audit-log/chain/public-key` y dentro del propio
fichero, para que un auditor compruebe la firma sin acceder al sistema.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
from collections import deque
from datetime import datetime, timezone
from typing import Iterable, Optional

import logging

from sqlalchemy import inspect, text
from sqlalchemy.orm import object_session

from app.core import timeutil
from app.db.session import sin_filtro_de_tenant

CERO = "0" * 64
CAMPOS = ("organization_id", "user_name", "ip_address", "user_agent", "action", "resource", "resource_id",
          "resource_name", "old_values", "new_values", "metadata", "created_at")
_CACHE = "_cadena_auditoria"
# La cadena de una empresa, o la de las filas sin empresa (`:org` NULL).
_SQL_CABEZA = ("SELECT seq, entry_hash FROM audit_logs "
               "WHERE (organization_id = :org OR (organization_id IS NULL AND :org IS NULL)) "
               "AND seq IS NOT NULL ORDER BY seq DESC LIMIT 1")
#: PENDIENTE 148: la cabeza desde `audit_log_chain_heads` (`app/db/auditoria_inmutable.instalar_cabezas`).
_SQL_CABEZA_RAPIDA = "SELECT seq, entry_hash FROM audit_log_chain_heads WHERE org_key = :k"
_SQL_SIN_ENCADENAR = ("SELECT id, organization_id, user_name, ip_address, user_agent, action, resource, resource_id, "
                      "resource_name, old_values, new_values, metadata, created_at FROM audit_logs "
                      "WHERE (organization_id = :org OR (organization_id IS NULL AND :org IS NULL)) "
                      "AND seq IS NULL ORDER BY created_at, id")


# ── Claves ────────────────────────────────────────────────────────────────────

def _secretos() -> list[str]:
    from app.core.config import settings
    anteriores = [c.strip() for c in (settings.SECRET_KEY_PREVIOUS or "").split(",") if c.strip()]
    return [settings.SECRET_KEY] + [c for c in anteriores if c != settings.SECRET_KEY]


def _clave_hmac(secreto: str) -> bytes:
    return hmac.new(secreto.encode(), b"contecflow/audit-chain/v1", hashlib.sha256).digest()


def _id_de_clave(clave: bytes) -> str:
    return hashlib.sha256(clave).hexdigest()[:16]


def claves_del_llavero() -> list[bytes]:
    """Las claves de `AUDIT_CHAIN_KEYS` (base64 de 32 bytes), en orden; las mal formadas se ignoran con aviso."""
    from app.core.config import settings
    salida = []
    for trozo in (getattr(settings, "AUDIT_CHAIN_KEYS", "") or "").split(","):
        trozo = trozo.strip()
        if not trozo:
            continue
        try:
            k = base64.b64decode(trozo, validate=True)
        except (ValueError, TypeError):
            k = b""
        if len(k) == 32:
            salida.append(k)
        else:
            logging.getLogger(__name__).warning("AUDIT_CHAIN_KEYS: una clave no es base64 de 32 bytes; se ignora")
    return salida


def clave_heredada_en_base64(secreto: str) -> str:
    """La clave que se derivaba de `secreto` (SECRET_KEY): para meterla en el llavero al crearlo."""
    return base64.b64encode(_clave_hmac(secreto)).decode()


def claves() -> dict[str, bytes]:
    """{id: clave}: las del llavero (la primera firma) y después las derivadas de SECRET_KEY y las anteriores."""
    salida = {}
    for k in claves_del_llavero() + [_clave_hmac(s) for s in _secretos()]:
        salida.setdefault(_id_de_clave(k), k)
    return salida


def _semilla_de_firma(clave: bytes) -> bytes:
    return hmac.new(clave, b"contecflow/audit-export-signing/v2", hashlib.sha256).digest()


def _clave_de_firma():
    # import tardío: cryptography.hazmat.primitives.asymmetric.ed25519 no se carga al arrancar
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    llavero = claves_del_llavero()
    if llavero:
        return Ed25519PrivateKey.from_private_bytes(_semilla_de_firma(llavero[0]))
    from app.core.config import settings   # sin llavero: como hasta ahora
    semilla = hmac.new(settings.SECRET_KEY.encode(), b"contecflow/audit-export-signing/v1", hashlib.sha256).digest()
    return Ed25519PrivateKey.from_private_bytes(semilla)


def firmar_bytes(datos: bytes) -> bytes:
    """Firma Ed25519 con la clave de exportación (API pública: antes otros
    módulos usaban `_clave_de_firma` directamente)."""
    return _clave_de_firma().sign(datos)


def huella_de_clave_publica() -> str:
    """SHA-256 de la clave pública (PEM): para comprobar que la clave que trae un
    documento es la publicada por la plataforma."""
    return hashlib.sha256(clave_publica_pem().encode()).hexdigest()


def clave_publica_pem() -> str:
    # import tardío: cryptography.hazmat.primitives no se carga al arrancar
    from cryptography.hazmat.primitives import serialization
    return _clave_de_firma().public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()


# ── Huella ────────────────────────────────────────────────────────────────────

def _instante(valor) -> Optional[str]:
    if valor is None:
        return None
    if isinstance(valor, str):
        valor = datetime.fromisoformat(valor)
    if valor.tzinfo is None:          # SQLite devuelve sin zona: se guardó en UTC
        valor = valor.replace(tzinfo=timezone.utc)
    return valor.astimezone(timezone.utc).isoformat(timespec="microseconds")


def huella(clave: bytes, fila: dict, seq: int, prev_hash: str) -> str:
    """HMAC-SHA256 de la fila canónica (JSON con claves ordenadas)."""
    datos = {c: fila.get(c) for c in CAMPOS}
    datos["created_at"] = _instante(datos["created_at"])
    # La columna es texto: lo que se sella puede llegar como número y la base lo devuelve como texto.
    if datos["organization_id"] is not None:
        datos["organization_id"] = str(datos["organization_id"])
    datos["seq"], datos["prev_hash"] = int(seq), prev_hash
    canon = json.dumps(datos, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    return hmac.new(clave, canon.encode(), hashlib.sha256).hexdigest()


def _fila_de(objeto) -> dict:
    return {c: getattr(objeto, "metadata_" if c == "metadata" else c, None) for c in CAMPOS}


# ── Escribir: se llama desde el evento `before_insert` de AuditLog ─────────────

def _cabeza(conexion, org) -> tuple[int, str]:
    """(seq, huella) de la última fila de la cadena de la empresa (0, ceros si no hay)."""
    postgres = conexion.dialect.name == "postgresql"
    previo, cabezas = None, False
    if postgres:
        # Un candado por empresa hasta el final de la transacción: dos escrituras
        # a la vez no pueden coger la misma cabeza.
        conexion.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"audit:{org or ''}"})
        # La política RLS sólo deja ver la empresa de la sesión; la cabeza de otra
        # cadena (la global, o la de la empresa a la que escribe un superadmin) no
        # se vería. Se lee sin empresa y se restaura lo que hubiera.
        # PENDIENTE 148 (migración 386): si está la tabla de cabezas (la mantiene un disparador en la misma
        # transacción y bajo el mismo candado), la cabeza es una fila por clave primaria; sin ella, el índice
        # `(organization_id, seq)` como siempre (con `audit_logs` particionada recorrería cada partición).
        previo, cabezas = conexion.execute(text(
            "SELECT current_setting('app.tenant', true), to_regclass('audit_log_chain_heads') IS NOT NULL")).first()
        conexion.execute(text("SELECT set_config('app.tenant', '', true)"))
    try:
        if postgres and cabezas:
            fila = conexion.execute(text(_SQL_CABEZA_RAPIDA), {"k": org or ""}).first()
        else:
            fila = conexion.execute(text(_SQL_CABEZA), {"org": org}).first()
    finally:
        if postgres:
            conexion.execute(text("SELECT set_config('app.tenant', :v, true)"), {"v": previo or ""})
    return (int(fila[0]), fila[1]) if fila else (0, CERO)


_PENDIENTES = "_auditoria_por_encadenar"


def al_confirmar() -> bool:
    from app.core.config import settings
    return getattr(settings, "AUDITORIA_ENCADENAR", "al_confirmar") == "al_confirmar"


def encadenar(conexion, objeto) -> None:
    if objeto.created_at is None:
        objeto.created_at = timeutil.utcnow_aware()
    sesion = object_session(objeto)
    if sesion is not None and al_confirmar():
        # PENDIENTE 128: sin `seq` hasta el commit (`encadenar_pendientes`); el disparador deja encadenar una fila sin
        # `seq` una vez. Sin candado aquí: una transacción larga ya no bloquea a las demás de su empresa.
        sesion.info.setdefault(_PENDIENTES, []).append(objeto)
        return
    cache = sesion.info.setdefault(_CACHE, {}) if sesion is not None else {}
    org = str(objeto.organization_id) if objeto.organization_id is not None else None
    seq, anterior = cache[org] if org in cache else _cabeza(conexion, org)
    clave_id, clave = next(iter(claves().items()))
    objeto.seq, objeto.prev_hash, objeto.chain_key_id = seq + 1, anterior, clave_id
    objeto.entry_hash = huella(clave, _fila_de(objeto), seq + 1, anterior)
    cache[org] = (seq + 1, objeto.entry_hash)


_SQL_ENCADENAR = text("UPDATE audit_logs SET seq = :seq, prev_hash = :prev, entry_hash = :hash, chain_key_id = :clave "
                      "WHERE id = :id AND seq IS NULL")


def encadenar_pendientes(sesion) -> int:
    """`before_commit` (PENDIENTE 128): encadena las filas de auditoría de esta transacción justo antes del commit.

    Por empresa en orden fijo (sin interbloqueos entre dos transacciones con varias empresas): candado de la empresa
    (dura lo que queda hasta el commit, que es esto), cabeza, y cada fila en su orden. Las filas ya insertadas sin
    `seq` se encadenan con un `UPDATE`; las que aún no se han volcado (`before_commit` llega ANTES del flush final)
    se insertan ya encadenadas, sin consulta de más. Si algo falla, el commit falla y la transacción entera se
    deshace: no quedan filas sin encadenar.
    """
    # import tardío: ciclo con app.models.enterprise
    from app.models.enterprise import AuditLog
    volcadas = [o for o in sesion.info.pop(_PENDIENTES, []) if o.seq is None and o.id is not None]
    # Solo las que ya llevan su empresa: si no, la sella `before_flush` (`session._sellar_organizacion`) y la huella
    # saldría con otra; esas (y las globales) se encadenan tras el volcado, como las ya insertadas.
    sin_volcar = sorted((o for o in sesion.new if isinstance(o, AuditLog) and o.seq is None and o.organization_id),
                        key=lambda o: inspect(o).insert_order or 0)
    hechas = _encadenar_filas(sesion, volcadas, sin_volcar)
    if sesion.new or sesion.dirty or sesion.deleted:
        sesion.flush()          # lo que quede (algún oyente puede añadir filas de auditoría al volcar)
        resto = [o for o in sesion.info.pop(_PENDIENTES, []) if o.seq is None and o.id is not None]
        hechas += _encadenar_filas(sesion, resto, [])
    sesion.info.pop(_PENDIENTES, None)
    return hechas


def _encadenar_filas(sesion, volcadas: list, sin_volcar: list) -> int:
    """Primero las ya insertadas (por fecha; a igual fecha, el orden de inserción), luego las por insertar en el
    orden en que se insertarán: el disparador de cabezas niega un `seq` que no sea mayor que la cabeza."""
    if not volcadas and not sin_volcar:
        return 0
    conexion = sesion.connection()
    por_empresa: dict = {}
    for o in sorted(volcadas, key=lambda x: _instante(x.created_at) or ""):
        por_empresa.setdefault(_empresa(o), ([], []))[0].append(o)
    for o in sin_volcar:
        if o.created_at is None:
            o.created_at = timeutil.utcnow_aware()
        por_empresa.setdefault(_empresa(o), ([], []))[1].append(o)
    postgres = conexion.dialect.name == "postgresql"
    for org in sorted(por_empresa, key=lambda k: k or ""):
        seq, anterior = _cabeza(conexion, org)
        previo = conexion.execute(text("SELECT current_setting('app.tenant', true)")).scalar() if postgres else None
        if postgres:
            conexion.execute(text("SELECT set_config('app.tenant', '', true)"))
        try:
            _encadenar_de_una_empresa(conexion, seq, anterior, *por_empresa[org])
        finally:
            if postgres:
                conexion.execute(text("SELECT set_config('app.tenant', :v, true)"), {"v": previo or ""})
    return len(volcadas) + len(sin_volcar)


def _encadenar_de_una_empresa(conexion, seq: int, anterior: str, ya: list, nuevas: list) -> None:
    """Las ya volcadas, con un solo `UPDATE` en lote (executemany); las nuevas, con sus campos puestos antes de
    insertarse."""
    # import tardío: sqlalchemy.orm.attributes no se carga al arrancar
    from sqlalchemy.orm.attributes import set_committed_value
    clave_id, clave = next(iter(claves().items()))
    lote = []
    for o in ya:
        seq += 1
        entrada = huella(clave, _fila_de(o), seq, anterior)
        lote.append({"seq": seq, "prev": anterior, "hash": entrada, "clave": clave_id, "id": o.id})
        for campo, valor in (("seq", seq), ("prev_hash", anterior), ("entry_hash", entrada),
                             ("chain_key_id", clave_id)):
            set_committed_value(o, campo, valor)
        anterior = entrada
    if lote:
        conexion.execute(_SQL_ENCADENAR, lote)
    for o in nuevas:
        seq += 1
        entrada = huella(clave, _fila_de(o), seq, anterior)
        o.seq, o.prev_hash, o.entry_hash, o.chain_key_id = seq, anterior, entrada, clave_id
        anterior = entrada


def _empresa(o):
    return str(o.organization_id) if o.organization_id is not None else None


def descartar_pendientes(sesion) -> None:
    """Tras un rollback: lo insertado ya no existe."""
    sesion.info.pop(_PENDIENTES, None)


def olvidar_cabezas(sesion) -> None:
    """Tras cada flush la cabeza se vuelve a leer de la base (ya incluye lo insertado)."""
    sesion.info.pop(_CACHE, None)


# ── Verificar ─────────────────────────────────────────────────────────────────

def _filas(db, org, desde_seq: int = 0) -> Iterable:
    """La cadena en su orden: primero las filas sin encadenar (por fecha), luego por `seq`.

    `desde_seq` (PENDIENTE 71): solo las encadenadas con `seq` mayor (el tramo tras un punto de control); las
    filas sin encadenar salen siempre, estén donde estén.

    PENDIENTE 60 (caso 10): solo las columnas que se usan (tuplas, sin objetos del ORM) y en dos
    consultas en vez de un `ORDER BY seq NULLS FIRST`, que el índice `(organization_id, seq)` no sirve:
    PostgreSQL leía la tabla entera y ordenaba en disco. Mismo orden que antes.
    """
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.models.enterprise import AuditLog
    columnas = [AuditLog.id, AuditLog.seq, AuditLog.prev_hash, AuditLog.entry_hash, AuditLog.chain_key_id,
                AuditLog.user_id, *(AuditLog.metadata_.label("metadata_") if c == "metadata" else getattr(AuditLog, c)
                                    for c in CAMPOS)]
    de_la_empresa = AuditLog.organization_id == org if org else AuditLog.organization_id.is_(None)
    with sin_filtro_de_tenant(db):
        sin_encadenar = db.query(*columnas).filter(de_la_empresa, AuditLog.seq.is_(None))
        yield from sin_encadenar.order_by(AuditLog.created_at, AuditLog.id).yield_per(1000)
        encadenadas = db.query(*columnas).filter(de_la_empresa, AuditLog.seq.isnot(None))
        if desde_seq:
            encadenadas = encadenadas.filter(AuditLog.seq > desde_seq)
        yield from encadenadas.order_by(AuditLog.seq, AuditLog.created_at, AuditLog.id).yield_per(1000)


def _comprobar_punto_de_partida(db, org, desde: dict, disponibles: dict) -> Optional[dict]:
    """La fila del punto de control sigue ahí, con la huella guardada y su HMAC bueno; si no, la rotura.

    Una cadena más corta que el punto de control (borrado del final) o una fila del punto cambiada se ven aquí:
    el punto de control no puede tapar un truncamiento.
    """
    s, h = int(desde["seq"]), desde.get("entry_hash")
    f = _fila_en(db, org, s)
    if f is None:
        return {"id": None, "seq": s, "reason": "checkpoint_missing"}
    clave = disponibles.get(f.chain_key_id or "")
    if f.entry_hash != h or clave is None or not hmac.compare_digest(
            huella(clave, _fila_de(f), f.seq, f.prev_hash or ""), f.entry_hash or ""):
        return {"id": f.id, "seq": s, "reason": "checkpoint_mismatch"}
    return None


def _roturas_de_la_fila(f, esperado: int, anterior: str, disponibles: dict) -> list[dict]:
    """Lo que falla en una fila: sin encadenar, hueco, enlace con la anterior, clave o huella."""
    if f.seq is None:
        return [{"id": f.id, "seq": None, "reason": "unchained"}]
    salida = []
    if f.seq != esperado:
        salida.append({"id": f.id, "seq": f.seq, "reason": "seq_gap", "expected_seq": esperado})
    elif f.prev_hash != anterior:
        salida.append({"id": f.id, "seq": f.seq, "reason": "prev_mismatch"})
    clave = disponibles.get(f.chain_key_id or "")
    if clave is None:
        salida.append({"id": f.id, "seq": f.seq, "reason": "unknown_key"})
    elif not hmac.compare_digest(huella(clave, _fila_de(f), f.seq, f.prev_hash or ""), f.entry_hash or ""):
        salida.append({"id": f.id, "seq": f.seq, "reason": "hash_mismatch"})
    return salida


def verificar(db, org, cabeza_esperada: Optional[dict] = None, ultimas: Optional[deque] = None,
              desde: Optional[dict] = None) -> dict:
    """Recorre TODA la cadena de la empresa y dice cuántas filas miró y dónde se rompe.

    `cabeza_esperada` ({seq, entry_hash}, de una exportación anterior) comprueba
    además que esa fila sigue ahí, que es lo que delata un borrado del final.
    `ultimas` (una `deque` con `maxlen`): se queda con las últimas filas de la misma pasada (la exportación).
    `desde` ({seq, entry_hash}, PENDIENTE 71): punto de control ya verificado entero; solo se recorre el tramo
    posterior, enlazándolo con esa huella, y antes se comprueba que la fila del punto sigue ahí y casa
    (`checkpoint_missing` / `checkpoint_mismatch`). `rows_checked` cuenta solo las filas recorridas ahora.
    """
    disponibles = claves()
    recorridas, esperado, anterior = 0, 1, CERO
    roturas: list[dict] = []
    desde_seq = int(desde["seq"]) if desde and desde.get("seq") else 0
    if desde_seq:
        rotura = _comprobar_punto_de_partida(db, org, desde, disponibles)
        if rotura:
            roturas.append(rotura)
        esperado, anterior = desde_seq + 1, desde.get("entry_hash") or CERO
    for f in _filas(db, org, desde_seq):
        recorridas += 1
        if ultimas is not None:
            ultimas.append(f)
        roturas.extend(_roturas_de_la_fila(f, esperado, anterior, disponibles))
        if f.seq is not None:
            esperado, anterior = f.seq + 1, f.entry_hash
    cabeza = {"seq": esperado - 1, "entry_hash": anterior if esperado > 1 else None}
    resultado = {"organization_id": org, "rows_checked": recorridas, "ok": not roturas,
                 "breaks": roturas[:100], "breaks_total": len(roturas), "head": cabeza,
                 "checked_at": timeutil.utcnow_aware().isoformat()}
    if cabeza_esperada:
        s, h = int(cabeza_esperada.get("seq") or 0), cabeza_esperada.get("entry_hash")
        sigue = _fila_en(db, org, s)
        resultado["expected_head"] = {"seq": s, "found": bool(sigue and sigue.entry_hash == h)}
        if not resultado["expected_head"]["found"]:
            resultado["ok"] = False
    return resultado


def _fila_en(db, org, seq):
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.models.enterprise import AuditLog
    with sin_filtro_de_tenant(db):
        return db.query(AuditLog).filter(
            AuditLog.organization_id == org if org else AuditLog.organization_id.is_(None),
            AuditLog.seq == seq).first()


# ── Exportar firmado ──────────────────────────────────────────────────────────

def _canon(doc: dict) -> bytes:
    return json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode()


#: API pública de la forma canónica (auditoría 22-11-2026, baja).
canonico = _canon


def exportar(db, org, limite: int) -> dict:
    """La cadena entera (hasta `limite` filas, las últimas) con su verificación, firmada."""
    # PENDIENTE 60 (caso 10): una sola pasada; antes se recorría la cadena dos veces y se guardaba entera.
    ultimas: deque = deque(maxlen=max(1, int(limite)))
    verificacion = verificar(db, org, ultimas=ultimas)
    recortada = verificacion["rows_checked"] > limite
    filas = list(ultimas)
    doc = {
        "format": "contecflow-audit-chain/v1",
        "organization_id": org,
        "generated_at": timeutil.utcnow_aware().isoformat(),
        "verification": verificacion,
        "head": verificacion["head"],
        "truncated": recortada,
        "entries": [{"id": f.id, "seq": f.seq, "prev_hash": f.prev_hash, "entry_hash": f.entry_hash,
                     "chain_key_id": f.chain_key_id, "user_id": f.user_id,
                     **{c: (_instante(v) if c == "created_at" else v) for c, v in _fila_de(f).items()}}
                    for f in filas],
        "public_key_pem": clave_publica_pem(),
        "signature_alg": "Ed25519 over the canonical JSON of this document without «signature»",
    }
    doc["signature"] = base64.b64encode(_clave_de_firma().sign(_canon(doc))).decode()
    return doc


def comprobar_firma(doc: dict) -> bool:
    """Lo mismo que haría el auditor con la clave pública del documento."""
    # import tardío: cryptography.exceptions no se carga al arrancar
    from cryptography.exceptions import InvalidSignature
    # import tardío: cryptography.hazmat.primitives.serialization no se carga al arrancar
    from cryptography.hazmat.primitives.serialization import load_pem_public_key
    resto = {k: v for k, v in doc.items() if k != "signature"}
    try:
        load_pem_public_key(doc["public_key_pem"].encode()).verify(base64.b64decode(doc["signature"]), _canon(resto))
        return True
    except (InvalidSignature, KeyError, ValueError):
        return False


# ── Rellenar las filas que ya existían (migración 137) ─────────────────────────

def encadenar_existentes(conexion) -> int:
    """Encadena, por empresa y en orden de creación, las filas sin `seq`. Devuelve cuántas."""
    clave_id, clave = next(iter(claves().items()))
    orgs = [o for (o,) in conexion.execute(text(
        "SELECT DISTINCT organization_id FROM audit_logs WHERE seq IS NULL"))]
    total = 0
    for org in orgs:
        seq, anterior = 0, CERO
        ultima = conexion.execute(text(_SQL_CABEZA), {"org": org}).first()
        if ultima:
            seq, anterior = int(ultima[0]), ultima[1]
        filas = conexion.execute(text(_SQL_SIN_ENCADENAR), {"org": org}).mappings().all()
        for f in filas:
            seq += 1
            creado = f["created_at"] or timeutil.utcnow_aware()
            h = huella(clave, {**dict(f), "created_at": creado}, seq, anterior)
            conexion.execute(text(
                "UPDATE audit_logs SET seq = :s, prev_hash = :p, entry_hash = :h, chain_key_id = :k, "
                "created_at = :c WHERE id = :id"),
                {"s": seq, "p": anterior, "h": h, "k": clave_id, "c": creado, "id": f["id"]})
            anterior = h
            total += 1
    return total
