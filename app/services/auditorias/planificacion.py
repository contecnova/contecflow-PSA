"""Auditorías F3: programas anuales, planes recurrentes, generación, calendario y cumplimiento (docs/AUDITORIAS.md §12).

- **Programa** (`aud_programas`, ISO 19011, proceso BPM `audit_program`): `borrador → aprobado → en_curso →
  cerrado` (y `aprobado → borrador` para corregir). Sus planes solo generan auditorías con el programa aprobado o
  en curso; al generar la primera pasa a `en_curso`. Código `PRA-` por la numeración común.
- **Plan** (`aud_planes`): tipo de la empresa, plantilla (o la del tipo), ámbitos del árbol (sede › planta › área ›
  línea › puesto), recurrencia RRULE (`recurrencia.py`; sin regla, la del nivel LPA), ventana para hacerla, aviso
  previo y antelación (días, por plan: nada fijo), nivel LPA, auditores y estrategia de asignación (`fija`,
  `rotacion`, `aleatoria`, `por_carga`) y, para LPA, banco de preguntas con `n` preguntas por auditoría
  (`aleatoria` o `rotativa`, `lpa.py`). Código `PLA-` por la numeración común.
- **Generar** (`generar_plan`): una auditoría por ocurrencia y ámbito dentro de la antelación; la clave
  `<plan>:<fecha>:<ámbito>` es única por empresa (migración 231), así que dos planificadores a la vez no duplican.
  Asignación: candidatos del plan (o, en LPA sin auditores, las personas del rol del nivel), sin ausencias
  aprobadas ese día y, si el tipo exige independencia (D14), nunca el responsable del ámbito. Lo genera la tarea
  periódica `auditorias_planificar` (beat / APScheduler; nunca un hilo de la API) o «Generar ahora».
- **Calendario**: auditorías generadas en el rango más las ocurrencias futuras aún no generadas (virtuales).
- **Cumplimiento**: hechas (a tiempo o tarde), vencidas y pendientes, por plan, tipo, nivel LPA o programa.

Todo por empresa (fila ajena = 404) y en la auditoría encadenada (recurso `auditorias`, entidades `programa`,
`plan`, `auditoria`); lo que hace el planificador, con actor «sistema».
"""
from __future__ import annotations

import logging
import random
from datetime import date, datetime, timedelta
from typing import Optional

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, lazyload

from app.core.codigos_de_error import error
from app.db.precarga import precargar
from app.models.auditorias import (
    ESTRATEGIAS, ORIGEN_MODULO, SELECCIONES_DE_BANCO, AudAmbito, AudAuditoria, AudNivelLpa, AudPlan, AudPrograma, AudTipo,
)
from app.models.formularios import FrmBanco, FrmPlantilla
from app.services.auditorias import catalogo, recurrencia
from app.services.auditorias.comun import (
    auditar, auditar_sistema, avisar, exigir_segregacion, nombre_de, org_de, org_o_nada, propio, puede, regla_activa,
    usuario_de_la_empresa,
)
from app.services.auditorias.datos import config, siguiente_codigo
from app.services.formato_regional import idioma as idioma_de  # PENDIENTE 64: empresa → instalación
from app.core.constantes import MAX_LISTA_SIN_PAGINAR
from app.core.paginacion import avisar_si_tope
from app.core.config import settings

logger = logging.getLogger("contecflow.auditorias")

ESTADOS_PROGRAMA = ("borrador", "aprobado", "en_curso", "cerrado")
TRANSICIONES_PROGRAMA = {"borrador": ("aprobado",), "aprobado": ("en_curso", "borrador", "cerrado"),
                         "en_curso": ("cerrado",), "cerrado": ()}
#: Programas cuyos planes generan auditorías.
PROGRAMA_ACTIVO = ("aprobado", "en_curso")
#: Estados de auditoría que cuentan como hecha (enviada o más allá) y los que aún están abiertos.
HECHAS = ("enviada", "en_revision", "informe", "cerrada")
ABIERTAS = ("planificada", "asignada", "en_curso")
#: Límites de lo que se guarda (no son reglas de negocio).
LIMITES = {"ventana_dias": 366, "aviso_dias": 90, "antelacion_dias": 366, "banco_preguntas": 50, "auditores": 100,
           "ambitos": 500, "rango_dias": 400}
URL = "/auditorias/{id}"
_AZAR = random.SystemRandom()


def ahora() -> datetime:
    from app.core.timeutil import utcnow_aware  # PENDIENTE 146: un único reloj
    return utcnow_aware()


def hoy() -> date:
    from app.core import timeutil
    return timeutil.today()


def _iso(v) -> Optional[str]:
    return v.isoformat() if v is not None else None


def _fecha(v, campo: str) -> Optional[date]:
    from app.services.auditorias.nucleo import fecha
    return fecha(v, campo)


def _entero(datos: dict, campo: str, minimo: int, maximo: int, defecto=None):
    v = datos.get(campo, defecto)
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, int) or not minimo <= v <= maximo:
        raise error(422, "aud_campo_no_valido", campo=campo)
    return v


# ── Programas ────────────────────────────────────────────────────────────────

def ser_programa(db: Session, p: AudPrograma, *, con_planes: bool = False) -> dict:
    org = p.organization_id
    n_planes = db.query(func.count(AudPlan.id)).filter(AudPlan.organization_id == org,
                                                       AudPlan.programa_id == p.id).scalar() or 0
    estados = dict(db.query(AudAuditoria.estado, func.count(AudAuditoria.id))
                   .filter(AudAuditoria.organization_id == org, AudAuditoria.programa_aud_id == p.id)
                   .group_by(AudAuditoria.estado).all())
    d = {"id": p.id, "codigo": p.codigo, "nombre": p.nombre, "anio": p.anio, "objetivos": p.objetivos,
         "riesgos": p.riesgos, "alcance": p.alcance, "responsable_id": p.responsable_id,
         "responsable": nombre_de(db, p.responsable_id), "estado": p.estado, "aprobado_por": nombre_de(db, p.aprobado_por),
         "aprobado_en": _iso(p.aprobado_en), "planes": n_planes, "auditorias": sum(estados.values()),
         "hechas": sum(n for e, n in estados.items() if e in HECHAS),
         "transiciones": list(TRANSICIONES_PROGRAMA.get(p.estado, ()))}
    if con_planes:
        planes = db.query(AudPlan).filter(AudPlan.organization_id == org, AudPlan.programa_id == p.id) \
            .order_by(AudPlan.codigo).all()
        d["lista_planes"] = ser_planes(db, planes)
    return d


