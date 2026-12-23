"""Auditorías en campo: ámbitos y su QR (09-12-2026, PENDIENTE 37; docs/AUDITORIAS.md §17.1).

Medido antes: el árbol `aud_ambitos` (con `codigo_qr` único por empresa desde la 225) solo se creaba desde los tests
(`datos.crear_ambito` no tenía ruta ni pantalla) y `codigo_qr` no lo rellenaba nadie, así que el paquete del móvil
llevaba siempre `codigo_qr: null`. Aquí está lo que faltaba para «leer el QR del ámbito con la cámara»:

- **Gestionar los ámbitos** (`auditorias.administrar`): alta (con su QR), cambios (nombre, código, nivel,
  responsable, activo) y **nuevo QR** (el anterior deja de valer: la etiqueta impresa se cambia). Cada cambio, a la
  auditoría encadenada (el código del QR nunca: solo su huella).
- **La etiqueta** (`imagen_qr`, `auditorias.ver`): SVG con la dirección `<FRONTEND_URL>/auditorias/qr/<código>`, que
  abre la aplicación al leerla con la cámara del móvil (con sesión; sin ella, la del inicio de sesión).
- **Leer un QR** (`por_qr`): el ámbito y las auditorías suyas que esta persona puede hacer ahora (las de la bandeja).
- **Comprobar el sitio** (`comprobar`): al empezar o enviar una auditoría, el código leído se compara con el del
  ámbito de la auditoría; se guarda cuándo y si coincide (`ambito_qr_en`, `ambito_qr_coincide`, migración 274) y va a
  la auditoría encadenada con el START o el SUBMIT. Lo decide el servidor (el dispositivo solo manda lo leído).

Multitenant: todo por la empresa del usuario (ámbito de otra empresa o código de otra empresa = 404).
"""
from __future__ import annotations

import hashlib
import secrets
from typing import Optional
from urllib.parse import unquote, urlparse

from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.db.buscar_texto import empieza_por
from app.models.auditorias import NIVELES_DE_AMBITO, AudAmbito, AudAuditoria
from app.services.auditorias.comun import auditar, nombre_de, org_de, propio, usuario_de_la_empresa
from app.services.auditorias.datos import crear_ambito
from app.services.auditorias.nucleo import ahora, fecha_hora, iso
from app.core.constantes import MAX_EXPORTACION_POR_PETICION
from app.core.paginacion import avisar_si_tope

#: Ruta de la pantalla que abre el QR (la etiqueta lleva la dirección completa).
RUTA_QR = "/auditorias/qr/"
#: Bytes aleatorios del código del QR (24 caracteres en base64 url; cabe en `codigo_qr` String(64)).
BYTES_DEL_QR = 18
#: Campos que se pueden cambiar de un ámbito (el padre mueve la ruta materializada de todo el subárbol: `_mover`).
CAMPOS_EDITABLES = ("nombre", "codigo", "nivel", "responsable_id", "activo", "padre_id")


def _nuevo_codigo(db: Session, org: str) -> str:
    while True:
        codigo = secrets.token_urlsafe(BYTES_DEL_QR)
        if db.query(AudAmbito.id).filter(AudAmbito.organization_id == org, AudAmbito.codigo_qr == codigo).first() is None:
            return codigo


def _huella(codigo: Optional[str]) -> Optional[str]:
    return hashlib.sha256(codigo.encode()).hexdigest()[:16] if codigo else None


def ser(db: Session, a: AudAmbito, padres: Optional[dict] = None) -> dict:
    """Lo que ve la pantalla: código y nombre (nunca el código del QR, que es la llave de la etiqueta)."""
    padre = (padres or {}).get(a.padre_id) if padres is not None else (db.get(AudAmbito, a.padre_id) if a.padre_id else None)
    return {"id": a.id, "padre_id": a.padre_id, "padre": padre.nombre if padre else None, "codigo": a.codigo,
            "nombre": a.nombre, "nivel": a.nivel, "profundidad": a.profundidad, "responsable_id": a.responsable_id,
            "responsable": nombre_de(db, a.responsable_id), "objeto_tipo": a.objeto_tipo, "activo": bool(a.activo),
            "tiene_qr": bool(a.codigo_qr)}


