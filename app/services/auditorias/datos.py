"""Auditorías F0: acceso a datos mínimo (sobre las tablas `aud_*`, ambos orígenes).

Lo justo para que las fases siguientes construyan encima sin tocar el modelo:
configuración por empresa, códigos únicos por empresa, árbol de ámbitos (con enlace
a entidades existentes, D4), y lectura de auditorías, hallazgos y acciones de los
dos orígenes (`auditorias` y `certificacion`). La ejecución, la puntuación, la
planificación y la API son de F1–F3.
"""
from __future__ import annotations

from app.db.buscar_texto import empieza_por
import uuid
from typing import Optional

from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.models.auditorias import (
    NIVELES_DE_AMBITO, OBJETOS_DE_AMBITO, AudAccion, AudAmbito, AudAuditoria, AudConfiguracion, AudHallazgo,
)
from app.services.auditorias.comun import auditar, org_de, propio

#: Valores por defecto de la configuración (los mismos que el modelo).
DEFECTOS = {"proyecto_acciones_id": None, "dias_verificacion_eficacia": 30, "ubicacion_permitida": False,
            "fotos_max": 10, "foto_max_kb": 2048, "firma_exigida": False, "independencia_por_defecto": True,
            "disenador_no_publica": False, "ia_activada": False, "borrar_local_al_salir": True,
            "planificador_activo": True, "escalado_activo": True,
            "dias_copia_local": 7, "dias_descarga": 7,
            # F5 (docs/AUDITORIAS.md §14): faltaban aquí; sin fila de configuración, conceder un acceso o leer la
            # configuración de externos daba 500 (KeyError). Los mismos valores que el modelo y la migración 236.
            "externos_codigo": False, "externos_max_dias": 30, "externos_intentos_max": 5,
            # En campo (migración 274, PENDIENTE 37; docs/AUDITORIAS.md §17).
            "video_max_kb": 51200, "in_situ_si_rojo": False, "in_situ_dias": 30}

#: Prefijos de código por modelo (únicos por empresa en los DOS orígenes).
PREFIJOS = {"AudAuditoria": "AUD", "AudHallazgo": "HAL", "AudPrograma": "PRA", "AudPlan": "PLA"}


def config(db: Session, org: str) -> AudConfiguracion:
    """La configuración de la empresa; sin fila, una en memoria con los valores por defecto (no se guarda)."""
    c = db.query(AudConfiguracion).filter(AudConfiguracion.organization_id == org).first()
    return c if c is not None else AudConfiguracion(organization_id=org, **DEFECTOS)


def config_para_guardar(db: Session, org: str) -> AudConfiguracion:
    """La configuración de la empresa para modificarla: sin fila, la crea con los valores por defecto.

    Única alta de la fila (antes repetida en cada `guardar_configuracion`: IA, externos, planificación y
    sin conexión); quien llama cambia los campos, audita y hace el commit.
    """
    c = db.query(AudConfiguracion).filter(AudConfiguracion.organization_id == org).first()
    if c is None:
        c = AudConfiguracion(organization_id=org, **DEFECTOS)
        db.add(c)
    return c


def siguiente_codigo(db: Session, modelo, org: str, prefijo: Optional[str] = None) -> str:
    """PREFIJO-0001 por empresa con la numeración COMÚN (`numbering.siguiente_codigo`, docs/NUMERACION.md).

    La secuencia (por empresa y entidad `auditorias_<prefijo>`) arranca en el mayor código ya usado por la
    empresa en TODA la tabla y salta los ocupados (antes se contaban las filas y se sumaba uno, que repetía códigos tras un borrado).
    Se usa la clase base (`AudAuditoria`, `AudHallazgo`): la subclase de Certificaciones solo ve sus filas y
    daría códigos que chocan con el único (empresa, código), común a los dos orígenes.
    """
    from app.db.session import sin_filtro_de_tenant
    from app.services.numbering import maximo_numerico, siguiente_codigo as numerar
    base = modelo.__mro__[0]
    for clase in modelo.__mro__:
        if getattr(clase, "__tablename__", None) and "__tablename__" in clase.__dict__:
            base = clase
            break
    prefijo = prefijo or PREFIJOS[base.__name__]

    def _filas():
        # Sin el filtro polimórfico ni el de sesión: la empresa se nombra explícitamente.
        with sin_filtro_de_tenant(db):
            return db.query(base.codigo).filter(base.organization_id == org,
                                                empieza_por(base.codigo, f"{prefijo}-")).all()

    def _maximo() -> int:
        return maximo_numerico(c for (c,) in _filas())

    def _existe(codigo: str) -> bool:
        with sin_filtro_de_tenant(db):
            return db.query(base.id).filter(base.organization_id == org, base.codigo == codigo).first() is not None

    return numerar(db, f"auditorias_{prefijo.lower()}", prefijo=f"{prefijo}-", relleno=4, org_id=org,
                   maximo_existente=_maximo, existe=_existe)


# ── Ámbitos (árbol de lo auditado) ───────────────────────────────────────────

