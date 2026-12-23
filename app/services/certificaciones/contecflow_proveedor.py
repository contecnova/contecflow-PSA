"""Certificaciones: programa «contecflow como proveedor» (propuesta §5, fase 4; 29-11-2026).

Usa el propio módulo con nosotros mismos. `crear` (botón en Programas o
`POST /certificaciones/programas/contecflow`) es idempotente:

1. asegura el marco **SOC 1** (no está en `marcos.yaml`: es un informe de auditor sobre objetivos de
   control que define la organización de servicios; se crea como marco de la empresa con objetivos
   propios mínimos que cuelgan de controles comunes, igual que SOC 2 desde el GRC);
2. crea el programa (ISO 27001, TISAX AL2/AL3, NIS2, IEC 62443-4-1 y SOC 1) si no existe;
3. rellena la **declaración de aplicabilidad inicial** con justificación (por dominio, más la
   cobertura medida del producto) y las exclusiones motivadas;
4. aporta la **evidencia automática de cobertura** de cada control que el producto ya cubre: enlace
   al código o la documentación con su SHA-256 en el momento de crearla;
5. crea el proyecto del programa y una **tarea por carencia pendiente** con su descripción,
   enlazada a sus controles.

Los datos (objetivos, SOC 1, justificaciones, cobertura y carencias) están en
`app/data/certificaciones/contecflow_proveedor.yaml`. Las filas cubiertas quedan «en curso», no
«implantadas»: implantar y dar por eficaz lo hacen personas distintas (SoD del módulo).

`avisar_vulnerabilidad` (solo superadmin): aviso de seguridad a los administradores de todas las
empresas activas (carencia «aviso a clientes de vulnerabilidades»), auditado.
"""
from __future__ import annotations
from app.db.buscar_texto import empieza_por
import logging

import hashlib
import json
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.models.certificaciones import (
    CertAplicabilidad, CertControl, CertControlTarea, CertCorrespondencia, CertEvidencia, CertMarco, CertPrograma,
)
from app.services.certificaciones import catalogo, programas
from app.services.certificaciones.comun import auditar, dump, hoy, json_de, org_de
from app.services.certificaciones.contecflow_proveedor_datos import datos
from app.db.contexto_de_tenant import con_empresa
from app.models.mfa import Organization
from app.models.project import Project
from app.models.task import Task, TaskPriority, TaskStatus
from app.models.user import User, UserOrganizationMembership, UserRole
from app.services.numbering import next_numbered_code
from app.services.textos_de_salida import texto

PLANTILLA = "contecflow_proveedor"
RAIZ_REPO = Path(__file__).resolve().parents[3]
TITULO_COBERTURA = "Cobertura del producto"
PREFIJO_TAREA = "Carencia contecflow"
GRAVEDADES = ("baja", "media", "alta", "critica")


# ── SOC 1 ───────────────────────────────────────────────────────────────────

def asegurar_soc1(db: Session, org: str, d: Optional[dict] = None) -> CertMarco:
    """Marco `soc1` de la empresa con sus objetivos de control (idempotente; no lo pisa la semilla)."""
    d = d or datos()
    s = d["soc1"]
    m = db.query(CertMarco).filter(CertMarco.organization_id == org, CertMarco.clave == s["marco"]["clave"]).first()
    if m is None:
        mm = s["marco"]
        m = CertMarco(organization_id=org, clave=mm["clave"], nombre=mm["nombre"], version=mm.get("version"),
                      publico=bool(mm.get("publico")), niveles=dump(mm.get("niveles") or []),
                      descripcion=(mm.get("descripcion") or "").strip(), sembrado=False)
        db.add(m)
        db.flush()
    controles = {c.clave_comun: c for c in db.query(CertControl).filter(CertControl.organization_id == org)}
    hay = {(r.id_control, r.control_id) for r in db.query(CertCorrespondencia).filter(
        CertCorrespondencia.organization_id == org, CertCorrespondencia.marco_id == m.id)}
    for obj in s["objetivos_de_control"]:
        for clave in obj["controles"]:
            c = controles.get(clave)
            if c is None or (obj["id"], c.id) in hay:
                continue
            # sembrado=False: la sincronización de la biblioteca no la retira (solo toca lo sembrado).
            db.add(CertCorrespondencia(organization_id=org, control_id=c.id, marco_id=m.id, id_control=obj["id"],
                                       id_semilla=obj["id"], nivel=None, version_marco=m.version, sembrado=False))
            hay.add((obj["id"], c.id))
    db.flush()
    return m