def listar_programas(db: Session, usuario, *, anio: Optional[int] = None) -> list[dict]:
    org = org_o_nada(usuario)
    if not org:
        return []
    q = db.query(AudPrograma).filter(AudPrograma.organization_id == org)
    if anio:
        q = q.filter(AudPrograma.anio == anio)
    return [ser_programa(db, p) for p in q.order_by(AudPrograma.anio.desc().nullslast(), AudPrograma.codigo).all()]


def ver_programa(db: Session, usuario, programa_id: str) -> dict:
    return ser_programa(db, propio(db, AudPrograma, programa_id, usuario, "programa"), con_planes=True)


def _aplicar_programa(db: Session, p: AudPrograma, datos: dict) -> None:
    if "nombre" in datos:
        nombre = (datos.get("nombre") or "").strip()
        if not nombre:
            raise error(422, "aud_campo_no_valido", campo="nombre")
        p.nombre = nombre[:300]
    if "anio" in datos:
        p.anio = _entero(datos, "anio", 2000, 2100)
    for k in ("objetivos", "riesgos", "alcance"):
        if k in datos:
            setattr(p, k, (str(datos[k]).strip()[:20000] or None) if datos[k] is not None else None)
    if "responsable_id" in datos:
        p.responsable_id = usuario_de_la_empresa(db, p.organization_id, datos["responsable_id"], "responsable_id")


def crear_programa(db: Session, usuario, datos: dict) -> dict:
    org = org_de(usuario)
    if not (datos.get("nombre") or "").strip():
        raise error(422, "aud_campo_no_valido", campo="nombre")
    p = AudPrograma(organization_id=org, codigo=siguiente_codigo(db, AudPrograma, org), nombre="-",
                    estado="borrador", created_by=usuario.id, responsable_id=usuario.id)
    _aplicar_programa(db, p, datos)
    db.add(p)
    db.flush()
    auditar(db, usuario, "CREATE", "programa", p.id, p.codigo, despues={"anio": p.anio, "estado": p.estado})
    db.commit()
    return ser_programa(db, p, con_planes=True)


def editar_programa(db: Session, usuario, programa_id: str, datos: dict) -> dict:
    p = propio(db, AudPrograma, programa_id, usuario, "programa")
    if p.estado == "cerrado":
        raise error(409, "aud_estado_no_permite", estado=p.estado)
    antes = {"nombre": p.nombre, "anio": p.anio, "responsable": p.responsable_id}
    _aplicar_programa(db, p, datos)
    auditar(db, usuario, "UPDATE", "programa", p.id, p.codigo, antes=antes,
            despues={"nombre": p.nombre, "anio": p.anio, "responsable": p.responsable_id})
    db.commit()
    return ser_programa(db, p, con_planes=True)


def cambiar_estado_programa(db: Session, usuario, programa_id: str, estado: str) -> dict:
    """Aprobar, poner en curso, cerrar o devolver a borrador (BPM `audit_program`)."""
    p = propio(db, AudPrograma, programa_id, usuario, "programa")
    if estado not in TRANSICIONES_PROGRAMA.get(p.estado, ()):
        raise error(409, "aud_transicion_no_permitida", desde=p.estado, hasta=str(estado))
    if estado == "aprobado" and p.created_by and regla_activa(db, p.organization_id, "proponer_programa",
                                                               "aprobar_programa"):
        # F6 (§15.4): quien propuso el programa (lo creó) no lo aprueba; queda registrado en grc_sod_violations.
        exigir_segregacion(db, usuario, p.created_by, "proponer_programa", "aprobar_programa", "programa", p.id)
    antes = p.estado
    p.estado = estado
    if estado == "aprobado":
        p.aprobado_por, p.aprobado_en = usuario.id, ahora()
    elif estado == "borrador":
        p.aprobado_por = p.aprobado_en = None
    accion = {"aprobado": "APPROVE", "cerrado": "CLOSE"}.get(estado, "UPDATE")
    auditar(db, usuario, accion, "programa", p.id, p.codigo, antes={"estado": antes}, despues={"estado": estado})
    db.commit()
    return ser_programa(db, p, con_planes=True)


# ── Planes ───────────────────────────────────────────────────────────────────

def inicio_de(db: Session, plan: AudPlan) -> date:
    """DTSTART de la regla: el 1 de enero del año del programa si lo tiene; si no, el día de alta del plan."""
    if plan.programa_id:
        prog = db.get(AudPrograma, plan.programa_id)
        if prog is not None and prog.anio:
            return date(prog.anio, 1, 1)
    alta = plan.created_at
    return alta.date() if isinstance(alta, datetime) else (alta or hoy())


def regla_de(db: Session, plan: AudPlan) -> Optional[str]:
    """La RRULE del plan o, si no tiene, la frecuencia de su nivel LPA."""
    if plan.rrule:
        return plan.rrule
    if plan.nivel_lpa is not None:
        n = nivel(db, plan.organization_id, plan.nivel_lpa)
        if n is not None and n.frecuencia:
            return n.frecuencia
    return None


def nivel(db: Session, org: str, numero: Optional[int]) -> Optional[AudNivelLpa]:
    if numero is None:
        return None
    return db.query(AudNivelLpa).filter(AudNivelLpa.organization_id == org, AudNivelLpa.nivel == numero).first()


