"""Auditorías F2: informe PDF de una auditoría (docs/AUDITORIAS.md §11.6).

Con el **exportador único** (`analitica/salida/exportar.exportar`, el PDF tabular común) y la **marca de la
empresa** (`_pdf_marca.marca_de_organizacion`): no hay un generador de PDF propio. El informe sale en el idioma
pedido (o el de quien lo descarga) con los textos de `textos_de_salida` (`aud.pdf.*`):

- cabecera: código, título y tipo; filtros: ámbito, auditor, auditado, fechas, estado, versión del formulario y
  su huella, firmas;
- resumen: nota, semáforo, conclusión, respuestas, hallazgos y acciones abiertas, y la huella SHA-256 de las
  respuestas (la misma que se guarda en la auditoría encadenada al enviar);
- una fila por pregunta visible: sección, pregunta, respuesta, puntos, resultado, comentario, evidencias y
  hallazgo.

La descarga queda en la auditoría encadenada (`exportar.auditoria`, sin datos de las respuestas).
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.descargas import Descarga
from app.models.auditorias import AudAccion, AudAuditoria, AudHallazgo
from app.models.formularios import FrmVersion
from app.services.auditorias.comun import nombre_de, org_de, texto
from app.services.auditorias.ejecucion import _evaluar, definicion, opciones_de, respuestas_de
from app.services.auditorias.nucleo import iso, tipo_de, visible


def _t(clave: str, idioma: str, **p) -> str:
    from app.services.textos_de_salida import texto as tx
    return tx(f"aud.pdf.{clave}", idioma, **p)


def _valor(p: dict, r: Optional[dict], idioma: str) -> str:
    if not r:
        return "—"
    if r.get("na"):
        return _t("na", idioma)
    v = r.get("valor")
    if v is None or v == "":
        return "—"
    tipo = p.get("tipo")
    if tipo in ("ok_nok_na", "si_no_na") and isinstance(v, str):
        return _t(f"resp_{v}", idioma)
    if tipo in ("opcion_unica", "opcion_multiple"):
        opciones = {o.get("clave"): texto(o.get("textos"), idioma) for o in p.get("opciones") or []
                    if isinstance(o, dict)}
        lista = v if isinstance(v, list) else [v]
        return ", ".join(opciones.get(x) or str(x) for x in lista)
    if tipo == "muestreo" and isinstance(v, list):
        return " ".join(_t(f"resp_{m}", idioma) if m in ("ok", "nok", "na") else "—" for m in v)
    if tipo in ("foto", "adjunto", "firma"):
        return _t("adjunto", idioma)
    if tipo == "ubicacion":
        return _t("ubicacion", idioma)
    if tipo == "numero" and p.get("unidad"):
        return f"{v} {p['unidad']}"
    return str(v)[:500]


def informe(db: Session, usuario, auditoria_id: str, idioma: Optional[str] = None) -> Descarga:
    from app.services._pdf_marca import marca_de_organizacion
    from app.services.analitica.salida.exportar import auditar_exportacion, exportar
    from app.services.formato_regional import idioma_de_salida
    a = visible(db, usuario, db.get(AudAuditoria, auditoria_id) if auditoria_id else None)
    org = org_de(usuario)
    idioma = idioma_de_salida(db, user_id=usuario.id, org_id=org, preferido=idioma)
    defi = definicion(db, a)
    respuestas, filas = respuestas_de(db, a)
    ev = _evaluar(defi, respuestas, opciones_de(db, a))
    hallazgos = db.query(AudHallazgo).filter(AudHallazgo.organization_id == org, AudHallazgo.auditoria_id == a.id) \
        .order_by(AudHallazgo.codigo).all()
    por_respuesta = {h.respuesta_id: h for h in hallazgos if h.respuesta_id}
    acciones_abiertas = db.query(AudAccion).filter(
        AudAccion.organization_id == org, AudAccion.hallazgo_id.in_([h.id for h in hallazgos] or [""]),
        AudAccion.estado.in_(("abierta", "en_curso", "hecha", "no_eficaz"))).count()
    evidencias: dict[str, int] = {k: r.get("evidencias", 0) for k, r in respuestas.items()}

    cabecera = [_t(c, idioma) for c in ("col_seccion", "col_pregunta", "col_respuesta", "col_puntos",
                                         "col_resultado", "col_comentario", "col_evidencias", "col_hallazgo")]
    lineas: list[list[Any]] = []
    for s in defi["secciones"]:
        if not ev["secciones"].get(s.get("clave"), {}).get("visible", True):
            continue
        titulo_s = texto(s.get("titulos"), idioma) or s.get("clave")
        for p in s.get("preguntas") or []:
            e = ev["preguntas"].get(p["clave"]) or {}
            if not e.get("visible") or p.get("tipo") == "instruccion":
                continue
            r = respuestas.get(p["clave"])
            fila = filas.get(p["clave"])
            h = por_respuesta.get(fila.id) if fila is not None else None
            puntos = "" if e.get("puntos") is None else f"{e['puntos']:g}/{e['puntos_max']:g}"
            resultado = _t("na", idioma) if e.get("na") else (_t("falla", idioma) if e.get("falla") else
                                                               (_t("cumple", idioma) if e.get("respondida") else "—"))
            lineas.append([titulo_s, texto(p.get("textos"), idioma) or p["clave"], _valor(p, r, idioma), puntos,
                           resultado, (r or {}).get("comentario") or "", evidencias.get(p["clave"], 0) or "",
                           f"{h.codigo} · {_t('clasif_' + h.tipo, idioma)}" if h else ""])

    t = tipo_de(db, a)
    v = db.get(FrmVersion, a.version_id) if a.version_id else None
    huella = hashlib.sha256(json.dumps(respuestas, sort_keys=True, ensure_ascii=False, default=str)
                            .encode()).hexdigest()
    si, no = _t("si", idioma), _t("no", idioma)
    filtros = {
        _t("tipo", idioma): texto(t.nombres, idioma) if t else a.tipo,
        _t("estado", idioma): _t(f"estado_{a.estado}", idioma),
        _t("auditor", idioma): nombre_de(db, a.auditor_usuario_id or a.bloqueada_por) or "—",
        _t("auditado", idioma): nombre_de(db, a.auditado_id) or "—",
        _t("fechas", idioma): f"{iso(a.fecha_inicio) or '—'} → {iso(a.fecha_fin) or '—'}",
        _t("version", idioma): f"v{v.numero} · {(v.huella or '')[:12]}" if v else "—",
        _t("firma_auditor", idioma): si if a.firma_auditor_document_id else no,
        _t("firma_auditado", idioma): si if a.firma_auditado_document_id else no,
    }
    if a.ambito_id:
        from app.models.auditorias import AudAmbito
        amb = db.get(AudAmbito, a.ambito_id)
        filtros[_t("ambito", idioma)] = amb.nombre if amb else "—"
    nota = a.nota if a.nota is not None else ev["nota"]
    semaforo = a.semaforo or ev["semaforo"]
    resumen = {
        _t("nota", idioma): "—" if nota is None else f"{nota:g}",
        _t("semaforo", idioma): _t(f"semaforo_{semaforo}", idioma) if semaforo else "—",
        _t("conclusion", idioma): _t(f"conclusion_{a.conclusion}", idioma) if a.conclusion else "—",
        _t("respondidas", idioma): f"{ev['progreso']['respondidas']}/{ev['progreso']['total']}",
        _t("hallazgos", idioma): len(hallazgos),
        _t("acciones_abiertas", idioma): acciones_abiertas,
        _t("huella", idioma): huella[:16],
    }
    marca = marca_de_organizacion(db, org)
    titulo = f"{a.codigo} · {a.titulo or (texto(t.nombres, idioma) if t else a.tipo)}"
    descarga = exportar("pdf", nombre=f"auditoria-{a.codigo}", cabecera=cabecera, filas=lineas, titulo=titulo,
                        subtitulo=_t("subtitulo", idioma), resumen=resumen, filtros=filtros, paleta=marca.paleta,
                        idioma=idioma, marca=marca.nombre)
    auditar_exportacion(db, usuario, "auditoria", "pdf", len(lineas), objeto=a.codigo,
                        extra={"auditoria_id": a.id, "huella_respuestas": huella})
    db.commit()
    return descarga