def listar(db: Session, usuario, *, todos: bool = False) -> list[dict]:
    org = org_de(usuario)
    q = db.query(AudAmbito).filter(AudAmbito.organization_id == org)
    if not todos:
        q = q.filter(AudAmbito.activo.is_(True))
    filas = avisar_si_tope(q.order_by(AudAmbito.ruta).limit(MAX_EXPORTACION_POR_PETICION).all(), MAX_EXPORTACION_POR_PETICION, "ambitos.filas")
    padres = {a.id: a for a in filas}
    return [ser(db, a, padres) for a in filas]


def _codigo_libre(db: Session, org: str, codigo: Optional[str], propio_id: Optional[str] = None) -> Optional[str]:
    codigo = (codigo or "").strip()[:60] or None
    if codigo:
        otro = db.query(AudAmbito.id).filter(AudAmbito.organization_id == org, AudAmbito.codigo == codigo).first()
        if otro is not None and otro[0] != propio_id:
            raise error(409, "aud_ambito_codigo_repetido", valor=codigo)
    return codigo


def crear(db: Session, usuario, datos: dict) -> dict:
    """Alta de un nodo del árbol con su QR (D4: puede apuntar a una entidad existente)."""
    org = org_de(usuario)
    datos = dict(datos)
    datos["codigo"] = _codigo_libre(db, org, datos.get("codigo"))
    if datos.get("responsable_id"):
        datos["responsable_id"] = usuario_de_la_empresa(db, org, datos["responsable_id"], "responsable_id")
    a = crear_ambito(db, usuario, datos)
    a.codigo_qr = _nuevo_codigo(db, org)
    db.flush()
    auditar(db, usuario, "UPDATE", "ambito_qr", a.id, a.nombre, despues={"qr": _huella(a.codigo_qr)})
    db.commit()
    return ser(db, a)


def _mover(db: Session, usuario, a: AudAmbito, padre_id: Optional[str]) -> None:
    """Cuelga el ámbito de otro (o de la raíz) y recoloca todo lo que cuelga de él; nunca de sí mismo ni de un descendiente."""
    if (padre_id or None) == a.padre_id:
        return
    padre = propio(db, AudAmbito, padre_id, usuario, "ambito") if padre_id else None
    if padre is not None and padre.ruta.startswith(a.ruta):
        raise error(422, "aud_campo_no_valido", campo="padre_id")
    vieja, nueva = a.ruta, f"{padre.ruta if padre else '/'}{a.id}/"
    salto = (padre.profundidad + 1 if padre else 0) - a.profundidad
    for hijo in db.query(AudAmbito).filter(AudAmbito.organization_id == a.organization_id, empieza_por(AudAmbito.ruta, vieja)):
        hijo.ruta = nueva + hijo.ruta[len(vieja):]
        hijo.profundidad += salto
    a.padre_id = padre.id if padre else None


def editar(db: Session, usuario, ambito_id: str, datos: dict) -> dict:
    a = propio(db, AudAmbito, ambito_id, usuario, "ambito")
    antes = {k: getattr(a, k) for k in CAMPOS_EDITABLES}
    if "nombre" in datos:
        nombre = (datos["nombre"] or "").strip()
        if not nombre:
            raise error(422, "aud_campo_no_valido", campo="nombre")
        a.nombre = nombre[:200]
    if "codigo" in datos:
        a.codigo = _codigo_libre(db, a.organization_id, datos["codigo"], a.id)
    if "nivel" in datos:
        if datos["nivel"] not in NIVELES_DE_AMBITO:
            raise error(422, "aud_campo_no_valido", campo="nivel")
        a.nivel = datos["nivel"]
    if "responsable_id" in datos:
        a.responsable_id = usuario_de_la_empresa(db, a.organization_id, datos["responsable_id"], "responsable_id")
    if "activo" in datos and datos["activo"] is not None:
        a.activo = bool(datos["activo"])
    if "padre_id" in datos:
        _mover(db, usuario, a, datos["padre_id"])
    despues = {k: getattr(a, k) for k in CAMPOS_EDITABLES}
    if despues != antes:
        auditar(db, usuario, "UPDATE", "ambito", a.id, a.nombre, antes=antes, despues=despues)
    db.commit()
    return ser(db, a)


def nuevo_qr(db: Session, usuario, ambito_id: str) -> dict:
    """Cambia el código del QR: la etiqueta anterior deja de valer (perdida, copiada o mal puesta)."""
    a = propio(db, AudAmbito, ambito_id, usuario, "ambito")
    antes = _huella(a.codigo_qr)
    a.codigo_qr = _nuevo_codigo(db, a.organization_id)
    auditar(db, usuario, "UPDATE", "ambito_qr", a.id, a.nombre, antes={"qr": antes}, despues={"qr": _huella(a.codigo_qr)})
    db.commit()
    return ser(db, a)


