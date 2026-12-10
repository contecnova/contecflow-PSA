"""Indexado de una fuente: extraer → trocear → vectores → reemplazo atómico (docs/DOCUMENTOS.md §16).

- **Incremental**: si la versión, la huella (del fichero, SHA-256 de F1) y la firma de vectores no
  han cambiado, no se vuelve a extraer (`sin_cambios`).
- **Atómico**: los fragmentos viejos de la fuente se borran y se escriben los nuevos en la misma
  transacción (quien llama confirma). Lo que esté bajo **bloqueo legal**
  (`conocimiento_fragmentos` por id, fuente o versión) no se borra: se marca `retirado_en` y deja
  de salir en la búsqueda, pero se conserva.
- **Estado** por fuente en `conocimiento_indexados` (y en la fuente: `documents.estado_indice`):
  `indexado`, `sin_texto`, `pendiente` (se reintenta) o `fallido` (tras
  `CONOCIMIENTO_REINTENTOS_MAX` intentos; visible en la salud del índice).
- **PENDIENTE 50 (09-12-2026)**: antes de trocear, datos personales (`datos_personales.py`: contar y, si se pide,
  enmascarar) y visión de las imágenes y fotogramas (`vision.py`: descripción y vector de imagen); lo que lleva datos
  personales sin enmascarar se trata con la clasificación del ajuste en las llamadas de IA (D6). Lo hecho queda en
  `conocimiento_indexados.analisis`.
- **En cola**: `indexar_en_fondo` y `reindexar_empresa` están en `FUNCIONES_ENCOLABLES`
  (`app/core/segundo_plano.py`), con ids y la empresa del contexto. La tarea periódica
  `conocimiento-reintentar` recoge lo pendiente y lo fallido (`reintentar`).
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Optional

from app.services.conocimiento import ajustes, fuentes, vectores, vectores_pg
from app.services.conocimiento.trocear import huella, trocear

logger = logging.getLogger(__name__)

#: F5: `en_espera` = vídeo o audio esperando su transcripción (`medios.py`); no cuenta como intento.
ESTADOS = ("pendiente", "indexado", "sin_texto", "fallido", "en_espera")
#: Aviso de la extracción de un medio aún sin transcribir (definido en `extraer`, sin ciclo con `fuentes`).
from app.services.conocimiento.extraer import TRANSCRIPCION_PENDIENTE  # noqa: E402


def _ahora():
    return datetime.now(timezone.utc)


def _estado(db, org, fuente, fuente_id):
    from app.models.conocimiento import ConocimientoIndexado
    fila = db.query(ConocimientoIndexado).filter(
        ConocimientoIndexado.organization_id == org, ConocimientoIndexado.fuente == fuente,
        ConocimientoIndexado.fuente_id == fuente_id).first()
    if fila is None:
        fila = ConocimientoIndexado(organization_id=org, fuente=fuente, fuente_id=fuente_id, estado="pendiente",
                                    intentos=0, fragmentos=0)
        db.add(fila)
    return fila


def _quitar_fragmentos(db, org, fuente, fuente_id) -> tuple[int, int]:
    """Borra los fragmentos vigentes de la fuente; los bloqueados se retiran. `(borrados, retenidos)`."""
    from app.db.bloqueo_legal import _bloqueo_de, bloqueos_activos
    from app.models.conocimiento import ConocimientoFragmento as F
    viejos = db.query(F).filter(F.organization_id == org, F.fuente == fuente, F.fuente_id == fuente_id,
                                F.retirado_en.is_(None)).all()
    bloqueos = bloqueos_activos(db, org) if viejos else []
    borrados = retenidos = 0
    for f in viejos:
        if bloqueos and _bloqueo_de("conocimiento_fragmentos", f, bloqueos):
            f.retirado_en = _ahora()
            retenidos += 1
        else:
            db.delete(f)
            borrados += 1
    return borrados, retenidos


def retirar(db, org, fuente: str, fuente_id: str) -> dict:
    """Saca la fuente del índice (purgada o sin versiones). No confirma."""
    from app.models.conocimiento import ConocimientoIndexado
    borrados, retenidos = _quitar_fragmentos(db, org, fuente, fuente_id)
    db.query(ConocimientoIndexado).filter(
        ConocimientoIndexado.organization_id == org, ConocimientoIndexado.fuente == fuente,
        ConocimientoIndexado.fuente_id == fuente_id).delete(synchronize_session=False)
    return {"estado": "retirado", "borrados": borrados, "retenidos": retenidos}


def _fallo(db, org, adaptador, est, fuente_id, motivo: str, maximo: int) -> dict:
    est.estado = "fallido" if est.intentos >= maximo else "pendiente"
    est.error = (motivo or "")[:500]
    adaptador.al_indexar(db, org, fuente_id, est.estado)
    return {"estado": est.estado, "error": est.error, "intentos": est.intentos}


def indexar(db, org: str, fuente: str, fuente_id: str, *, forzar: bool = False) -> dict:
    """Indexa (o pone al día) una fuente. No confirma: quien llama decide."""
    from app.models.conocimiento import ConocimientoFragmento
    adaptador = fuentes.de(fuente)
    origen = adaptador.cargar(db, org, fuente_id)
    if origen is fuentes.EN_PAPELERA:
        return {"estado": "papelera"}
    if origen is None:
        return retirar(db, org, fuente, fuente_id)

    est = _estado(db, org, fuente, fuente_id)
    firma_actual = vectores.firma(db, org)
    if (not forzar and est.estado == "indexado" and est.version_id == origen.version_id and origen.huella
            and est.huella == origen.huella and est.modelo_vector == firma_actual):
        adaptador.al_indexar(db, org, fuente_id, "indexado")
        return {"estado": "sin_cambios", "fragmentos": est.fragmentos}

    aj = ajustes.de_indice(db, org)
    est.intentos = (est.intentos or 0) + 1
    try:
        extraccion = origen.extraer()
    except Exception as exc:  # noqa: BLE001  almacén caído, fichero perdido…: se reintenta
        logger.warning("conocimiento: no se pudo leer %s %s", fuente, fuente_id, exc_info=True)
        return _fallo(db, org, adaptador, est, fuente_id, f"{type(exc).__name__}: {exc}", aj.reintentos_max)

    if extraccion.aviso == TRANSCRIPCION_PENDIENTE:
        # F5: el medio espera su transcripción; no es un fallo ni se tocan sus fragmentos (si los hay,
        # son de la versión anterior y siguen valiendo hasta que llegue la nueva).
        est.intentos = 0
        est.estado, est.error = "en_espera", TRANSCRIPCION_PENDIENTE
        adaptador.al_indexar(db, org, fuente_id, TRANSCRIPCION_PENDIENTE)
        return {"estado": "en_espera", "motivo": TRANSCRIPCION_PENDIENTE}

    # PENDIENTE 50: datos personales ANTES de indexar (contar y, si se pide, enmascarar), visión y vectores de
    # imagen (lo confidencial, y lo que lleva datos personales sin enmascarar, solo a IA local: D6).
    from app.services.conocimiento import datos_personales, vision
    from app.services.conocimiento import idioma as _idioma
    conteo = datos_personales.revisar(db, org, extraccion.bloques)
    envio = datos_personales.clasificacion_de_envio(db, org, origen.clasificacion, conteo)
    analisis = (vision.analizar(db, org, extraccion.imagenes, envio, _idioma.de_la_empresa(db, org), origen.titulo)
                if extraccion.imagenes else vision.Analisis())
    conteo = datos_personales.revisar(db, org, [*analisis.bloques, *analisis.imagenes], conteo)
    envio = datos_personales.clasificacion_de_envio(db, org, origen.clasificacion, conteo)
    bloques = extraccion.bloques + analisis.bloques
    if analisis.bloques and any(b.segundo_ini is not None for b in bloques):
        bloques.sort(key=lambda b: b.segundo_ini if b.segundo_ini is not None else 0.0)   # fotogramas en su segundo

    trozos, truncado = trocear(bloques, aj.caracteres, aj.solape, aj.fragmentos_max)
    vectores_, firma_usada = (vectores.codificar([t.texto for t in trozos], db=db, org=org, clasificacion=envio)
                              if trozos else ([], None))

    _quitar_fragmentos(db, org, fuente, fuente_id)
    lengua = _idioma.corto(origen.idioma) or _idioma.detectar(extraccion.texto, _idioma.de_la_empresa(db, org))
    nuevos = []
    for i, t in enumerate(trozos):
        v = vectores_[i] if vectores_ else None
        f = ConocimientoFragmento(
            organization_id=org, fuente=fuente, fuente_id=fuente_id, version_id=origen.version_id,
            version_num=origen.version_num, orden=t.orden, titulo=origen.titulo, texto=t.texto, pagina=t.pagina,
            parrafo=t.parrafo, hoja=t.hoja, segundo_ini=t.segundo_ini, segundo_fin=t.segundo_fin,
            clasificacion=origen.clasificacion, idioma=lengua,
            huella=t.huella, embedding=json.dumps(v) if v else None, modelo_vector=firma_usada if v else None)
        db.add(f)
        nuevos.append((f, v))
    for k, im in enumerate(analisis.imagenes):
        # PENDIENTE 50: un fragmento por imagen con su vector de imagen (firma `imagen:local:…`), citable por página
        # o segundo; su texto es la descripción (o el título), para el texto completo y el extracto de la cita.
        f = ConocimientoFragmento(
            organization_id=org, fuente=fuente, fuente_id=fuente_id, version_id=origen.version_id,
            version_num=origen.version_num, orden=len(trozos) + k, titulo=origen.titulo, texto=im.texto,
            pagina=im.pagina, segundo_ini=im.segundo, segundo_fin=im.segundo, clasificacion=origen.clasificacion,
            idioma=lengua, huella=huella(f"{im.texto}|{im.pagina}|{im.segundo}|{k}"), embedding=json.dumps(im.vector),
            modelo_vector=analisis.firma_imagen)
        db.add(f)
        nuevos.append((f, im.vector))
    db.flush()
    vectores_pg.guardar(db, [(f.id, v) for f, v in nuevos if v])
    cfg = _idioma.configuracion(db, org, lengua)
    if cfg:
        vectores_pg.guardar_texto_por_idioma(db, [(f.id, cfg) for f, _ in nuevos])

    est.version_id = origen.version_id
    est.huella = origen.huella or huella(extraccion.texto)
    est.modelo_vector = firma_usada
    est.fragmentos = len(nuevos)
    est.extractor = extraccion.extractor
    est.indexado_en = _ahora()
    est.intentos = 0
    est.analisis = {**analisis.resumen(), "tablas": extraccion.tablas, "datos_personales": conteo,
                    "datos_personales_modo": datos_personales.modo(db, org)}
    avisos = [a for a in (extraccion.aviso, "fragmentos_truncados" if truncado else None, *analisis.avisos) if a]
    est.error = ", ".join(avisos)[:500] or None
    est.estado = "indexado" if nuevos else "sin_texto"
    adaptador.al_indexar(db, org, fuente_id, est.estado)
    return {"estado": est.estado, "fragmentos": len(nuevos), "vectores": firma_usada, "extractor": extraccion.extractor,
            "avisos": avisos}


def marcar_pendiente(db, org, fuente: str, fuente_id: str) -> None:
    est = _estado(db, org, fuente, fuente_id)
    est.estado = "pendiente"
    fuentes.de(fuente).al_indexar(db, org, fuente_id, "pendiente")


def refrescar_clasificacion(db, org, fuente: str, ids: list[str]) -> int:
    """Pone al día la copia de la clasificación de los fragmentos (la efectiva se calcula al usar).

    Si sube por encima del tope de la IA externa y los vectores eran de un proveedor externo, la
    fuente se reindexa (D6: el siguiente vector, local o ninguno).
    """
    from app.models.conocimiento import ConocimientoFragmento as F
    adaptador = fuentes.de(fuente)
    n = 0
    for fuente_id in ids:
        origen = adaptador.cargar(db, org, fuente_id)
        if not isinstance(origen, fuentes.Origen):
            continue
        n += db.query(F).filter(F.organization_id == org, F.fuente == fuente, F.fuente_id == fuente_id).update(
            {F.clasificacion: origen.clasificacion}, synchronize_session=False)
        externo = db.query(F.id).filter(F.organization_id == org, F.fuente == fuente, F.fuente_id == fuente_id,
                                        F.modelo_vector.like("ia:%")).first()
        if externo is not None:
            marcar_pendiente(db, org, fuente, fuente_id)
    return n


# ── En segundo plano (worker o en línea sin cola) ────────────────────────────

def indexar_en_fondo(db, fuente: str, fuente_id: str, forzar: bool = False) -> dict:
    """Lo que encola el enganche de F1 (`eventos.py`): una fuente, en la empresa del contexto."""
    org = (getattr(db, "info", None) or {}).get("organization_id")
    if not org:
        return {"estado": "sin_empresa"}
    try:
        r = indexar(db, org, fuente, fuente_id, forzar=forzar)
        db.commit()
        return r
    except Exception:
        db.rollback()
        logger.warning("conocimiento: falló el indexado de %s %s", fuente, fuente_id, exc_info=True)
        try:
            marcar_pendiente(db, org, fuente, fuente_id)
            db.commit()
        except Exception:  # noqa: BLE001
            logger.warning("indexar_en_fondo: excepcion ignorada", exc_info=True)
            db.rollback()
        raise


def reintentar(db, org: str) -> dict:
    """Pendientes (primera vez o marcados) y fallidos con intentos por debajo del tope, por lotes."""
    from app.models.conocimiento import ConocimientoIndexado as E
    aj = ajustes.de_indice(db, org)
    hechos = {"indexados": 0, "sin_texto": 0, "fallidos": 0, "retirados": 0, "sin_cambios": 0}
    trabajo: list[tuple[str, str]] = []
    for fuente, adaptador in fuentes.adaptadores().items():
        trabajo += [(fuente, i) for i in adaptador.pendientes(db, org, aj.lote)]
    trabajo += [(f, i) for f, i in db.query(E.fuente, E.fuente_id).filter(
        E.organization_id == org, E.estado == "pendiente", E.intentos < aj.reintentos_max).limit(aj.lote)]
    vistos = set()
    for fuente, fuente_id in trabajo[: aj.lote]:
        if (fuente, fuente_id) in vistos:
            continue
        vistos.add((fuente, fuente_id))
        try:
            r = indexar(db, org, fuente, fuente_id)
            db.commit()
        except Exception:  # noqa: BLE001  uno roto no frena el resto
            db.rollback()
            logger.warning("conocimiento: reintento fallido de %s %s", fuente, fuente_id, exc_info=True)
            hechos["fallidos"] += 1
            continue
        clave = {"indexado": "indexados", "sin_texto": "sin_texto", "retirado": "retirados",
                 "sin_cambios": "sin_cambios"}.get(r.get("estado"), "fallidos")
        hechos[clave] += 1
    return hechos


def reindexar_empresa(db, forzar: bool = True) -> dict:
    """Todo de la empresa del contexto a «pendiente» (y forzado si cambia el modelo); lo hace `reintentar`."""
    org = (getattr(db, "info", None) or {}).get("organization_id")
    if not org:
        return {"estado": "sin_empresa"}
    n = 0
    for fuente, adaptador in fuentes.adaptadores().items():
        for fuente_id in adaptador.todos(db, org):
            est = _estado(db, org, fuente, fuente_id)
            est.estado, est.intentos = "pendiente", 0
            if forzar:
                est.huella = None
            adaptador.al_indexar(db, org, fuente_id, "pendiente")
            n += 1
    db.commit()
    # El primer lote ya; el resto, la tarea periódica `conocimiento-reintentar`.
    return {"pendientes": n, "primer_lote": reintentar(db, org)}



def estado_de(db, org: str, fuente: str, fuente_id: str) -> Optional[dict]:
    from app.models.conocimiento import ConocimientoIndexado as E
    e = db.query(E).filter(E.organization_id == org, E.fuente == fuente, E.fuente_id == fuente_id).first()
    if e is None:
        return None
    return {"estado": e.estado, "fragmentos": e.fragmentos, "intentos": e.intentos, "error": e.error,
            "extractor": e.extractor, "vectores": e.modelo_vector, "version_id": e.version_id,
            "indexado_en": e.indexado_en.isoformat() if e.indexado_en else None,
            # PENDIENTE 50: imágenes analizadas, tablas y datos personales detectados (por tipo, nunca los valores).
            "analisis": e.analisis or {}}


# ── Peticiones de reindexado desde la API (01-12-2026) ─────────────────────────
# La transacción la cierra el servicio, no el endpoint (`tests/test_sin_commits_en_la_api.py`): se
# confirma lo apuntado (pendiente + auditoría) ANTES de encolar, para que el trabajo de fondo lo vea.

def pedir_reindexar_documento(db, usuario, doc):
    """Marca el documento pendiente, lo audita, confirma y encola su indexado. Devuelve lo de `encolar`."""
    from app.core.segundo_plano import encolar
    from app.services.conocimiento.fuentes import documento
    from app.services.documentos.comun import auditar
    marcar_pendiente(db, doc.organization_id, documento.FUENTE, doc.id)
    auditar(db, usuario, "CONOCIMIENTO_REINDEXAR", "documents", doc.id, doc.title)
    db.commit()
    return encolar(indexar_en_fondo, documento.FUENTE, doc.id, forzar=True, _sesion=db)


def pedir_reindexar_empresa(db, usuario, org: str, forzar: bool = True):
    """Audita la petición, confirma y encola el reindexado de toda la empresa. Devuelve lo de `encolar`."""
    from app.core.segundo_plano import encolar
    from app.services.documentos.comun import auditar
    auditar(db, usuario, "CONOCIMIENTO_REINDEXAR", "conocimiento", org, None, metadatos={"forzar": bool(forzar)})
    db.commit()
    return encolar(reindexar_empresa, forzar=bool(forzar), _sesion=db)