# ── Programa ────────────────────────────────────────────────────────────────

def programa_existente(db: Session, org: str) -> Optional[CertPrograma]:
    return db.query(CertPrograma).filter(CertPrograma.organization_id == org,
                                         CertPrograma.plantilla_clave == PLANTILLA).first()


def _huellas(rutas: list[str]) -> dict:
    salida = {}
    for r in rutas:
        p = (RAIZ_REPO / r).resolve()
        try:
            p.relative_to(RAIZ_REPO)
        except ValueError:
            continue
        if p.is_file():
            salida[r] = hashlib.sha256(p.read_bytes()).hexdigest()
        else:
            salida[r] = None  # no está en esta instalación (p. ej. documentación no desplegada)
    return salida


def _version_del_codigo() -> Optional[str]:
    try:
        import shutil
        import subprocess
        git = shutil.which("git")   # ruta completa (S607); sin git, no hay versión que leer
        if not git:
            return None
        r = subprocess.run([git, "describe", "--tags", "--always", "--dirty"], cwd=RAIZ_REPO,
                           capture_output=True, text=True, timeout=5)
        return r.stdout.strip() or None
    except Exception:
        logging.getLogger(__name__).debug("_version_del_codigo: excepcion ignorada", exc_info=True)
        return None


def _justificacion(d: dict, control: CertControl) -> str:
    base = (d.get("justificacion_por_dominio") or {}).get(control.dominio or "") or texto("cert.justificacion.aplica")
    cob = (d.get("cobertura") or {}).get(control.clave_comun)
    if cob:
        return texto("cert.justificacion.cobertura", base=base, estado=cob["estado"], nota=cob.get("nota", "")).strip()
    return texto("cert.justificacion.organizacion", base=base)


def _proyecto(db: Session, usuario, p: CertPrograma) -> str:
    if p.project_id:
        return p.project_id
    from app.services import numbering
    # import tardío: los tests sustituyen `get_runtime_str`
    from app.services.settings_service import get_runtime_str
    pr = Project(organization_id=p.organization_id,
                 code=numbering.next_numbered_code(db, "project", prefix=numbering.PREFIJO_PROYECTO, padding=4),
                 name=f"{p.codigo} · {p.nombre}: carencias del producto"[:255],
                 description="Carencias del producto medidas frente a la matriz del programa «contecflow como "
                             "proveedor» (docs/seguridad/ciclo_de_desarrollo_seguro.md §8).",
                 project_type=get_runtime_str(db, "DEFAULT_PROJECT_TYPE", p.organization_id),
                 pm_id=p.responsable_id, created_by=usuario.id)
    db.add(pr)
    db.flush()
    p.project_id = pr.id
    return pr.id