def direccion_del_qr(codigo: str) -> str:
    from app.core.config import settings
    return f"{(getattr(settings, 'FRONTEND_URL', '') or '').rstrip('/')}{RUTA_QR}{codigo}"


def imagen_qr(db: Session, usuario, ambito_id: str) -> tuple[bytes, str, str]:
    """La etiqueta del ámbito en SVG (se imprime desde el navegador). Sin QR, 409."""
    a = propio(db, AudAmbito, ambito_id, usuario, "ambito")
    if not a.codigo_qr:
        raise error(409, "aud_ambito_sin_qr")
    try:
        import qrcode
        from qrcode.image.svg import SvgPathImage
    except ImportError as exc:  # pragma: no cover - dependencia de requirements.txt (también la usa el MFA)
        raise error(500, "dependencia_no_instalada", paquete="qrcode") from exc
    import io
    salida = io.BytesIO()
    qrcode.make(direccion_del_qr(a.codigo_qr), image_factory=SvgPathImage, box_size=12, border=2).save(salida)
    nombre = f"qr-{(a.codigo or a.nombre)[:40]}.svg".replace(" ", "_")
    return salida.getvalue(), "image/svg+xml", nombre


def leer_codigo(valor) -> Optional[str]:
    """El código de lo leído: la dirección de la etiqueta (`…/auditorias/qr/<código>`) o el código suelto."""
    if not isinstance(valor, str):
        return None
    valor = valor.strip()[:500]
    if not valor:
        return None
    if "://" in valor:
        ruta = unquote(urlparse(valor).path or "")
        if RUTA_QR not in ruta:
            return None
        valor = ruta.split(RUTA_QR, 1)[1]
    valor = valor.strip("/").split("/")[0].split("?")[0]
    return valor[:64] or None


def por_qr(db: Session, usuario, leido: str) -> dict:
    """El ámbito de un QR leído y las auditorías suyas que esta persona tiene por hacer (bandeja). 404 si el código
    no es de ningún ámbito activo de su empresa (no se distingue de «de otra empresa»)."""
    from app.services.auditorias.sin_conexion import _puede_ejecutar
    from app.services.auditorias.ejecucion import PLANIFICACION, resumen
    org = org_de(usuario)
    codigo = leer_codigo(leido)
    a = db.query(AudAmbito).filter(AudAmbito.organization_id == org, AudAmbito.codigo_qr == codigo,
                                   AudAmbito.activo.is_(True)).first() if codigo else None
    if a is None:
        raise error(404, "no_encontrado", que="aud_ambito")
    q = (db.query(AudAuditoria)
         .filter(AudAuditoria.organization_id == org, AudAuditoria.ambito_id == a.id,
                 AudAuditoria.estado.in_(PLANIFICACION + ("en_curso",)))
         .order_by(AudAuditoria.fecha_prevista.is_(None), AudAuditoria.fecha_prevista, AudAuditoria.codigo))
    auditorias = [resumen(db, x) for x in q.limit(200) if _puede_ejecutar(db, usuario, x)]
    auditar(db, usuario, "VIEW", "ambito_qr", a.id, a.nombre, meta={"auditorias": len(auditorias)})
    db.commit()
    return {"ambito": ser(db, a), "auditorias": auditorias}


def comprobar(db: Session, a: AudAuditoria, dato) -> Optional[dict]:
    """Compara lo leído en el sitio con el QR del ámbito de la auditoría y lo guarda en ella (sin confirmar: va en la
    misma transacción que empezar o enviar). None si no se leyó nada o la auditoría no tiene ámbito con QR."""
    if not isinstance(dato, dict) or not dato.get("codigo"):
        return None
    amb = db.get(AudAmbito, a.ambito_id) if a.ambito_id else None
    if amb is None or amb.organization_id != a.organization_id or not amb.codigo_qr:
        return None
    leido_en = fecha_hora(dato.get("leido_en"), "leido_en") or ahora()
    coincide = secrets.compare_digest(leer_codigo(dato["codigo"]) or "", amb.codigo_qr)
    a.ambito_qr_en, a.ambito_qr_coincide = leido_en, coincide
    return {"ambito_qr": "coincide" if coincide else "no_coincide", "ambito_qr_en": iso(leido_en)}
