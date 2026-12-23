"""Utilidades de los módulos p63-p67 de la historia (service desk, conocimiento, ML/BI, CMDB y
colaboración). Complementan `_contexto.Contexto` y `_util_b` sin tocarlos.

- `Base`: lo ya sembrado que se reutiliza (plantilla, clientes, proyectos, usuarios del portal),
  leído de la BASE para que cada módulo funcione aunque el anterior se sembrara en otra ejecución.
- `ajustar_numeracion`: deja la numeración común (`numbering_sequences`) por encima de los códigos
  sembrados, para que la primera alta a mano no choque ni recorra miles de códigos ocupados.
- `markdown`: páginas con secciones de verdad a partir de (título, párrafos/listas).
- Ficheros ligeros (PDF/DOCX/XLSX/PPTX) generados en memoria para el gestor documental; se guardan
  SIEMPRE con `app.services.s3_service.file_storage` (nunca a disco directo).
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import func, select, text

from app.db.seed_parts.historia._util_b import Persona, Recuento, plantilla
from app.core.celdas_seguras import fila_segura
from app.models.client_portal import ClientUser
from app.models.clients import Client
from app.models.project import Project


@dataclass
class Proyecto:
    id: str
    code: str
    name: str
    client_id: Optional[str]
    client_name: Optional[str]
    inicio: date
    fin: date
    pm_id: Optional[str]
    status: str
    project_type: str


@dataclass
class Cliente:
    id: str
    name: str
    alta: date
    account_manager_id: Optional[str]
    kind: Optional[str]


@dataclass
class Base:
    personas: list[Persona]
    clientes: list[Cliente]
    proyectos: list[Proyecto]
    contactos_portal: dict[str, list[tuple[str, str]]] = field(default_factory=dict)   # cliente → [(id, nombre)]
    departamentos: dict[str, list[Persona]] = field(default_factory=dict)

    def activas(self, d: date) -> list[Persona]:
        return [p for p in self.personas if p.activa_en(d)]

    def de_departamento(self, patron: str, d: Optional[date] = None) -> list[Persona]:
        rx = re.compile(patron, re.I)
        sel = [p for p in self.personas if p.departamento and rx.search(p.departamento)]
        return [p for p in sel if d is None or p.activa_en(d)]

    def proyectos_en(self, d: date) -> list[Proyecto]:
        return [p for p in self.proyectos if p.inicio <= d <= p.fin]


def cargar_base(db, ctx) -> Base:
    """Plantilla, clientes, proyectos y usuarios del portal de la empresa demo."""

    personas = plantilla(db, ctx)
    clientes = [Cliente(c.id, c.name, (c.created_at.date() if c.created_at else ctx.inicio), c.account_manager_id,
                        c.kind)
                for c in db.execute(select(Client.id, Client.name, Client.created_at, Client.account_manager_id,
                                           Client.kind).where(Client.organization_id == ctx.org_id)
                                    .order_by(Client.name)).all()]
    nombres = {c.id: c.name for c in clientes}
    proyectos = []
    for p in db.execute(select(Project.id, Project.code, Project.name, Project.client_id, Project.client_name,
                               Project.start_date, Project.end_date_planned, Project.end_date_real, Project.pm_id,
                               Project.status, Project.project_type)
                        .where(Project.organization_id == ctx.org_id).order_by(Project.code)).all():
        inicio = p.start_date or ctx.inicio
        fin = p.end_date_real or p.end_date_planned or ctx.hoy
        if fin < inicio:
            fin = inicio + timedelta(days=90)
        proyectos.append(Proyecto(p.id, p.code, p.name, p.client_id, p.client_name or nombres.get(p.client_id),
                                  inicio, min(fin, ctx.hoy), p.pm_id, str(getattr(p.status, "value", p.status)),
                                  p.project_type or "general"))
    contactos: dict[str, list[tuple[str, str]]] = {}
    for cu in db.execute(select(ClientUser.id, ClientUser.full_name, ClientUser.client_org_id)
                         .where(ClientUser.organization_id == ctx.org_id, ClientUser.client_org_id.is_not(None))).all():
        contactos.setdefault(cu.client_org_id, []).append((cu.id, cu.full_name))
    deps: dict[str, list[Persona]] = {}
    for p in personas:
        deps.setdefault(p.departamento or "", []).append(p)
    return Base(personas, clientes, proyectos, contactos, deps)


def ajustar_numeracion(db, ctx, tabla: str, columna: str, prefijo: str, entidad: Optional[str] = None) -> None:
    """Sube `numbering_sequences.current_value` de la entidad al mayor `PREFIJO-NNNN` sembrado.

    Si la secuencia aún no existe no hace falta: la numeración la crea arrancando en el máximo usado."""
    entidad = entidad or f"{tabla}:{prefijo}"[:50]
    maximo = db.execute(text(
        f"SELECT max(cast(substr({columna}, :n) AS integer)) FROM {tabla} "  # noqa: S608 (tabla y columna fijas del código de siembra)
        f"WHERE organization_id = :org AND {columna} ~ :patron"),
        {"n": len(prefijo) + 2, "org": ctx.org_id, "patron": f"^{prefijo}-[0-9]+$"}).scalar() or 0
    db.execute(text("UPDATE numbering_sequences SET current_value = greatest(coalesce(current_value, 0), :m) "
                    "WHERE organization_id = :org AND entity = :e"), {"m": maximo, "org": ctx.org_id, "e": entidad})


def siguiente_numero(db, ctx, tabla: str, columna: str, prefijo: str) -> int:
    """El primer número libre de `PREFIJO-NNNN` en la empresa (los sembrados siguen la serie)."""
    return (db.execute(text(
        f"SELECT max(cast(substr({columna}, :n) AS integer)) FROM {tabla} "  # noqa: S608 (tabla y columna fijas del código de siembra)
        f"WHERE organization_id = :org AND {columna} ~ :patron"),
        {"n": len(prefijo) + 2, "org": ctx.org_id, "patron": f"^{prefijo}-[0-9]+$"}).scalar() or 0) + 1


def markdown(titulo: str, secciones: list[tuple[str, Any]]) -> str:
    """`# título` y `## sección` con párrafos (str) o listas (list/tuple)."""
    partes = [f"# {titulo}", ""]
    for nombre, cuerpo in secciones:
        partes += [f"## {nombre}", ""]
        if isinstance(cuerpo, (list, tuple)):
            partes += [f"- {linea}" for linea in cuerpo]
        else:
            partes.append(str(cuerpo))
        partes.append("")
    return "\n".join(partes).strip() + "\n"


def texto_plano(md: str) -> str:
    """El texto sin marcas de markdown (columnas `content_text` de búsqueda)."""
    return re.sub(r"[#*`>|_-]+", " ", md).replace("\n", " ").strip()


def utc_dt(d: date | datetime, hora: int = 9, minuto: int = 0) -> datetime:
    if isinstance(d, datetime):
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    return datetime(d.year, d.month, d.day, hora % 24, minuto % 60, tzinfo=timezone.utc)


# ── Ficheros ligeros para el gestor documental ────────────────────────────────
MIME = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "md": "text/markdown",
}


def _pdf(titulo: str, parrafos: list[str], tabla: Optional[list[list[Any]]]) -> bytes:
    # import tardío: reportlab.lib.pagesizes no se carga al arrancar
    from reportlab.lib.pagesizes import A4
    # import tardío: reportlab.pdfgen no se carga al arrancar
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
    c.setTitle(titulo)
    y = 800
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, y, titulo[:90])
    c.setFont("Helvetica", 10)
    for p in parrafos + [" · ".join(str(x) for x in fila) for fila in (tabla or [])]:
        for i in range(0, len(p), 100):
            y -= 14
            if y < 60:
                c.showPage()
                c.setFont("Helvetica", 10)
                y = 800
            c.drawString(50, y, p[i:i + 100])
    c.save()
    return buf.getvalue()


def _docx(titulo: str, parrafos: list[str], tabla: Optional[list[list[Any]]]) -> bytes:
    # import tardío: docx no se carga al arrancar
    import docx
    d = docx.Document()
    d.core_properties.title = titulo
    d.add_heading(titulo, 1)
    for p in parrafos:
        d.add_paragraph(p)
    if tabla:
        t = d.add_table(rows=0, cols=len(tabla[0]))
        for fila in tabla:
            celdas = t.add_row().cells
            for i, v in enumerate(fila):
                celdas[i].text = str(v)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def _xlsx(titulo: str, parrafos: list[str], tabla: Optional[list[list[Any]]]) -> bytes:
    """Hoja de los documentos de la demo: se descargan desde el gestor documental, así que las celdas pasan por
    `celdas_seguras` como cualquier Excel que abre una persona (A39)."""
    # import tardío: openpyxl no se carga al arrancar
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Datos"
    ws.append(fila_segura([titulo]))
    for fila in tabla or [[p] for p in parrafos]:
        ws.append(fila_segura(fila))
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _pptx(titulo: str, parrafos: list[str], tabla: Optional[list[list[Any]]]) -> bytes:
    # import tardío: pptx no se carga al arrancar
    from pptx import Presentation
    pr = Presentation()
    s = pr.slides.add_slide(pr.slide_layouts[0])
    s.shapes.title.text = titulo
    s.placeholders[1].text = parrafos[0] if parrafos else ""
    for p in parrafos[1:4]:
        s2 = pr.slides.add_slide(pr.slide_layouts[1])
        s2.shapes.title.text = p.split(".")[0][:60]
        s2.placeholders[1].text = p
    buf = io.BytesIO()
    pr.save(buf)
    return buf.getvalue()


def _md(titulo: str, parrafos: list[str], tabla: Optional[list[list[Any]]]) -> bytes:
    return ("# " + titulo + "\n\n" + "\n\n".join(parrafos)).encode("utf-8")


#: Formato → generador; cualquier otro, markdown.
GENERADORES = {"pdf": _pdf, "docx": _docx, "xlsx": _xlsx, "pptx": _pptx}


def fichero(formato: str, titulo: str, parrafos: list[str], tabla: Optional[list[list[Any]]] = None) -> bytes:
    """Un fichero pequeño (unos KB) del formato pedido con título, párrafos y, si se da, una tabla."""
    return GENERADORES.get(formato, _md)(titulo, parrafos, tabla)


def guardar_fichero(ctx, contenido: bytes, nombre: str, documento_id: str, version: int) -> tuple[str, int]:
    """Guarda el fichero en el almacén de la empresa (`s3_service.file_storage`). Devuelve (clave, bytes)."""
    # import tardío: los tests sustituyen `file_storage`
    from app.services.s3_service import file_storage
    ext = nombre.rsplit(".", 1)[-1].lower()
    return file_storage.upload_file(contenido, nombre, documento_id, version, MIME.get(ext, "application/octet-stream"),
                                    organization_id=ctx.org_id)


def contar(db, tabla: str, ctx) -> int:
    return db.execute(text(f"SELECT count(*) FROM {tabla} WHERE organization_id = :o"), {"o": ctx.org_id}).scalar() or 0  # noqa: S608 (tabla fija)


def ya_hay(db, ctx, modelo, condicion) -> bool:
    """¿Hay ya filas de la empresa que cumplan `condicion` (huella propia del módulo)?"""
    return db.execute(select(func.count()).select_from(modelo).where(modelo.organization_id == ctx.org_id, condicion)
                      ).scalar() > 0


class RecuentoC(Recuento):
    """`Recuento` que quita los `None` de columnas NOT NULL con valor por defecto (deja que lo ponga el
    `default=`) y recorta los textos al largo de su columna."""

    def insertar(self, modelo, filas: list[dict]) -> list:
        tabla = getattr(modelo, "__table__", modelo)
        con_defecto = {c.name for c in tabla.c if not c.nullable and (c.default is not None or c.server_default is not None)}
        largos = {c.name: c.type.length for c in tabla.c if getattr(c.type, "length", None)}
        limpias = []
        for f in filas:
            f = {k: v for k, v in f.items() if not (v is None and k in con_defecto)}
            for k, largo in largos.items():
                v = f.get(k)
                if isinstance(v, str) and len(v) > largo:
                    f[k] = v[:largo]
            limpias.append(f)
        return super().insertar(modelo, limpias)