def _tareas(db: Session, usuario, p: CertPrograma, d: dict, filas_por_clave: dict) -> int:
    pendientes = [c for c in d.get("carencias") or [] if c.get("estado") == "pendiente"]
    if not pendientes:
        return 0
    project_id = _proyecto(db, usuario, p)
    creadas = 0
    for car in pendientes:
        titulo = f"{PREFIJO_TAREA}: {car['titulo']}"[:255]
        t = db.query(Task).filter(Task.organization_id == p.organization_id, Task.project_id == project_id,
                                  Task.title == titulo).first()
        if t is None:
            t = Task(organization_id=p.organization_id, project_id=project_id,
                     code=next_numbered_code(db, "task", prefix="TSK", padding=5), title=titulo,
                     description=(f"{(car.get('descripcion') or '').strip()}\n\nControles: "
                                  f"{', '.join(car.get('controles') or [])}\nTamaño: {car.get('tamano', '—')}\n"
                                  f"Origen: medición de carencias del programa {p.codigo} (clave {car['clave']})."),
                     assignee_id=p.responsable_id, status=TaskStatus.todo,
                     priority=TaskPriority.high if car.get("tamano") == "grande" else TaskPriority.medium,
                     created_by=usuario.id)
            db.add(t)
            db.flush()
            creadas += 1
        for clave in car.get("controles") or []:
            f = filas_por_clave.get(clave)
            if f is None:
                continue
            if db.query(CertControlTarea.id).filter(CertControlTarea.aplicabilidad_id == f.id,
                                                    CertControlTarea.task_id == t.id).first() is None:
                db.add(CertControlTarea(organization_id=p.organization_id, aplicabilidad_id=f.id, task_id=t.id))
    db.flush()
    return creadas


def crear(db: Session, usuario) -> dict:
    """Crea (o completa) el programa «contecflow como proveedor». Idempotente. Audita y confirma."""
    org = org_de(usuario)
    catalogo.asegurar_sembrado(db, org)
    d = datos()
    asegurar_soc1(db, org, d)
    p = programa_existente(db, org)
    nuevo = p is None
    if nuevo:
        prog = d["programa"]
        p = programas.crear(db, usuario, {"nombre": prog["nombre"], "descripcion": " ".join(prog["descripcion"].split()),
                                          "alcance": prog.get("alcance"), "objetivos": prog["objetivos"],
                                          "plantilla_clave": PLANTILLA,
                                          "parametros": {"origen": "contecflow_proveedor.yaml", "fecha_medicion": "2026-11-29"}},
                            confirmar=False)
    else:
        programas.poblar_aplicabilidad(db, p)
    controles = {c.id: c for c in db.query(CertControl).filter(CertControl.organization_id == org)}
    filas = db.query(CertAplicabilidad).filter(CertAplicabilidad.programa_id == p.id, CertAplicabilidad.sede == "").all()
    filas_por_clave = {controles[f.control_id].clave_comun: f for f in filas if f.control_id in controles}
    no_aplica = d.get("no_aplica") or {}
    cobertura = d.get("cobertura") or {}
    version = _version_del_codigo()
    resumen = {"filas": len(filas), "justificadas": 0, "excluidas": 0, "evidencias": 0,
               "cubiertas": 0, "implementadas": 0, "parciales": 0}
    for clave, f in filas_por_clave.items():
        c = controles[f.control_id]
        if clave in no_aplica and f.aplica and not f.justificacion:
            f.aplica = False
            f.justificacion = " ".join(str(no_aplica[clave]).split())
            resumen["excluidas"] += 1
        elif not f.justificacion:
            f.justificacion = _justificacion(d, c)
            resumen["justificadas"] += 1
        cob = cobertura.get(clave)
        if not cob or not f.aplica:
            continue
        resumen[{"cubierto": "cubiertas", "implementado": "implementadas"}.get(cob["estado"], "parciales")] += 1
        if f.estado == "pendiente":
            f.estado = "en_curso"
        f.ultima_revision = hoy()
        ya = db.query(CertEvidencia.id).filter(CertEvidencia.aplicabilidad_id == f.id,
                                              empieza_por(CertEvidencia.titulo, TITULO_COBERTURA)).first()
        if ya is not None:
            continue
        contenido = {"control": clave, "estado": cob["estado"], "nota": cob.get("nota"),
                     "evidencia": _huellas(cob.get("evidencia") or []), "version_codigo": version,
                     "medido_el": "2026-11-29"}
        texto = json.dumps(contenido, sort_keys=True, ensure_ascii=False)
        rutas = cob.get("evidencia") or []
        db.add(CertEvidencia(organization_id=org, programa_id=p.id, aplicabilidad_id=f.id, control_id=c.id,
                             titulo=f"{TITULO_COBERTURA}: {cob['estado']}"[:300], tipo="enlace", origen="sistema",
                             uri=rutas[0] if rutas else None, contenido=texto,
                             sha256=hashlib.sha256(texto.encode("utf-8")).hexdigest(), valida_desde=hoy(),
                             creado_por=usuario.id))
        resumen["evidencias"] += 1
    tareas = _tareas(db, usuario, p, d, filas_por_clave)
    resumen["tareas_creadas"] = tareas
    auditar(db, usuario, "GENERATE", "programa", p.id, p.codigo,
            meta={"origen": PLANTILLA, "nuevo": nuevo, **resumen})
    db.commit()
    return {"programa": programas.serializar(db, p, detalle=True), "nuevo": nuevo, "resumen": resumen,
            "carencias": carencias()}