def ser_planes(db: Session, planes: list[AudPlan]) -> list[dict]:
    """Una lista de planes con sus tipos, ámbitos, programas y personas en una consulta de cada (PENDIENTE 89)."""
    if not planes:
        return []
    from app.models.user import User
    tipos = {t.clave: t for t in db.query(AudTipo).filter(AudTipo.organization_id == planes[0].organization_id)}
    ambitos = {a.id: a for a in precargar(db, AudAmbito, (i for p in planes for i in (p.ambito_ids or [])))}
    _fichas = [precargar(db, AudPrograma, (p.programa_id for p in planes)),
               precargar(db, User, (i for p in planes for i in (p.auditores or [])), lazyload("*"))]
    return [ser_plan(db, p, tipos=tipos, ambitos=ambitos) for p in planes]


def _ambitos_de(db: Session, plan: AudPlan, cargados: Optional[dict]) -> dict:
    """{id: nombre} de los ámbitos del plan que son de su empresa."""
    if not plan.ambito_ids:
        return {}
    filas = [cargados[i] for i in plan.ambito_ids if i in cargados] if cargados is not None else \
        db.query(AudAmbito).filter(AudAmbito.organization_id == plan.organization_id, AudAmbito.id.in_(plan.ambito_ids))
    return {a.id: a.nombre for a in filas if a.organization_id == plan.organization_id}


def ser_plan(db: Session, plan: AudPlan, *, proximas: int = 5, tipos: Optional[dict] = None,
             ambitos: Optional[dict] = None) -> dict:
    t = tipos.get(plan.tipo) if tipos is not None else catalogo.tipo(db, plan.organization_id, plan.tipo)
    regla = regla_de(db, plan)
    fechas: list[str] = []
    if regla and plan.activo:
        try:
            desde = hoy()
            fechas = [f.isoformat() for f in recurrencia.ocurrencias(regla, inicio_de(db, plan), desde + timedelta(days=settings.AUDITORIAS_PLAN_HORIZONTE_DIAS),
                                                                     desde=desde, maximo=proximas)]
        except Exception:      # una regla antigua no válida no rompe la lista
            logger.debug("Auditorías: regla no válida en el plan %s", plan.codigo, exc_info=True)
            fechas = []
    ambitos = _ambitos_de(db, plan, ambitos)
    return {"id": plan.id, "codigo": plan.codigo, "nombre": plan.nombre, "tipo": plan.tipo,
            "tipo_nombres": (t.nombres if t else None) or {}, "plantilla_id": plan.plantilla_id,
            "programa_id": plan.programa_id, "ambito_ids": plan.ambito_ids or [],
            "ambitos": [ambitos.get(i) or i for i in (plan.ambito_ids or [])], "rrule": plan.rrule,
            "regla_efectiva": regla, "ventana_dias": plan.ventana_dias, "nivel_lpa": plan.nivel_lpa,
            "auditores": plan.auditores or [], "auditores_nombres": [nombre_de(db, u) for u in (plan.auditores or [])],
            "estrategia": plan.estrategia, "aviso_dias": plan.aviso_dias, "antelacion_dias": plan.antelacion_dias,
            "banco_clave": plan.banco_clave, "banco_preguntas": plan.banco_preguntas,
            "banco_seleccion": plan.banco_seleccion, "generado_hasta": _iso(plan.generado_hasta),
            "ultima_generacion": _iso(plan.ultima_generacion), "activo": bool(plan.activo), "proximas": fechas}


def listar_planes(db: Session, usuario, *, programa_id: Optional[str] = None, tipo: Optional[str] = None,
                  nivel_lpa: Optional[int] = None, activos: Optional[bool] = None) -> list[dict]:
    org = org_o_nada(usuario)
    if not org:
        return []
    q = db.query(AudPlan).filter(AudPlan.organization_id == org)
    if programa_id:
        q = q.filter(AudPlan.programa_id == programa_id)
    if tipo:
        q = q.filter(AudPlan.tipo == tipo)
    if nivel_lpa is not None:
        q = q.filter(AudPlan.nivel_lpa == nivel_lpa)
    if activos is not None:
        q = q.filter(AudPlan.activo.is_(bool(activos)))
    return ser_planes(db, q.order_by(AudPlan.codigo).all())


def ver_plan(db: Session, usuario, plan_id: str) -> dict:
    return ser_plan(db, propio(db, AudPlan, plan_id, usuario, "plan"), proximas=20)


def _plan_nombre(db: Session, usuario, plan: AudPlan, datos: dict) -> None:
    nombre = (datos.get("nombre") or "").strip()
    if not nombre:
        raise error(422, "aud_campo_no_valido", campo="nombre")
    plan.nombre = nombre[:300]


def _plan_tipo(db: Session, usuario, plan: AudPlan, datos: dict) -> None:
    org = plan.organization_id
    catalogo.asegurar_tipos(db, org)
    t = catalogo.tipo(db, org, datos.get("tipo") or "")
    if t is None or not t.activo:
        raise error(422, "aud_tipo_desconocido", tipo=datos.get("tipo") or "")
    plan.tipo = t.clave


def _plan_plantilla(db: Session, usuario, plan: AudPlan, datos: dict) -> None:
    pid = datos.get("plantilla_id")
    if pid:
        p = db.get(FrmPlantilla, pid)
        if p is None or p.organization_id != plan.organization_id:
            raise error(404, "no_encontrado", que="aud_plantilla")
        if p.uso != "auditoria":
            raise error(422, "aud_campo_no_valido", campo="plantilla_id")
    plan.plantilla_id = pid or None


def _plan_programa(db: Session, usuario, plan: AudPlan, datos: dict) -> None:
    prog_id = datos.get("programa_id")
    if prog_id:
        prog = propio(db, AudPrograma, prog_id, usuario, "programa")
        if prog.estado == "cerrado":
            raise error(409, "aud_estado_no_permite", estado=prog.estado)
    plan.programa_id = prog_id or None