def crear_ambito(db: Session, usuario, datos: dict) -> AudAmbito:
    """Nodo nuevo del árbol (ruta materializada). Puede apuntar a una entidad existente (D4)."""
    org = org_de(usuario)
    nombre = (datos.get("nombre") or "").strip()
    if not nombre:
        raise error(422, "aud_campo_no_valido", campo="nombre")
    nivel = datos.get("nivel") or "area"
    if nivel not in NIVELES_DE_AMBITO:
        raise error(422, "aud_campo_no_valido", campo="nivel")
    objeto_tipo = datos.get("objeto_tipo")
    if objeto_tipo and (objeto_tipo not in OBJETOS_DE_AMBITO or not datos.get("objeto_id")):
        raise error(422, "aud_campo_no_valido", campo="objeto_tipo")
    padre = propio(db, AudAmbito, datos["padre_id"], usuario, "ambito") if datos.get("padre_id") else None
    nuevo = str(uuid.uuid4())
    a = AudAmbito(id=nuevo, organization_id=org, padre_id=padre.id if padre else None, codigo=datos.get("codigo"),
                  nombre=nombre[:200], nivel=nivel, ruta=f"{padre.ruta if padre else '/'}{nuevo}/",
                  profundidad=(padre.profundidad + 1) if padre else 0, responsable_id=datos.get("responsable_id"),
                  objeto_tipo=objeto_tipo, objeto_id=datos.get("objeto_id") if objeto_tipo else None,
                  created_by=usuario.id)
    db.add(a)
    db.flush()
    auditar(db, usuario, "CREATE", "ambito", a.id, a.nombre, despues={"nivel": nivel, "padre": a.padre_id})
    return a


def arbol(db: Session, usuario, *, solo_activos: bool = True) -> list[dict]:
    org = org_de(usuario)
    q = db.query(AudAmbito).filter(AudAmbito.organization_id == org)
    if solo_activos:
        q = q.filter(AudAmbito.activo.is_(True))
    return [{"id": a.id, "padre_id": a.padre_id, "codigo": a.codigo, "nombre": a.nombre, "nivel": a.nivel,
             "profundidad": a.profundidad, "responsable_id": a.responsable_id, "objeto_tipo": a.objeto_tipo,
             "objeto_id": a.objeto_id} for a in q.order_by(AudAmbito.ruta).all()]


def descendientes(db: Session, org: str, ambito: AudAmbito) -> list[str]:
    return [i for (i,) in db.query(AudAmbito.id).filter(AudAmbito.organization_id == org,
                                                       empieza_por(AudAmbito.ruta, ambito.ruta))]


# ── Lectura de auditorías, hallazgos y acciones (ambos orígenes) ─────────────

def resumen(a: AudAuditoria) -> dict:
    return {"id": a.id, "codigo": a.codigo, "origen": a.origen, "tipo": a.tipo, "titulo": a.titulo,
            "estado": a.estado, "programa_cert_id": a.programa_cert_id, "programa_aud_id": a.programa_aud_id,
            "plan_id": a.plan_id, "ambito_id": a.ambito_id, "nivel_lpa": a.nivel_lpa,
            "fecha_prevista": a.fecha_prevista.isoformat() if a.fecha_prevista else None,
            "fecha_inicio": a.fecha_inicio.isoformat() if a.fecha_inicio else None,
            "fecha_fin": a.fecha_fin.isoformat() if a.fecha_fin else None, "nota": a.nota, "semaforo": a.semaforo,
            "conclusion": a.conclusion, "auditor_usuario_id": a.auditor_usuario_id,
            "auditor_externo_id": a.auditor_externo_id, "responsable_id": a.responsable_id}


def listar_auditorias(db: Session, usuario, *, tipo: Optional[str] = None, estado: Optional[str] = None,
                      origen: Optional[str] = None, ambito_id: Optional[str] = None) -> list[dict]:
    org = org_de(usuario)
    q = db.query(AudAuditoria).filter(AudAuditoria.organization_id == org)
    if tipo:
        q = q.filter(AudAuditoria.tipo == tipo)
    if estado:
        q = q.filter(AudAuditoria.estado == estado)
    if origen:
        q = q.filter(AudAuditoria.origen == origen)
    if ambito_id:
        q = q.filter(AudAuditoria.ambito_id == ambito_id)
    return [resumen(a) for a in q.order_by(AudAuditoria.created_at.desc()).all()]


def obtener(db: Session, usuario, auditoria_id: str) -> AudAuditoria:
    return propio(db, AudAuditoria, auditoria_id, usuario, "auditoria")


def hallazgos(db: Session, usuario, *, auditoria_id: Optional[str] = None, solo_abiertos: bool = False) -> list:
    org = org_de(usuario)
    q = db.query(AudHallazgo).filter(AudHallazgo.organization_id == org)
    if auditoria_id:
        q = q.filter(AudHallazgo.auditoria_id == auditoria_id)
    if solo_abiertos:
        q = q.filter(AudHallazgo.estado != "cerrado")
    return q.order_by(AudHallazgo.created_at.desc()).all()


def acciones(db: Session, usuario, *, hallazgo_id: Optional[str] = None) -> list:
    org = org_de(usuario)
    q = db.query(AudAccion).filter(AudAccion.organization_id == org)
    if hallazgo_id:
        q = q.filter(AudAccion.hallazgo_id == hallazgo_id)
    return q.order_by(AudAccion.fecha_limite.asc().nullslast()).all()
