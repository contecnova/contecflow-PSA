"""Historia · ficheros: ningún documento sembrado sin su fichero, y los tickets con su artículo de la KB.

Tras todos los módulos que crean documentos (`p62` es el 980) y antes del relleno (999):

- **Documentos**: cada versión del almacén `documentos` cuyo fichero no está en el almacén de la empresa (los
  ~10.000 de `p62`/`p90` y las ~1.900 versiones anteriores de `p64` se sembraban solo con metadatos) recibe un
  fichero real y pequeño, coherente con su título, versión, fecha y autor, en su formato (PDF, DOCX, XLSX, PPTX o
  markdown). SIEMPRE con `app.services.s3_service.file_storage` (clave nueva por empresa, cifrado si la empresa
  tiene clave); la versión guarda clave, tamaño, tipo y huella SHA-256.
- **Justificantes de gasto**: cada gasto enviado sin justificante recibe el suyo (documento del módulo `gastos`
  enlazado al gasto, como `gastos_avanzados.subir_adjunto`) con un ticket o factura en PDF del comercio.
- **Justificantes de ausencia**: las bajas, consultas médicas y permisos que en la vida real se justifican
  (`DOC_DE_AUSENCIA`) reciben su parte de baja o justificante (`documentos_de_ausencia` + su documento), como
  `ausencias.documentos.subir`.
- **Tickets ↔ KB** (`p64` crea la KB después de `p63`): los tickets resueltos se enlazan (`kb_article_id` y
  `resolution_kb_articles`) con el artículo publicado antes de su resolución que mejor casa con su título, o con el
  procedimiento de soporte de su cliente.

Eficiente: un generador por formato a partir de plantillas (PDF escrito a mano, DOCX/XLSX en OOXML mínimo de
`p64`, PPTX con una plantilla de python-pptx hecha una vez y el texto sustituido), ~1-30 KB por fichero; lo que ya
está en el almacén se lista una vez (no se pide fichero a fichero). `SIEMPRE`: solo completa lo que falte (repetir
no crea nada).
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import unicodedata
import uuid
import zipfile
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Optional

from app.core.config import settings

from sqlalchemy import bindparam, text
from app.db.seed_parts.historia._util_b import M
from app.db.seed_parts.historia.p64_conocimiento import _docx, _xlsx
from xml.sax.saxutils import escape

ORDEN = 985
SIEMPRE = True

#: Tipo de ausencia → (clave del tipo de documento, texto del documento). Las demás no llevan justificante.
DOC_DE_AUSENCIA = {
    "sick": ("parte_de_baja", "Parte médico de baja por incapacidad temporal"),
    "consulta_medica": ("justificante", "Justificante de asistencia a consulta médica"),
    "fallecimiento": ("justificante", "Certificado de defunción del familiar"),
    "matrimonio": ("justificante", "Certificado de inscripción del matrimonio"),
    "mudanza": ("justificante", "Contrato o certificado de empadronamiento del nuevo domicilio"),
    "paternity": ("justificante", "Certificado de nacimiento y resolución de la Seguridad Social"),
    "maternity": ("justificante", "Certificado de nacimiento y resolución de la Seguridad Social"),
}
#: Bajas largas: llevan además el parte de confirmación.
DIAS_PARTE_DE_CONFIRMACION = 7
#: Proporción de tickets resueltos sin coincidencia de título que se enlazan con el procedimiento de su cliente.
PROPORCION_PROCEDIMIENTO = 0.3
LOTE = 1000
MIME = {"pdf": "application/pdf", "md": "text/markdown",
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation"}
AVISO = "Documento de demostración con datos ficticios."


def sembrar(db, ctx) -> dict[str, int]:
    _DESTINO.clear()
    r: dict[str, int] = {}
    r.update(_justificantes_de_gasto(db, ctx))
    r.update(_justificantes_de_ausencia(db, ctx))
    r.update(dar_ficheros(db, ctx))
    r.update(_tickets_con_kb(db, ctx))
    return r


# ── Generadores (plantillas) ─────────────────────────────────────────────────

def _pdf_texto(s: str) -> str:
    s = s.encode("cp1252", "replace").decode("latin-1")
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def pdf(titulo: str, parrafos: list[str], tabla: Optional[list[list]] = None) -> bytes:
    """PDF de una página (A4, Helvetica, WinAnsi) escrito a mano: ~1-2 KB, sin dependencias."""
    lineas = [(14, titulo[:90])]
    for p in parrafos + [" · ".join(str(c) for c in fila) for fila in (tabla or [])]:
        for i in range(0, max(len(p), 1), 95):
            lineas.append((10, p[i:i + 95]))
    flujo, y = [], 800
    for tam, linea in lineas[:52]:
        flujo.append(f"BT /F1 {tam} Tf 50 {y} Td ({_pdf_texto(linea)}) Tj ET")
        y -= 22 if tam > 10 else 14
    contenido = "\n".join(flujo).encode("latin-1")
    objetos = [b"<< /Type /Catalog /Pages 2 0 R >>",
               b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
               b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
               b"/Resources << /Font << /F1 5 0 R >> >> >>",
               b"<< /Length " + str(len(contenido)).encode() + b" >>\nstream\n" + contenido + b"\nendstream",
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
               b"<< /Title (" + _pdf_texto(titulo[:200]).encode("latin-1") + b") /Producer (contecflow demo) >>"]
    salida = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    posiciones = []
    for n, obj in enumerate(objetos, start=1):
        posiciones.append(len(salida))
        salida += f"{n} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(salida)
    salida += f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n".encode()
    salida += b"".join(f"{p:010d} 00000 n \n".encode() for p in posiciones)
    salida += (f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R /Info {len(objetos)} 0 R >>\n"
               f"startxref\n{xref}\n%%EOF\n").encode()
    return bytes(salida)


@lru_cache(maxsize=1)
def _plantilla_pptx() -> dict[str, bytes]:
    """Una presentación de una diapositiva con marcas, hecha una vez con python-pptx; por fichero solo cambia el texto."""
    # import tardío: pptx no se carga al arrancar
    from pptx import Presentation
    pr = Presentation()
    s = pr.slides.add_slide(pr.slide_layouts[1])
    s.shapes.title.text = "@@TITULO@@"
    s.placeholders[1].text = "@@CUERPO@@"
    buf = io.BytesIO()
    pr.save(buf)
    with zipfile.ZipFile(io.BytesIO(buf.getvalue())) as z:
        return {n: z.read(n) for n in z.namelist()}


def pptx(titulo: str, parrafos: list[str], tabla=None) -> bytes:
    partes = dict(_plantilla_pptx())
    diapositiva = partes["ppt/slides/slide1.xml"].decode("utf-8")
    cuerpo = "</a:t></a:r></a:p><a:p><a:r><a:rPr lang=\"es-ES\" dirty=\"0\"/><a:t>".join(
        escape(p) for p in (parrafos or [titulo])[:6])
    diapositiva = diapositiva.replace("@@TITULO@@", escape(titulo[:120])).replace("@@CUERPO@@", cuerpo)
    partes["ppt/slides/slide1.xml"] = diapositiva.encode("utf-8")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre, datos in partes.items():
            z.writestr(nombre, datos)
    return buf.getvalue()


def generar(formato: str, titulo: str, parrafos: list[str], tabla: Optional[list[list]] = None) -> bytes:
    if formato == "pdf":
        return pdf(titulo, parrafos, tabla)
    if formato == "docx":
        return _docx(titulo, parrafos, tabla)
    if formato == "xlsx":
        return _xlsx(titulo, parrafos, tabla)
    if formato == "pptx":
        return pptx(titulo, parrafos, tabla)
    return ("# " + titulo + "\n\n" + "\n\n".join(parrafos)
            + ("\n\n" + "\n".join("| " + " | ".join(str(c) for c in f) + " |" for f in tabla) if tabla else "")
            + "\n").encode("utf-8")


def _slug(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:80] or "documento"


# ── Almacén ──────────────────────────────────────────────────────────────────

def _claves_en_almacen(org: str) -> Optional[set]:
    """Las claves `documents/…` que ya están en los destinos de la empresa, listadas una vez; None si un destino
    no se puede listar (entonces se pregunta fichero a fichero)."""
    from app.services import s3_service
    claves: set = set()
    for destino in s3_service.file_storage._destinos(None, org):
        if isinstance(destino, s3_service.LocalFileStorage):
            raiz = s3_service._LOCAL_UPLOAD_ROOT
            base = raiz / "documents"
            if base.exists():
                claves.update(p.relative_to(raiz).as_posix() for p in base.rglob("*") if p.is_file())
        elif isinstance(destino, s3_service.S3Service) and destino.is_available() and destino.client is not None:
            for pagina in destino.client.get_paginator("list_objects_v2").paginate(Bucket=destino.bucket,
                                                                                    Prefix="documents/"):
                claves.update(o["Key"] for o in pagina.get("Contents", []))
        else:
            return None
    return claves


def _existe(clave: str, org: str, listadas: Optional[set]) -> bool:
    if not clave:
        return False
    if listadas is not None:
        return clave in listadas
    # import tardío: los tests sustituyen `file_storage`
    from app.services.s3_service import file_storage
    return file_storage.get_file_size(clave, organization_id=org) is not None


#: Destino de escritura por empresa, resuelto una vez por pasada: `file_storage.upload_file` lo resuelve en cada
#: llamada (~120 ms, medido 13-12-2026: con 16.000 ficheros eran ~10 min de los 10,5 de este módulo).
_DESTINO: dict[str, object] = {}


def _subir(org: str, contenido: bytes, nombre: str, documento_id: str, version: int, formato: str) -> tuple[str, int]:
    """Lo mismo que `file_storage.upload_file` (primer destino de la empresa, cifrado si tiene clave)."""
    if org not in _DESTINO:
        # import tardío: los tests sustituyen `file_storage`
        from app.services.s3_service import file_storage
        _DESTINO[org] = file_storage._destinos(None, org)[0]
    return _DESTINO[org].upload_file(contenido, nombre, documento_id, version,
                                     MIME.get(formato, "application/octet-stream"), organization_id=org)


def _formato(nombre: Optional[str], mime: Optional[str]) -> str:
    ext = (nombre or "").rsplit(".", 1)[-1].lower() if nombre and "." in nombre else ""
    if ext in MIME:
        return ext
    return next((k for k, v in MIME.items() if v == mime), "pdf")


# ── Documentos sin fichero ───────────────────────────────────────────────────

def dar_ficheros(db, ctx) -> dict[str, int]:
    """Fichero real para cada versión del almacén `documentos` que no lo tiene (todas las empresas con documentos).

    Lo llama también `zz_relleno` si creó documentos o versiones."""
    total = bytes_total = 0
    orgs = [o for (o,) in db.execute(text("SELECT DISTINCT organization_id FROM document_versions"))]
    for org in orgs:
        listadas = _claves_en_almacen(org)
        filas = db.execute(text(
            "SELECT v.id, v.document_id, v.version_num, v.file_key, v.file_name, v.file_mime_type, v.change_note, "
            "v.created_at, d.title, d.description, d.modulo, u.full_name AS autor, "
            "(SELECT count(*) FROM document_versions w WHERE w.document_id = v.document_id) AS versiones "
            "FROM document_versions v JOIN documents d ON d.id = v.document_id "
            "LEFT JOIN users u ON u.id = v.created_by "
            "WHERE v.organization_id = :o AND coalesce(v.almacen, 'documentos') = 'documentos' "
            "ORDER BY v.document_id, v.version_num"), {"o": org}).all()
        cambios = []
        for f in filas:
            if _existe(f.file_key, org, listadas):
                continue
            formato = _formato(f.file_name, f.file_mime_type)
            titulo = f.title or (f.file_name or "Documento").rsplit(".", 1)[0]
            cuando = f.created_at or datetime.now(timezone.utc)
            parrafos = [f.description or titulo,
                        f"Versión {f.version_num} de {f.versiones}"
                        + (f": {f.change_note}" if f.change_note else "") + f" ({cuando:%d/%m/%Y}).",
                        f"Autor: {f.autor or 'equipo del proyecto'}.", AVISO]
            tabla = [["Campo", "Valor"], ["Documento", titulo], ["Versión", str(f.version_num)],
                     ["Fecha", f"{cuando:%d/%m/%Y}"], ["Autor", f.autor or "—"]]
            contenido = generar(formato, titulo, parrafos, tabla)
            nombre = f.file_name or f"{_slug(titulo)}.{formato}"
            if "." not in nombre:
                nombre = f"{nombre}.{formato}"
            clave, tam = _subir(org, contenido, nombre, f.document_id, f.version_num or 1, formato)
            cambios.append({"i": f.id, "k": clave, "t": tam, "m": MIME.get(formato), "h": hashlib.sha256(contenido).hexdigest(),
                            "n": nombre[:500]})
            bytes_total += tam
            if len(cambios) >= LOTE:
                _actualizar(db, cambios)
                total += len(cambios)
                cambios = []
        _actualizar(db, cambios)
        total += len(cambios)
    if total:
        print(f"    ficheros: {total} versiones con fichero nuevo ({bytes_total / 1_048_576:.1f} MB)")
    return {"document_versions_con_fichero": total}


def _actualizar(db, cambios: list[dict]) -> None:
    if cambios:
        db.execute(text("UPDATE document_versions SET file_key = :k, file_size = :t, file_mime_type = :m, huella = :h, "
                        "file_name = :n WHERE id = :i"), cambios)


# ── Justificantes de gasto ───────────────────────────────────────────────────

def _documento(org, did, titulo, modulo, tipo_id, autor, cuando, descripcion=None, metadatos=None) -> dict:
    return {"id": did, "organization_id": org, "title": titulo[:500], "description": descripcion, "modulo": modulo,
            "tipo_id": tipo_id, "metadatos": dict(metadatos or {}), "created_by": autor, "updated_by": autor,
            "created_at": cuando, "updated_at": cuando, "is_archived": False, "requires_approval": False}


def _version(org, did, clave, nombre, tam, formato, contenido, autor, cuando, n=1, nota="Versión inicial") -> dict:
    return {"id": str(uuid.uuid4()), "organization_id": org, "document_id": did, "version_num": n, "file_key": clave,
            "file_name": nombre[:500], "file_size": tam, "file_mime_type": MIME[formato], "almacen": "documentos",
            "change_note": nota, "created_by": autor, "created_at": cuando, "estado": "vigente",
            "vigente_desde": cuando, "huella": hashlib.sha256(contenido).hexdigest()}


def _insertar(db, tabla: str, filas: list[dict]) -> int:
    if not filas:
        return 0
    t = M(tabla).__table__
    cols = {c.name for c in t.c}
    for i in range(0, len(filas), LOTE):
        db.execute(t.insert(), [{k: v for k, v in f.items() if k in cols} for f in filas[i:i + LOTE]])
    return len(filas)


def _comercio(categoria: str, descripcion: str) -> str:
    base = descripcion.split("·")[-1].strip() if "·" in descripcion else ""
    return {"travel": "Transportes y billetes", "accommodation": "Hotel", "meals": "Restaurante",
            "software": "Proveedor de software", "hardware": "Tienda de informática", "training": "Centro de formación"
            }.get(categoria, "Comercio") + (f" ({base})" if base else "")


def _justificantes_de_gasto(db, ctx) -> dict[str, int]:
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.documentos.adjuntos import tipo_de
    org = ctx.org_id
    gastos = db.execute(text(
        "SELECT e.id, e.code, e.user_id, e.category, e.description, e.amount, e.currency, e.expense_date, "
        "e.submitted_at, e.receipt_name FROM expenses e WHERE e.organization_id = :o AND e.status <> 'draft' "
        "AND NOT EXISTS (SELECT 1 FROM documentos_enlaces l JOIN documents d ON d.id = l.documento_id "
        "WHERE l.entidad = 'expense' AND l.entidad_id = e.id AND d.modulo = 'gastos') ORDER BY e.expense_date, e.id"),
        {"o": org}).all()
    if not gastos:
        return {}
    tipo_id = tipo_de(db, org, "gastos")
    docs, versiones, enlaces, nombres = [], [], [], []
    for g in gastos:
        did = str(uuid.uuid4())
        categoria = str(getattr(g.category, "value", g.category) or "other")
        cuando = g.submitted_at or datetime(g.expense_date.year, g.expense_date.month, g.expense_date.day, 19,
                                            tzinfo=timezone.utc)
        comercio = _comercio(categoria, g.description or "")
        importe = f"{float(g.amount or 0):,.2f} {g.currency or settings.DEFAULT_CURRENCY}".replace(",", "X").replace(".", ",").replace("X", ".")
        titulo = f"Justificante {g.code or ''} · {g.description or categoria}".strip()
        nombre = f"justificante-{_slug(g.code or did[:8])}.pdf"
        contenido = pdf(f"Factura simplificada · {comercio}",
                        [f"Fecha: {g.expense_date:%d/%m/%Y}", f"Concepto: {g.description or categoria}",
                         f"Importe total (IVA incluido): {importe}", "Forma de pago: tarjeta de empresa", AVISO])
        clave, tam = _subir(org, contenido, nombre, f"expense-{g.id}", 1, "pdf")
        docs.append(_documento(org, did, titulo, "gastos", tipo_id, g.user_id, cuando,
                               metadatos={"tipo_de_documento": "factura_simplificada"}))
        versiones.append(_version(org, did, clave, nombre, tam, "pdf", contenido, g.user_id, cuando))
        enlaces.append({"id": str(uuid.uuid4()), "organization_id": org, "documento_id": did, "entidad": "expense",
                        "entidad_id": g.id, "created_by": g.user_id, "created_at": cuando})
        if not g.receipt_name:
            nombres.append({"i": g.id, "n": nombre})
    n = _insertar(db, "documents", docs)
    _insertar(db, "document_versions", versiones)
    _insertar(db, "documentos_enlaces", enlaces)
    if nombres:
        db.execute(text("UPDATE expenses SET receipt_name = :n WHERE id = :i"), nombres)
    return {"justificantes_de_gasto": n}


# ── Justificantes de ausencia ────────────────────────────────────────────────

def _justificantes_de_ausencia(db, ctx) -> dict[str, int]:
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.documentos.tipos import tipo_de_clave
    org = ctx.org_id
    tipos = {c: (i, (n or {}).get("es") if isinstance(n, dict) else None) for i, c, n in db.execute(text(
        "SELECT id, clave, nombres FROM tipos_de_documento_de_ausencia WHERE organization_id = :o"), {"o": org})}
    if not tipos:
        return {}
    ausencias = db.execute(text(
        "SELECT a.id, a.user_id, a.type, a.start_date, a.end_date, a.created_at, u.full_name FROM absences a "
        "JOIN users u ON u.id = a.user_id WHERE a.organization_id = :o AND a.type IN :tipos "
        "AND a.status <> 'cancelled' AND NOT EXISTS (SELECT 1 FROM documentos_de_ausencia x WHERE x.absence_id = a.id) "
        "ORDER BY a.start_date, a.id").bindparams(bindparam("tipos", expanding=True)),
        {"o": org, "tipos": list(DOC_DE_AUSENCIA)}).all()
    if not ausencias:
        return {}
    tipo_doc = tipo_de_clave(db, org, "other")
    docs, versiones, filas = [], [], []
    for a in ausencias:
        clave_tipo, texto_doc = DOC_DE_AUSENCIA[str(getattr(a.type, "value", a.type))]
        piezas = [(clave_tipo, texto_doc)]
        if clave_tipo == "parte_de_baja" and a.end_date and (a.end_date - a.start_date).days >= DIAS_PARTE_DE_CONFIRMACION:
            piezas.append(("parte_de_confirmacion", "Parte de confirmación de la incapacidad temporal"))
        for n, (clave_tipo, texto_doc) in enumerate(piezas):
            if clave_tipo not in tipos:
                continue
            tipo_id, nombre_tipo = tipos[clave_tipo]
            nombre_tipo = nombre_tipo or texto_doc
            dia = a.start_date + timedelta(days=min(n * DIAS_PARTE_DE_CONFIRMACION, max((a.end_date or a.start_date)
                                                                                        - a.start_date, timedelta()).days))
            cuando = datetime(dia.year, dia.month, dia.day, 12, tzinfo=timezone.utc)
            did = str(uuid.uuid4())
            nombre = f"{_slug(nombre_tipo)}-{dia:%Y%m%d}.pdf"
            contenido = pdf(texto_doc, [f"Persona: {a.full_name}", f"Desde el {a.start_date:%d/%m/%Y}"
                                        + (f" hasta el {a.end_date:%d/%m/%Y}" if a.end_date else ""),
                                        f"Emitido el {dia:%d/%m/%Y}.", AVISO])
            clave, tam = _subir(org, contenido, nombre, did, 1, "pdf")
            docs.append(_documento(org, did, f"{nombre_tipo} · {a.start_date}", None, tipo_doc, a.user_id, cuando))
            versiones.append(_version(org, did, clave, nombre, tam, "pdf", contenido, a.user_id, cuando))
            filas.append({"id": str(uuid.uuid4()), "organization_id": org, "absence_id": a.id, "user_id": a.user_id,
                          "tipo_id": tipo_id, "document_id": did, "version": 1, "estado": "vigente",
                          "especial": clave_tipo != "justificante", "subido_por": a.user_id, "subido_en": cuando})
    _insertar(db, "documents", docs)
    _insertar(db, "document_versions", versiones)
    return {"documentos_de_ausencia": _insertar(db, "documentos_de_ausencia", filas)}


# ── Tickets ↔ KB ─────────────────────────────────────────────────────────────

_VACIAS = frozenset("para como cómo desde entre sobre cuando donde tiene están puede todos todas nuestro nuestra "
                    "error errores problema solicitud petición cliente servicio".split())


def _palabras(texto: str) -> set:
    t = unicodedata.normalize("NFKD", (texto or "").lower()).encode("ascii", "ignore").decode()
    return {p[:6] for p in re.findall(r"[a-z0-9]{4,}", t) if p not in _VACIAS}


def _indice_de_kb(articulos, clientes: dict) -> tuple[dict, dict]:
    """Índice invertido palabra → artículos, y el procedimiento de soporte de cada cliente."""
    indice: dict[str, list] = defaultdict(list)
    procedimiento: dict[str, object] = {}
    for a in articulos:
        for p in _palabras(a.title):
            indice[p].append(a)
        if a.title.startswith("Procedimiento de soporte de "):
            cid = clientes.get(a.title.removeprefix("Procedimiento de soporte de ").strip())
            if cid:
                procedimiento[cid] = a
    return indice, procedimiento


def _articulo_para(t, indice: dict, procedimiento: dict, rng):
    """El artículo publicado antes de resolver el ticket que más palabras comparte con su título (2 o más; el mismo
    servicio suma), o a veces el procedimiento de su cliente; None si ninguno."""
    puntos: dict[str, list] = {}
    for p in _palabras(t.title):
        for a in indice.get(p, ()):
            if a.created_at and a.created_at <= t.resuelto:
                e = puntos.setdefault(a.id, [0, a])
                e[0] += 1 + (1 if a.service_item_id and a.service_item_id == t.service_item_id else 0)
    if puntos and max(e[0] for e in puntos.values()) >= 2:
        return max(puntos.values(), key=lambda e: (e[0], e[1].number))[1]
    if t.client_id in procedimiento and rng.random() < PROPORCION_PROCEDIMIENTO:
        a = procedimiento[t.client_id]
        return a if a.created_at and a.created_at <= t.resuelto else None
    return None


def _tickets_con_kb(db, ctx) -> dict[str, int]:
    org = ctx.org_id
    if db.execute(text("SELECT 1 FROM sd_tickets WHERE organization_id = :o AND kb_article_id IS NOT NULL LIMIT 1"),
                  {"o": org}).first():
        return {}
    articulos = db.execute(text(
        "SELECT id, number, title, created_at, service_item_id FROM sd_kb_articles WHERE organization_id = :o "
        "AND status = 'published' ORDER BY created_at, number"), {"o": org}).all()
    if not articulos:
        return {}
    clientes = dict(db.execute(text("SELECT name, id FROM clients WHERE organization_id = :o"), {"o": org}).all())
    indice, procedimiento = _indice_de_kb(articulos, clientes)
    cambios = []
    for t in db.execute(text(
            "SELECT id, title, client_id, service_item_id, coalesce(resolved_at, closed_at) AS resuelto FROM sd_tickets "
            "WHERE organization_id = :o AND status IN ('resolved', 'closed') AND coalesce(resolved_at, closed_at) "
            "IS NOT NULL ORDER BY number"), {"o": org}).all():
        elegido = _articulo_para(t, indice, procedimiento, ctx.rng)
        if elegido is not None:
            cambios.append({"i": t.id, "k": elegido.id, "n": json.dumps([elegido.number])})
    if cambios:
        db.execute(text("UPDATE sd_tickets SET kb_article_id = :k, resolution_kb_articles = :n WHERE id = :i"), cambios)
    return {"sd_tickets_con_kb": len(cambios)}