def _plan_ambitos(db: Session, usuario, plan: AudPlan, datos: dict) -> None:
    ids = datos.get("ambito_ids") or []
    if not isinstance(ids, list) or len(ids) > LIMITES["ambitos"]:
        raise error(422, "aud_campo_no_valido", campo="ambito_ids")
    ids = list(dict.fromkeys(str(x) for x in ids if x))
    hay = {i for (i,) in db.query(AudAmbito.id).filter(AudAmbito.organization_id == plan.organization_id,
                                                       AudAmbito.id.in_(ids))} if ids else set()
    if set(ids) - hay:
        raise error(404, "no_encontrado", que="aud_ambito")
    plan.ambito_ids = ids or None


def _plan_nivel_lpa(db: Session, usuario, plan: AudPlan, datos: dict) -> None:
    n = _entero(datos, "nivel_lpa", 1, 20)
    if n is not None and nivel(db, plan.organization_id, n) is None:
        raise error(404, "no_encontrado", que="aud_nivel_lpa")
    plan.nivel_lpa = n


def _plan_rrule(db: Session, usuario, plan: AudPlan, datos: dict) -> None:
    plan.rrule = recurrencia.normalizar(datos.get("rrule"))


def _plan_dias(campo: str, defecto: int):
    """Aplicador de un plazo en días del plan (`ventana_dias`, `aviso_dias`, `antelacion_dias`)."""
    def aplicar(db: Session, usuario, plan: AudPlan, datos: dict) -> None:
        setattr(plan, campo, _entero(datos, campo, 0, LIMITES[campo], defecto) or 0)
    return aplicar


def _plan_auditores(db: Session, usuario, plan: AudPlan, datos: dict) -> None:
    lista = datos.get("auditores") or []
    if not isinstance(lista, list) or len(lista) > LIMITES["auditores"]:
        raise error(422, "aud_campo_no_valido", campo="auditores")
    plan.auditores = [usuario_de_la_empresa(db, plan.organization_id, u, "auditores")
                      for u in dict.fromkeys(lista) if u] or None


def _plan_estrategia(db: Session, usuario, plan: AudPlan, datos: dict) -> None:
    if datos.get("estrategia") not in ESTRATEGIAS:
        raise error(422, "aud_campo_no_valido", campo="estrategia")
    plan.estrategia = datos["estrategia"]


def _plan_banco_clave(db: Session, usuario, plan: AudPlan, datos: dict) -> None:
    clave = datos.get("banco_clave") or None
    if clave:
        b = db.query(FrmBanco).filter(FrmBanco.organization_id == plan.organization_id, FrmBanco.clave == clave).first()
        if b is None:
            raise error(404, "no_encontrado", que="aud_banco")
    plan.banco_clave = clave


def _plan_banco_preguntas(db: Session, usuario, plan: AudPlan, datos: dict) -> None:
    plan.banco_preguntas = _entero(datos, "banco_preguntas", 1, LIMITES["banco_preguntas"])


def _plan_banco_seleccion(db: Session, usuario, plan: AudPlan, datos: dict) -> None:
    sel = datos.get("banco_seleccion") or None
    if sel is not None and sel not in SELECCIONES_DE_BANCO:
        raise error(422, "aud_campo_no_valido", campo="banco_seleccion")
    plan.banco_seleccion = sel


def _plan_activo(db: Session, usuario, plan: AudPlan, datos: dict) -> None:
    plan.activo = bool(datos["activo"])


#: Campos editables del plan con su validación, en el orden en que se aplican (y en que fallan).
_CAMPOS_PLAN = (
    ("nombre", _plan_nombre), ("tipo", _plan_tipo), ("plantilla_id", _plan_plantilla),
    ("programa_id", _plan_programa), ("ambito_ids", _plan_ambitos), ("nivel_lpa", _plan_nivel_lpa),
    ("rrule", _plan_rrule), ("ventana_dias", _plan_dias("ventana_dias", 7)),
    ("aviso_dias", _plan_dias("aviso_dias", 2)), ("antelacion_dias", _plan_dias("antelacion_dias", 14)),
    ("auditores", _plan_auditores), ("estrategia", _plan_estrategia), ("banco_clave", _plan_banco_clave),
    ("banco_preguntas", _plan_banco_preguntas), ("banco_seleccion", _plan_banco_seleccion),
    ("activo", _plan_activo),
)


def _aplicar_plan(db: Session, usuario, plan: AudPlan, datos: dict) -> None:
    for campo, aplicar in _CAMPOS_PLAN:
        if campo in datos:
            aplicar(db, usuario, plan, datos)
    if plan.banco_clave and not plan.banco_preguntas:
        raise error(422, "aud_campo_no_valido", campo="banco_preguntas")
    if plan.banco_clave and not plan.banco_seleccion:
        plan.banco_seleccion = "aleatoria"
    if regla_de(db, plan) is None:
        raise error(422, "aud_plan_sin_recurrencia")


def crear_plan(db: Session, usuario, datos: dict) -> dict:
    org = org_de(usuario)
    if not datos.get("tipo"):
        raise error(422, "aud_campo_no_valido", campo="tipo")
    plan = AudPlan(organization_id=org, codigo=siguiente_codigo(db, AudPlan, org), nombre="-", tipo="",
                   estrategia="fija", ventana_dias=7, aviso_dias=2, antelacion_dias=14, rotacion_indice=0,
                   activo=True, created_by=usuario.id)
    _aplicar_plan(db, usuario, plan, {"nombre": datos.get("nombre") or "", **datos})
    db.add(plan)
    db.flush()
    auditar(db, usuario, "CREATE", "plan", plan.id, plan.codigo, despues=_foto(plan))
    db.commit()
    return ser_plan(db, plan, proximas=20)


