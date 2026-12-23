"""Executive Summary del expediente en PDF (reportlab) y PPTX (python-pptx).

Plantilla configurable por fase (`committee.executive_summary`) o por acción
al cerrar (`on_close_actions[].params`):

    true                              → todo por defecto
    {"title": {"es": …},              → título del documento
     "fields": ["coste", …],          → campos del business case (por defecto: todos con valor)
     "opinion_phases": ["cab", …],    → fases cuyos dictámenes se incluyen (por defecto: las de
                                        revisión, aprobación y puerta ya pasadas)
     "include_history": true}         → anexo con el log de transiciones

Los dos ficheros se guardan en el repositorio del expediente con la etiqueta
`executive_summary` (internos: el cliente no los ve) y la acción queda en el log.

30-11-2026 (duplicados, bloque 4): los rótulos, el «Sí/No», las fechas y los números salen en el idioma
del usuario (`formato_regional.idioma_de_salida`: el de la petición si lo trae, si no el del usuario o el de
la empresa), con los textos de `textos_de_salida_demanda.py`. Antes estaban fijos en castellano.
"""
from __future__ import annotations

import io
import json
from typing import Optional

from sqlalchemy.orm import Session

from app.services.demanda import definicion as D
from app.services.demanda.acceso import Actor
from app.services.demanda.motor import datos_de, flujo_de, registrar
from app.services.formato_regional import idioma_en_curso
from app.core.codigos_de_error import error
from app.models.demanda import DemandStepState, DemandTransition
from app.models.user import User
from app.services.demanda.documentos import guardar_generado
from app.services.formato_regional import formatear_fecha, formatear_importe
from app.services.textos_de_salida import TEXTOS, texto
from xml.sax.saxutils import escape


def _plantilla(req, config) -> dict:
    if isinstance(config, dict):
        return config
    f = D.fase(flujo_de(req), req.current_phase_key) or {}
    c = (f.get("committee") or {}).get("executive_summary")
    return c if isinstance(c, dict) else {}


def _t(clave: str, idioma: Optional[str], **datos) -> str:
    return texto(clave, idioma, **datos)


def _t_o_codigo(prefijo: str, codigo, idioma: Optional[str]) -> str:
    """El texto de `prefijo.codigo` si existe; si no, el código tal cual (decisiones propias de un flujo)."""
    return _t(f"{prefijo}.{codigo}", idioma) if f"{prefijo}.{codigo}" in TEXTOS else str(codigo or "")


def _fecha(valor, idioma: Optional[str], con_hora: bool = False) -> str:
    return formatear_fecha(valor, idioma, con_hora=con_hora) if valor else ""


def _formato(valor, idioma: Optional[str] = None) -> str:
    if valor is None or valor == "":
        return "—"
    if isinstance(valor, bool):
        return _t("demanda.resumen.si" if valor else "demanda.resumen.no", idioma)
    if isinstance(valor, float):
        return formatear_importe(valor, "", 2, idioma).strip()
    return str(valor)


def idioma_del_resumen(db: Session, req, actor: Optional[Actor] = None, idioma: Optional[str] = None) -> str:
    """El idioma del resumen: el pedido (cabecera de la petición) o el del usuario que actúa o el de la empresa."""
    # import tardío: los tests sustituyen `idioma_de_salida`
    from app.services.formato_regional import idioma_de_salida
    usuario = actor.id if actor is not None and getattr(actor, "kind", None) == "user" else None
    return idioma_de_salida(db, user_id=usuario, org_id=getattr(req, "organization_id", None), preferido=idioma)