def carencias() -> list[dict]:
    """Tabla de carencias del producto (cubierta / implementada / pendiente) con sus controles."""
    return [{"clave": c["clave"], "titulo": c["titulo"], "estado": c["estado"], "tamano": c.get("tamano"),
             "controles": c.get("controles") or [], "descripcion": " ".join((c.get("descripcion") or "").split())}
            for c in datos().get("carencias") or []]


# ── Aviso de seguridad a clientes ───────────────────────────────────────────

def avisar_vulnerabilidad(db: Session, usuario, datos_aviso: dict) -> dict:
    """Aviso de seguridad a los administradores de todas las empresas activas (solo superadmin)."""
    if not getattr(usuario, "is_superadmin", False):
        raise error(403, "solo_superadmin")
    titulo = (datos_aviso.get("titulo") or "").strip()
    if not titulo:
        raise error(422, "cert_campo_no_valido", campo="titulo")
    gravedad = datos_aviso.get("gravedad") or "media"
    if gravedad not in GRAVEDADES:
        raise error(422, "cert_campo_no_valido", campo="gravedad")
    descripcion = (datos_aviso.get("descripcion") or "").strip()
    corregida = (datos_aviso.get("version_corregida") or "").strip()
    referencia = (datos_aviso.get("referencia") or "").strip()  # CVE, GHSA o id propio
    cuerpo = "\n".join(x for x in [f"Gravedad: {gravedad}", descripcion,
                                   f"Corregida en: {corregida}" if corregida else "",
                                   f"Referencia: {referencia}" if referencia else ""] if x)
    # import tardío: los tests sustituyen `notify_user`
    from app.services.notifications import notify_user
    empresas = destinatarios = 0
    for o in db.query(Organization).filter(Organization.is_active.is_(True)).all():
        with con_empresa(db, o.id):
            miembros = db.query(UserOrganizationMembership.user_id).filter(
                UserOrganizationMembership.organization_id == o.id).subquery()
            admins = db.query(User).filter(User.is_active.is_(True), User.role == UserRole.admin,
                                           (User.organization_id == o.id) | User.id.in_(miembros)).all()
            for u in admins:
                notify_user(db, u.id, "aviso_seguridad", f"Aviso de seguridad de contecflow: {titulo}"[:255],
                            cuerpo[:2000], resource="aviso_seguridad", resource_id=referencia or None,
                            action_url="/certificaciones")
                destinatarios += 1
            db.flush()  # dentro de la empresa: el sellado pone su organization_id a los avisos
            empresas += 1
    auditar(db, usuario, "NOTIFY", "aviso_seguridad", referencia or None, titulo,
            despues={"gravedad": gravedad, "version_corregida": corregida, "referencia": referencia},
            meta={"empresas": empresas, "destinatarios": destinatarios})
    db.commit()
    return {"empresas": empresas, "destinatarios": destinatarios}


def estado(db: Session, usuario) -> dict:
    """¿Existe ya el programa en la empresa? (para el botón)."""
    org = org_de(usuario)
    p = programa_existente(db, org)
    return {"existe": p is not None, "programa_id": p.id if p else None, "codigo": p.codigo if p else None,
            "carencias": carencias(), "objetivos": json_de(p.objetivos, []) if p else datos()["programa"]["objetivos"]}