def _foto(plan: AudPlan) -> dict:
    return {"tipo": plan.tipo, "rrule": plan.rrule, "nivel_lpa": plan.nivel_lpa, "ambitos": plan.ambito_ids,
            "auditores": plan.auditores, "estrategia": plan.estrategia, "banco": plan.banco_clave,
            "banco_preguntas": plan.banco_preguntas, "activo": bool(plan.activo)}


def editar_plan(db: Session, usuario, plan_id: str, datos: dict) -> dict:
    plan = propio(db, AudPlan, plan_id, usuario, "plan")
    antes = _foto(plan)
    _aplicar_plan(db, usuario, plan, datos)
    auditar(db, usuario, "UPDATE", "plan", plan.id, plan.codigo, antes=antes, despues=_foto(plan))
    db.commit()
    return ser_plan(db, plan, proximas=20)


def borrar_plan(db: Session, usuario, plan_id: str) -> dict:
    """Sin auditorías generadas se borra; con ellas se desactiva (las auditorías se conservan)."""
    plan = propio(db, AudPlan, plan_id, usuario, "plan")
    usadas = db.query(AudAuditoria.id).filter(AudAuditoria.organization_id == plan.organization_id,
                                              AudAuditoria.plan_id == plan.id).first() is not None
    if usadas:
        plan.activo = False
        auditar(db, usuario, "UPDATE", "plan", plan.id, plan.codigo, despues={"activo": False})
        db.commit()
        return {"borrado": False, "desactivado": True}
    auditar(db, usuario, "DELETE", "plan", plan.id, plan.codigo, antes=_foto(plan))
    db.delete(plan)
    db.commit()
    return {"borrado": True, "desactivado": False}


def previsualizar(db: Session, usuario, datos: dict) -> dict:
    """Las próximas fechas de una regla (para el editor) sin guardar nada."""
    org = org_de(usuario)
    regla = recurrencia.normalizar(datos.get("rrule"))
    if regla is None and datos.get("nivel_lpa") is not None:
        n = nivel(db, org, datos.get("nivel_lpa"))
        regla = n.frecuencia if n is not None else None
    if regla is None:
        raise error(422, "aud_plan_sin_recurrencia")
    inicio = _fecha(datos.get("inicio"), "inicio") or hoy()
    desde = max(inicio, hoy())
    n = _entero(datos, "n", 1, 100, 10) or 10
    fechas = recurrencia.ocurrencias(regla, inicio, desde + timedelta(days=LIMITES["rango_dias"] * 3), desde=desde,
                                     maximo=n)
    return {"regla": regla, "partes": recurrencia.describir(regla), "fechas": [f.isoformat() for f in fechas]}


# ── Asignación (D14: independencia por tipo; ausencias) ──────────────────────

def _ausentes(db: Session, org: str, usuarios: list[str], dia: date) -> set:
    """Quien tiene una ausencia aprobada ese día o está fuera (`away_from/away_until`)."""
    if not usuarios:
        return set()
    from app.models.resources import Absence, AbsenceStatus
    from app.models.user import User
    fuera = {u for (u,) in db.query(Absence.user_id).filter(
        Absence.organization_id == org, Absence.user_id.in_(usuarios), Absence.status == AbsenceStatus.approved,
        Absence.is_active.isnot(False), Absence.start_date <= dia, Absence.end_date >= dia)}
    for u in db.query(User).filter(User.id.in_(usuarios)).all():
        if getattr(u, "away_from", None) and getattr(u, "away_until", None) and u.away_from <= dia <= u.away_until:
            fuera.add(u.id)
        if u.is_active is False:
            fuera.add(u.id)
    return fuera


def candidatos(db: Session, plan: AudPlan) -> list[str]:
    """Los auditores del plan; en LPA sin auditores, las personas activas del rol del nivel (orden estable)."""
    if plan.auditores:
        return list(plan.auditores)
    n = nivel(db, plan.organization_id, plan.nivel_lpa)
    if n is None or not n.rol:
        return []
    from app.models.user import User
    return [u for (u,) in db.query(User.id).filter(User.organization_id == plan.organization_id,
                                                   User.role == n.rol, User.is_active.isnot(False))
            .order_by(User.id).limit(LIMITES["auditores"])]


def _independencia(db: Session, plan: AudPlan) -> bool:
    t = catalogo.tipo(db, plan.organization_id, plan.tipo)
    if t is not None:
        return bool(t.exige_independencia)
    return bool(config(db, plan.organization_id).independencia_por_defecto)


def elegir_auditor(db: Session, plan: AudPlan, dia: date, auditado_id: Optional[str]) -> Optional[str]:
    """Auditor de una ocurrencia según la estrategia del plan, sin ausentes y sin el auditado si el tipo exige
    independencia. Rotación: avanza el puntero del plan aunque alguien se salte (ausente o no independiente)."""
    lista = candidatos(db, plan)
    if not lista:
        return None
    excluidos = _ausentes(db, plan.organization_id, lista, dia)
    if auditado_id and _independencia(db, plan):
        excluidos.add(auditado_id)
    libres = [u for u in lista if u not in excluidos]
    if not libres:
        return None
    if plan.estrategia == "aleatoria":
        return _AZAR.choice(libres)
    if plan.estrategia == "por_carga":
        carga = dict(db.query(AudAuditoria.auditor_usuario_id, func.count(AudAuditoria.id))
                     .filter(AudAuditoria.organization_id == plan.organization_id,
                             AudAuditoria.auditor_usuario_id.in_(libres), AudAuditoria.estado.in_(ABIERTAS))
                     .group_by(AudAuditoria.auditor_usuario_id).all())
        return min(libres, key=lambda u: (carga.get(u, 0), lista.index(u)))
    if plan.estrategia == "rotacion":
        inicio = (plan.rotacion_indice or 0) % len(lista)
        for paso in range(len(lista)):
            i = (inicio + paso) % len(lista)
            if lista[i] in libres:
                plan.rotacion_indice = i + 1
                return lista[i]
        return None
    return libres[0]     # fija: el primero disponible