def contenido(db: Session, req, idioma: Optional[str] = None, config=None) -> dict:
    """Los datos del resumen (lo mismo para el PDF y el PPTX)."""
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    defn = flujo_de(req)
    plantilla = _plantilla(req, config)
    datos = datos_de(req)
    claves = plantilla.get("fields") or [c["key"] for c in D.campos(defn) if not D.vacio(datos.get(c["key"]))]
    filas = [(D.nombre((D.campo(defn, k) or {}).get("label"), idioma) or k, _formato(datos.get(k), idioma))
             for k in claves]
    actual = D.indice(defn, req.current_phase_key)
    fases_dictamen = plantilla.get("opinion_phases") or [
        f["key"] for i, f in enumerate(D.fases(defn))
        if f.get("kind") in ("review", "approval", "gate") and (actual < 0 or i < actual)]
    dictamenes = []
    for clave in fases_dictamen:
        f = D.fase(defn, clave) or {}
        for st in db.query(DemandStepState).filter(DemandStepState.request_id == req.id,
                                                   DemandStepState.phase_key == clave,
                                                   DemandStepState.status != "pending") \
                .order_by(DemandStepState.round.desc()).all():
            paso = D.paso(f, st.step_key) or {}
            votos = json.loads(st.votes or "[]") if st.votes else []
            quien = ", ".join(v.get("name", "") for v in votos) or (st.decided_by or "")
            if st.decided_by:
                u = db.query(User).filter(User.id == st.decided_by).first()
                quien = (u.full_name if u else quien) or quien
            dictamenes.append({"fase": D.nombre(f.get("name"), idioma), "paso": D.nombre(paso.get("name"), idioma),
                               "resultado": _t_o_codigo("demanda.resumen.estado", st.status, idioma),
                               "quien": quien, "nota": st.note or "",
                               "fecha": _fecha(st.decided_at, idioma)})
            break
    historia = []
    if plantilla.get("include_history", True):
        for t in db.query(DemandTransition).filter(DemandTransition.request_id == req.id) \
                .order_by(DemandTransition.seq).all():
            clave_fase = t.to_phase or t.from_phase or ""
            fase = D.nombre((D.fase(defn, clave_fase) or {}).get("name"), idioma) if clave_fase else ""
            historia.append((_fecha(t.created_at, idioma, con_hora=True),
                             _t_o_codigo("demanda.resumen.decision", t.decision, idioma),
                             fase or clave_fase, t.actor_name or "", t.justification or ""))
    motivos = json.loads(req.committee_reasons or "[]") if req.committee_reasons else []
    ambito = (_t("demanda.resumen.ambito_proyecto", idioma) if req.project_id
              else (_t("demanda.resumen.ambito_independiente", idioma) if req.standalone else req.scope_kind))
    return {"titulo": D.nombre(plantilla.get("title"), idioma) or _t("demanda.resumen.titulo", idioma),
            "idioma": idioma, "codigo": req.code, "asunto": req.title, "tipo": req.type_key,
            "ambito": ambito,
            "filas": filas, "dictamenes": dictamenes, "historia": historia, "motivos_comite": motivos,
            "fecha_comite": _fecha(req.committee_date, idioma, con_hora=True),
            "rotulos": {clave: _t(f"demanda.resumen.{clave}", idioma) for clave in (
                "business_case", "dictamenes", "trazabilidad", "col_fecha", "col_decision", "col_fase",
                "col_actor", "col_justificacion")}}


def _rotulo(c: dict, clave: str) -> str:
    """Rótulo del documento en su idioma (un `c` hecho a mano sin `rotulos` cae a los textos)."""
    return (c.get("rotulos") or {}).get(clave) or _t(f"demanda.resumen.{clave}", c.get("idioma"))


def pdf(c: dict, marca=None) -> bytes:
    """PDF del resumen ejecutivo con la marca de la empresa (`marca`; sin ella, la de la plataforma)."""
    # import tardío: reportlab.lib no se carga al arrancar
    from reportlab.lib import colors
    # import tardío: reportlab.lib.pagesizes no se carga al arrancar
    from reportlab.lib.pagesizes import A4
    # import tardío: reportlab.lib.styles no se carga al arrancar
    from reportlab.lib.styles import getSampleStyleSheet
    # import tardío: reportlab.lib.units no se carga al arrancar
    from reportlab.lib.units import cm
    # import tardío: reportlab.platypus no se carga al arrancar
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    # import tardío: app.services._pdf_marca carga reportlab.lib, que no se carga al arrancar
    from app.services._pdf_marca import marca_de_organizacion, marco_de_marca
    cabecera_marca, pie_marca = marco_de_marca(marca or marca_de_organizacion(None, None), c.get("idioma"))
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm,
                            bottomMargin=2 * cm, title=f"{c['titulo']} {c['codigo']}")
    st = getSampleStyleSheet()
    p = lambda t, s="BodyText": Paragraph(escape(str(t)).replace("\n", "<br/>"), st[s])  # noqa: E731
    estilo = TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c8ccd4")),
                         ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f2f4f7")),
                         ("VALIGN", (0, 0), (-1, -1), "TOP")])
    partes = [*cabecera_marca, p(c["titulo"], "Title"), p(f"{c['codigo']} · {c['asunto']}", "Heading2"),
              p(f"{c['tipo']} · {c['ambito']}" + (
                  " · " + _t("demanda.resumen.comite", c.get("idioma"), fecha=c["fecha_comite"])
                  if c["fecha_comite"] else "")),
              Spacer(1, 12), p(_rotulo(c, "business_case"), "Heading3")]
    if c["filas"]:
        t = Table([[p(k), p(v)] for k, v in c["filas"]], colWidths=[5.5 * cm, 11.5 * cm])
        t.setStyle(estilo)
        partes.append(t)
    if c["motivos_comite"]:
        partes += [Spacer(1, 8), p(_t("demanda.resumen.motivos_comite", c.get("idioma"),
                                       motivos="; ".join(c["motivos_comite"])))]
    partes += [Spacer(1, 12), p(_rotulo(c, "dictamenes"), "Heading3")]
    for d in c["dictamenes"]:
        partes.append(p(f"{d['fase']} — {d['paso']}: {d['resultado']} ({d['quien']}, {d['fecha']})", "Heading5"))
        if d["nota"]:
            partes.append(p(d["nota"]))
    if not c["dictamenes"]:
        partes.append(p("—"))
    if c["historia"]:
        partes += [Spacer(1, 12), p(_rotulo(c, "trazabilidad"), "Heading3")]
        cabecera = [p(_rotulo(c, k)) for k in ("col_fecha", "col_decision", "col_fase", "col_actor",
                                                "col_justificacion")]
        t = Table([cabecera] + [[p(x) for x in fila] for fila in c["historia"]],
                  colWidths=[2.8 * cm, 2.6 * cm, 2.6 * cm, 3.5 * cm, 5.5 * cm], repeatRows=1)
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#c8ccd4")),
                               ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f2f4f7")),
                               ("FONTSIZE", (0, 0), (-1, -1), 7)]))
        partes.append(t)
    partes.extend(pie_marca)
    doc.build(partes)
    return buf.getvalue()