# ── Generación ───────────────────────────────────────────────────────────────

def _activo_para_generar(db: Session, plan: AudPlan) -> bool:
    if not plan.activo:
        return False
    if plan.programa_id:
        prog = db.get(AudPrograma, plan.programa_id)
        return prog is not None and prog.estado in PROGRAMA_ACTIVO
    return True


def generar_plan(db: Session, plan: AudPlan, *, hasta: Optional[date] = None, usuario=None) -> dict:
    """Crea las auditorías de las ocurrencias de `generado_hasta + 1` (u hoy) a `hoy + antelación` (o `hasta`).

    Idempotente: la clave `<plan>:<fecha>:<ámbito>` es única por empresa; si otro proceso la creó a la vez, se
    salta (punto de guardado). No confirma: lo hace quien llama (la tarea por empresa o la ruta)."""
    from app.services.auditorias import ejecucion
    org = plan.organization_id
    informe = {"plan": plan.codigo, "creadas": 0, "saltadas": 0, "sin_auditor": 0, "codigos": []}
    if not _activo_para_generar(db, plan):
        return informe
    regla = regla_de(db, plan)
    if not regla:
        return informe
    dia_hoy = hoy()
    limite = hasta or (dia_hoy + timedelta(days=plan.antelacion_dias or 0))
    desde = max(dia_hoy, (plan.generado_hasta + timedelta(days=1)) if plan.generado_hasta else dia_hoy)
    fechas = recurrencia.ocurrencias(regla, inicio_de(db, plan), limite, desde=desde)
    catalogo.asegurar_tipos(db, org)
    t = catalogo.tipo(db, org, plan.tipo)
    if t is None or not t.activo:
        return informe
    version = ejecucion._version_para(db, org, {"plantilla_id": plan.plantilla_id} if plan.plantilla_id else {}, t)
    ambitos = _ambitos_para_generar(db, plan)
    prog = db.get(AudPrograma, plan.programa_id) if plan.programa_id else None
    for dia in fechas:
        for amb in ambitos:
            _generar_ocurrencia(db, plan, t, version, prog, dia, amb, usuario, informe)
    if fechas or plan.generado_hasta is None or plan.generado_hasta < limite:
        plan.generado_hasta = max(limite, plan.generado_hasta or limite)
    plan.ultima_generacion = ahora()
    if prog is not None and prog.estado == "aprobado" and informe["creadas"]:
        prog.estado = "en_curso"
    return informe


def _ambitos_para_generar(db: Session, plan: AudPlan) -> list:
    """Los ámbitos activos y propios del plan; `[None]` si no tiene (una auditoría sin ámbito)."""
    org = plan.organization_id
    ambitos = [db.get(AudAmbito, i) for i in (plan.ambito_ids or [])] or [None]
    return [a for a in ambitos if a is None or (a.organization_id == org and a.activo)] or [None]


def _generar_ocurrencia(db: Session, plan: AudPlan, t, version, prog, dia: date, amb, usuario,
                        informe: dict) -> None:
    """Crea (si no existe ya su clave) la auditoría de una ocurrencia y un ámbito, la audita y avisa al auditor."""
    from app.services.auditorias import lpa
    org = plan.organization_id
    clave = f"{plan.id}:{dia.isoformat()}:{amb.id if amb else '-'}"
    if db.query(AudAuditoria.id).filter(AudAuditoria.organization_id == org,
                                        AudAuditoria.clave_plan == clave).first() is not None:
        informe["saltadas"] += 1
        return
    auditado = amb.responsable_id if amb else None
    auditor = elegir_auditor(db, plan, dia, auditado)
    a = AudAuditoria(organization_id=org, origen=ORIGEN_MODULO, codigo=siguiente_codigo(db, AudAuditoria, org),
                     tipo=t.clave, titulo=plan.nombre[:300], version_id=version.id, plan_id=plan.id,
                     programa_aud_id=plan.programa_id, ambito_id=amb.id if amb else None,
                     nivel_lpa=plan.nivel_lpa, fecha_prevista=dia,
                     ventana_hasta=dia + timedelta(days=plan.ventana_dias or 0),
                     auditor_usuario_id=auditor, auditado_id=auditado,
                     responsable_id=(prog.responsable_id if prog and prog.responsable_id else plan.created_by),
                     estado="asignada" if auditor else "planificada", idioma=idioma_de(db, org_id=org), clave_plan=clave,
                     creado_por=getattr(usuario, "id", None))
    if plan.banco_clave and plan.banco_preguntas:
        a.preguntas_banco = lpa.seleccionar_preguntas(db, plan, version)
    try:
        with db.begin_nested():
            db.add(a)
            db.flush()
    except IntegrityError:
        informe["saltadas"] += 1
        return
    informe["creadas"] += 1
    informe["codigos"].append(a.codigo)
    if not auditor:
        informe["sin_auditor"] += 1
    datos = {"plan": plan.codigo, "fecha": dia.isoformat(), "auditor": auditor, "auditado": auditado,
             "nivel_lpa": plan.nivel_lpa, "preguntas_banco": len((a.preguntas_banco or {}).get("preguntas") or [])}
    if usuario is not None:
        auditar(db, usuario, "CREATE", "auditoria", a.id, a.codigo, despues=datos)
    else:
        auditar_sistema(db, org, "CREATE", "auditoria", a.id, a.codigo, despues=datos)
    if auditor:
        avisar(db, auditor, "asignada", a.codigo, a.id, URL.format(id=a.id), fecha=dia.isoformat())


def generar_ahora(db: Session, usuario, plan_id: str) -> dict:
    plan = propio(db, AudPlan, plan_id, usuario, "plan")
    if not _activo_para_generar(db, plan):
        raise error(409, "aud_plan_inactivo")
    informe = generar_plan(db, plan, usuario=usuario)
    auditar(db, usuario, "GENERATE", "plan", plan.id, plan.codigo,
            despues={k: informe[k] for k in ("creadas", "saltadas", "sin_auditor")})
    db.commit()
    return informe


def avisos_previos(db: Session, org: str) -> int:
    """Aviso al auditor `aviso_dias` antes de la fecha prevista (una vez: `aviso_previo_en`)."""
    dia = hoy()
    n = 0
    q = db.query(AudAuditoria, AudPlan).join(AudPlan, AudPlan.id == AudAuditoria.plan_id).filter(
        AudAuditoria.organization_id == org, AudAuditoria.origen == ORIGEN_MODULO,
        AudAuditoria.estado.in_(("planificada", "asignada")), AudAuditoria.aviso_previo_en.is_(None),
        AudAuditoria.auditor_usuario_id.isnot(None), AudAuditoria.fecha_prevista.isnot(None),
        AudAuditoria.fecha_prevista >= dia)
    for a, plan in q.all():
        if (a.fecha_prevista - dia).days > (plan.aviso_dias or 0):
            continue
        avisar(db, a.auditor_usuario_id, "aviso_previo", a.codigo, a.id, URL.format(id=a.id),
               fecha=a.fecha_prevista.isoformat())
        a.aviso_previo_en = ahora()
        n += 1
    return n


# ── Calendario y cumplimiento ────────────────────────────────────────────────

def _rango(desde, hasta) -> tuple[date, date]:
    d = _fecha(desde, "desde") or hoy().replace(day=1)
    h = _fecha(hasta, "hasta") or (d + timedelta(days=41))
    if h < d or (h - d).days > LIMITES["rango_dias"]:
        raise error(422, "aud_campo_no_valido", campo="hasta")
    return d, h


def calendario(db: Session, usuario, *, desde=None, hasta=None, tipo: Optional[str] = None,
               ambito_id: Optional[str] = None, auditor_id: Optional[str] = None, nivel_lpa: Optional[int] = None,
               plan_id: Optional[str] = None, programa_id: Optional[str] = None) -> dict:
    """Auditorías del rango (las de la persona sin `auditorias.gestionar`) y, para quien gestiona, las ocurrencias
    futuras de los planes activos que aún no se han generado (`virtual`)."""
    from app.services.auditorias.ejecucion import _consulta, resumen
    org = org_o_nada(usuario)
    d, h = _rango(desde, hasta)
    if not org:
        return {"desde": d.isoformat(), "hasta": h.isoformat(), "auditorias": [], "previstas": []}
    q = _consulta(db, usuario, org, solo_mias=False).filter(AudAuditoria.fecha_prevista >= d,
                                                            AudAuditoria.fecha_prevista <= h)
    for campo, valor in ((AudAuditoria.tipo, tipo), (AudAuditoria.ambito_id, ambito_id),
                         (AudAuditoria.auditor_usuario_id, auditor_id), (AudAuditoria.plan_id, plan_id),
                         (AudAuditoria.programa_aud_id, programa_id)):
        if valor:
            q = q.filter(campo == valor)
    if nivel_lpa is not None:
        q = q.filter(AudAuditoria.nivel_lpa == nivel_lpa)
    filas = avisar_si_tope(q.order_by(AudAuditoria.fecha_prevista).limit(MAX_LISTA_SIN_PAGINAR).all(), MAX_LISTA_SIN_PAGINAR, "planificacion.filas")
    previstas: list[dict] = []
    if puede(db, usuario, "auditorias.gestionar") and not auditor_id:
        previstas = _previstas(db, org, d, h, tipo=tipo, ambito_id=ambito_id, nivel_lpa=nivel_lpa, plan_id=plan_id,
                               programa_id=programa_id)
    tipos = {t.clave: t for t in db.query(catalogo.AudTipo).filter(catalogo.AudTipo.organization_id == org)}
    return {"desde": d.isoformat(), "hasta": h.isoformat(), "auditorias": [resumen(db, a, tipos) for a in filas],
            "previstas": previstas[:2000]}


def _previstas(db: Session, org: str, d: date, h: date, *, tipo, ambito_id, nivel_lpa, plan_id,
               programa_id) -> list[dict]:
    """Ocurrencias futuras aún no generadas de los planes activos que pasan los filtros (`virtual`)."""
    pq = db.query(AudPlan).filter(AudPlan.organization_id == org, AudPlan.activo.is_(True))
    for campo, valor in ((AudPlan.tipo, tipo), (AudPlan.id, plan_id), (AudPlan.programa_id, programa_id)):
        if valor:
            pq = pq.filter(campo == valor)
    if nivel_lpa is not None:
        pq = pq.filter(AudPlan.nivel_lpa == nivel_lpa)
    previstas: list[dict] = []
    for plan in pq.all():
        if not _activo_para_generar(db, plan) or (ambito_id and ambito_id not in (plan.ambito_ids or [])):
            continue
        previstas.extend(_previstas_del_plan(db, plan, d, h))
    return previstas


def _previstas_del_plan(db: Session, plan: AudPlan, d: date, h: date) -> list[dict]:
    regla = regla_de(db, plan)
    if not regla:
        return []
    ini = max(d, hoy(), (plan.generado_hasta + timedelta(days=1)) if plan.generado_hasta else d)
    try:
        fechas = recurrencia.ocurrencias(regla, inicio_de(db, plan), h, desde=ini, maximo=400)
    except Exception:
        logger.debug("Auditorías: regla no válida en el plan %s", plan.codigo, exc_info=True)
        return []
    return [{"plan_id": plan.id, "plan": plan.codigo, "nombre": plan.nombre, "tipo": plan.tipo,
             "nivel_lpa": plan.nivel_lpa, "fecha": f.isoformat(), "ambitos": len(plan.ambito_ids or []) or 1,
             "virtual": True} for f in fechas]


def _limite(a: AudAuditoria) -> Optional[date]:
    return a.ventana_hasta or a.fecha_prevista