def pptx(c: dict) -> bytes:
    # import tardío: pptx no se carga al arrancar
    from pptx import Presentation
    # import tardío: pptx.util no se carga al arrancar
    from pptx.util import Inches, Pt
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)

    def diapositiva(titulo: str, lineas: list[str]):
        s = prs.slides.add_slide(prs.slide_layouts[5])
        s.shapes.title.text = titulo
        caja = s.shapes.add_textbox(Inches(0.6), Inches(1.5), Inches(12.1), Inches(5.6)).text_frame
        caja.word_wrap = True
        for i, linea in enumerate(lineas or ["—"]):
            par = caja.paragraphs[0] if i == 0 else caja.add_paragraph()
            par.text = linea[:900]
            par.font.size = Pt(14)

    portada = prs.slides.add_slide(prs.slide_layouts[0])
    portada.shapes.title.text = c["titulo"]
    idioma = c.get("idioma")
    portada.placeholders[1].text = f"{c['codigo']} · {c['asunto']}\n{c['tipo']} · {c['ambito']}" + (
        "\n" + _t("demanda.resumen.comite", idioma, fecha=c["fecha_comite"]) if c["fecha_comite"] else "")
    filas = [f"{k}: {v}" for k, v in c["filas"]]
    for i in range(0, max(len(filas), 1), 8):
        diapositiva(_rotulo(c, "business_case"), filas[i:i + 8])
    diapositiva(_rotulo(c, "dictamenes"),
                [f"{d['fase']} — {d['paso']}: {d['resultado']} ({d['quien']}, {d['fecha']})"
                 + (f". {d['nota']}" if d["nota"] else "") for d in c["dictamenes"]]
                + ([_t("demanda.resumen.motivos_comite", idioma, motivos="; ".join(c["motivos_comite"]))]
                   if c["motivos_comite"] else []))
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def generar(db: Session, req, actor: Actor, idioma: Optional[str] = None, config=None) -> list:
    """Genera PDF y PPTX, los guarda en el expediente y lo registra. No commitea.

    `idioma`: el de la petición; sin él (acciones al cerrar una fase), el del usuario que actúa o el de
    la empresa (`idioma_del_resumen`)."""
    c = contenido(db, req, idioma_del_resumen(db, req, actor, idioma), config)
    base = f"executive-summary-{req.code}"
    # import tardío: app.services._pdf_marca carga reportlab.lib, que no se carga al arrancar
    from app.services._pdf_marca import marca_de_organizacion
    marca = marca_de_organizacion(db, req.organization_id)
    docs = [guardar_generado(db, req, actor, f"{base}.pdf", "application/pdf", pdf(c, marca), "executive_summary"),
            guardar_generado(db, req, actor, f"{base}.pptx",
                             "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                             pptx(c), "executive_summary")]
    registrar(db, req, actor, "executive_summary", desde=req.current_phase_key, hacia=req.current_phase_key,
              estado_previo=req.status, datos={"documents": [d.id for d in docs]})
    return docs


def generar_y_confirmar(db: Session, req, actor: Actor, idioma: Optional[str] = None, config=None) -> list:
    """`generar` y confirma la transacción."""
    resultado = generar(db, req, actor, idioma, config)
    db.commit()
    return resultado


def agendar_comite(db: Session, req, actor: Actor, fecha, idioma: Optional[str] = None) -> list:
    """Agenda el comité de la fase actual y, si la fase lo pide, genera el resumen. Commitea."""
    f = D.fase(flujo_de(req), req.current_phase_key) or {}
    if f.get("kind") != "committee" or req.status not in ("in_progress", "on_hold"):
        raise error(409, "dem_comite_no_aplica")
    req.committee_date = fecha
    registrar(db, req, actor, "committee_scheduled", desde=req.current_phase_key, hacia=req.current_phase_key,
              estado_previo=req.status, datos={"date": fecha.isoformat() if fecha else None})
    docs: list = []
    if (f.get("committee") or {}).get("executive_summary"):
        docs = generar(db, req, actor, idioma)
    db.commit()
    return docs


def leer_config(valor: Optional[str]) -> Optional[dict]:
    try:
        return json.loads(valor) if valor else None
    except ValueError:
        return None