def clasificar(a: AudAuditoria, dia: date) -> str:
    """`a_tiempo`, `tarde`, `vencida` o `pendiente` (la base del cumplimiento del plan)."""
    lim = _limite(a)
    if a.estado in HECHAS:
        hecha = a.enviada_en.date() if a.enviada_en else (a.fecha_fin or dia)
        return "a_tiempo" if lim is None or hecha <= lim else "tarde"
    if lim is not None and lim < dia:
        return "vencida"
    return "pendiente"


def _vacio() -> dict:
    return {"total": 0, "a_tiempo": 0, "tarde": 0, "vencida": 0, "pendiente": 0, "cumplimiento": None}


def _cerrar(g: dict) -> dict:
    vencibles = g["a_tiempo"] + g["tarde"] + g["vencida"]
    from app.services.formularios.evaluar import redondear
    g["cumplimiento"] = redondear(100 * g["a_tiempo"] / vencibles) if vencibles else None
    return g


def cumplimiento(db: Session, usuario, *, desde=None, hasta=None, agrupar: str = "plan",
                 programa_id: Optional[str] = None) -> dict:
    """Cumplimiento del plan: hechas a tiempo / (hechas + vencidas) entre las auditorías del módulo con fecha
    prevista en el rango (las anuladas no cuentan). Agrupado por `plan`, `tipo`, `nivel_lpa` o `programa`."""
    if agrupar not in ("plan", "tipo", "nivel_lpa", "programa"):
        raise error(422, "aud_campo_no_valido", campo="agrupar")
    org = org_o_nada(usuario)
    d, h = (_fecha(desde, "desde") or date(hoy().year, 1, 1)), (_fecha(hasta, "hasta") or date(hoy().year, 12, 31))
    if h < d:
        raise error(422, "aud_campo_no_valido", campo="hasta")
    return cumplimiento_de(db, org, d, h, agrupar=agrupar, programa_id=programa_id)


def cumplimiento_de(db: Session, org: Optional[str], d: date, h: date, *, agrupar: str = "plan",
                    programa_id: Optional[str] = None) -> dict:
    """El cálculo del cumplimiento del plan, sin «quién» (F6): lo usan la pantalla (`cumplimiento`), el panel y la
    métrica del catálogo `auditorias_cumplimiento_plan` (`app/services/metrics/auditorias.py`): una sola cifra."""
    if agrupar not in ("plan", "tipo", "nivel_lpa", "programa"):
        raise error(422, "aud_campo_no_valido", campo="agrupar")
    total = _vacio()
    grupos: dict = {}
    if org:
        q = db.query(AudAuditoria).filter(AudAuditoria.organization_id == org, AudAuditoria.origen == ORIGEN_MODULO,
                                          AudAuditoria.estado != "anulada", AudAuditoria.fecha_prevista >= d,
                                          AudAuditoria.fecha_prevista <= h)
        if programa_id:
            q = q.filter(AudAuditoria.programa_aud_id == programa_id)
        dia = hoy()
        campo = {"plan": "plan_id", "tipo": "tipo", "nivel_lpa": "nivel_lpa", "programa": "programa_aud_id"}[agrupar]
        for a in q.all():
            clase = clasificar(a, dia)
            clave = getattr(a, campo)
            g = grupos.setdefault(clave, _vacio())
            for x in (g, total):
                x["total"] += 1
                x[clase] += 1
        nombres = {}
        if agrupar == "plan":
            nombres = {p.id: f"{p.codigo} · {p.nombre}" for p in
                       db.query(AudPlan).filter(AudPlan.organization_id == org, AudPlan.id.in_([k for k in grupos if k]))}
        elif agrupar == "programa":
            nombres = {p.id: f"{p.codigo} · {p.nombre}" for p in
                       db.query(AudPrograma).filter(AudPrograma.organization_id == org,
                                                    AudPrograma.id.in_([k for k in grupos if k]))}
        grupos = {k: {**_cerrar(v), "clave": k, "nombre": nombres.get(k)} for k, v in grupos.items()}
    return {"desde": d.isoformat(), "hasta": h.isoformat(), "agrupar": agrupar, "total": _cerrar(total),
            "grupos": sorted(grupos.values(), key=lambda g: (str(g["clave"]) if g["clave"] is not None else ""))}


# ── Configuración del planificador y del escalado (auditorias.administrar) ───

#: Interruptores y reglas de la empresa que se cambian con esta configuración.
INTERRUPTORES = ("planificador_activo", "escalado_activo", "firma_exigida", "independencia_por_defecto",
                 "disenador_no_publica")


def ver_configuracion(db: Session, usuario) -> dict:
    c = config(db, org_de(usuario))
    return {**{k: bool(getattr(c, k)) for k in INTERRUPTORES},
            "dias_verificacion_eficacia": int(c.dias_verificacion_eficacia),
            "proyecto_acciones_id": c.proyecto_acciones_id}


def guardar_configuracion(db: Session, usuario, datos: dict) -> dict:
    from app.models.project import Project
    from app.services.auditorias.datos import config_para_guardar
    org = org_de(usuario)
    antes = ver_configuracion(db, usuario)
    c = config_para_guardar(db, org)
    for k in (*INTERRUPTORES, "dias_verificacion_eficacia"):
        if datos.get(k) is not None:
            setattr(c, k, datos[k])
    if "proyecto_acciones_id" in datos:   # vacío: el del ámbito o el del programa (`hallazgos._proyecto_de`)
        pid = datos["proyecto_acciones_id"] or None
        if pid and db.query(Project.id).filter(Project.id == pid, Project.organization_id == org).first() is None:
            raise error(404, "no_encontrado", que="proyecto")
        c.proyecto_acciones_id = pid
    c.updated_por = usuario.id
    db.flush()
    despues = ver_configuracion(db, usuario)
    auditar(db, usuario, "UPDATE", "configuracion", c.id, "planificacion", antes=antes, despues=despues)
    db.commit()
    return despues
