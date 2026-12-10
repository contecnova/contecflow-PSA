"""PIR: configuración por empresa y plantillas (preguntas y criterios por tipo).

Docs: docs/PIR.md §«Configuración».

- `config(db, org)`: la fila de `pir_configuracion` de la empresa o, si no hay,
  una sin guardar con los valores de fábrica (7 días en cambios, 30 en
  proyectos, aviso 2 días antes, segregación activada, obligatoria en cambios
  normales y de emergencia, opcional en estándar y en proyectos).
- `resolver(db, org, ambito, tipo, idioma)`: qué cuestionario, plazo y
  obligatoriedad lleva una PIR nueva. Gana la plantilla activa de ese ámbito y
  tipo; si no, la del ámbito sin tipo; si no, la de fábrica (ITIL 4 en cambios,
  PMBOK en proyectos) en el idioma de la empresa. Lo que la plantilla deja vacío
  (`obligatorio`, `dias`) sale de la configuración.

Auditorías F7 (30-11-2026, docs/AUDITORIAS.md §16): los criterios y las preguntas de una plantilla
viven en el motor de formularios común (plantilla del motor con el MISMO id, `uso = pir`, una
versión congelada por cada cambio). Las de fábrica, en la plantilla del motor `pir_fabrica_<ámbito>`
de la empresa. La forma de siempre (`[{clave, texto}]`) la dan `cuestionario_de_plantilla` y
`resolver`; las columnas `criterios`/`preguntas` se retiraron en la migración 242.

Cierre de F7 (01-12-2026, docs/AUDITORIAS.md §16.8 y docs/PIR.md): la plantilla se edita con el
constructor común (`EditorDeLista`/`EditorDePregunta`): `plantilla_dict` trae `formulario` (la versión
vigente y su definición, con los textos en cada idioma) y `guardar_plantilla` acepta `formulario`
(normalizado con las reglas del módulo, `adaptadores.pir_desde_editor`). Congelado: cada guardado con
otro contenido publica una versión nueva; las PIR ya programadas siguen con la suya sea cual sea su
estado (abiertas, enviadas o cerradas no cambian de cuestionario por editar la plantilla), y una PIR
solo cambia su propio cuestionario mientras está abierta (`programado`/`en_curso`). `traducir_formulario`
propone las traducciones (no guarda). `resolver` devuelve además la versión vigente para que la PIR
nueva apunte a ella (con sus traducciones) en lugar de rehacerla en un solo idioma.
"""
from __future__ import annotations

import json
from typing import Optional

from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.models.pir import PirConfiguracion, PirPlantilla
from app.services.formato_regional import IDIOMA_DE_RESPALDO
from app.services.formato_regional import idioma_en_curso

AMBITOS = ("change", "project")
TIPOS_DE_CAMBIO = ("standard", "normal", "emergency")
MOMENTOS_CAMBIO = ("implantacion", "cierre")
MOMENTOS_PROYECTO = ("go_live", "cierre", "ambos")

_CAMPOS_CONFIG = {
    "dias_cambio": int, "dias_proyecto": int, "aviso_dias_antes": int, "segregacion": bool,
    "momento_cambio": str, "momento_proyecto": str, "obligatorio_normal": bool, "obligatorio_emergencia": bool,
    "obligatorio_estandar": bool, "obligatorio_proyecto": bool, "proyecto_acciones_id": str,
    "ia_activada": bool,
}

# ── Cuestionarios de fábrica ─────────────────────────────────────────────────
# ITIL 4 (Change enablement, «post-implementation review»): objetivos, efectos
# no deseados, plazo/ventana, recursos, marcha atrás, satisfacción.
_CRITERIOS_CAMBIO = (
    ("objetivos", "Se consiguieron los objetivos del cambio", "The change achieved its objectives", "变更达到了预期目标"),
    ("sin_incidencias", "No provocó incidencias imprevistas", "It caused no unexpected incidents", "未引发意外事件"),
    ("ventana", "Se implantó en la ventana y el plazo previstos", "It was implemented within the planned window and schedule",
     "在计划的窗口和时间内实施"),
    ("recursos", "Recursos y coste según lo previsto", "Resources and cost as planned", "资源和成本符合计划"),
    ("marcha_atras", "El plan de marcha atrás no hizo falta o funcionó", "The rollback plan was not needed or worked",
     "无需回退或回退计划有效"),
    ("usuarios", "Usuarios y partes interesadas satisfechos", "Users and stakeholders are satisfied", "用户和相关方满意"),
)
# PMBOK (cierre del proyecto y transición): alcance, plazo, coste, calidad,
# beneficios y traspaso a operaciones.
_CRITERIOS_PROYECTO = (
    ("alcance", "Se entregó el alcance acordado", "The agreed scope was delivered", "交付了约定的范围"),
    ("plazo", "Se cumplió el plazo", "The schedule was met", "按期完成"),
    ("coste", "Se cumplió el presupuesto", "The budget was met", "预算得到遵守"),
    ("calidad", "El cliente aceptó los entregables (calidad)", "The customer accepted the deliverables (quality)",
     "客户验收了交付物（质量）"),
    ("beneficios", "Los beneficios previstos se están consiguiendo", "The expected benefits are being realised",
     "预期收益正在实现"),
    ("transicion", "La transición a operaciones o al cliente está completa",
     "The handover to operations or the customer is complete", "向运维或客户的移交已完成"),
)
_PREGUNTAS = (
    ("bien", "¿Qué fue bien?", "What went well?", "哪些方面做得好？"),
    ("mejorar", "¿Qué se puede mejorar?", "What could be improved?", "哪些方面可以改进？"),
    ("distinto", "¿Qué haríamos distinto la próxima vez?", "What would we do differently next time?",
     "下次我们会有什么不同的做法？"),
)
_PREGUNTA_RIESGOS = ("riesgos", "¿Qué riesgos se materializaron y cómo se trataron?",
                     "Which risks materialised and how were they handled?", "哪些风险发生了，如何处理的？")


def org_de(usuario) -> Optional[str]:
    """La empresa activa de la petición (no la de la ficha: hay usuarios en varias empresas)."""
    from app.services.service_desk.scoping import empresa_activa
    # Siempre texto: la empresa de `db.info` puede venir como entero y se compara
    # con `organization_id` (String) de cambios y proyectos; 1 != "1" daba 404.
    org = empresa_activa(usuario)
    return None if org is None else str(org)


def _en(fila: tuple, idioma: str) -> dict:
    i = {"es": 1, "en": 2, "zh": 3}.get((idioma or IDIOMA_DE_RESPALDO)[:2], 1)
    return {"clave": fila[0], "texto": fila[i]}


def de_fabrica(ambito: str, idioma: Optional[str] = None) -> dict:
    """Criterios y preguntas de fábrica del ámbito, en el idioma pedido. Cierre de F7: también `formulario`, la
    definición para el constructor común con los textos en los tres idiomas (es/en/zh)."""
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    from app.services.formularios import adaptadores
    criterios = _CRITERIOS_CAMBIO if ambito == "change" else _CRITERIOS_PROYECTO
    preguntas = _PREGUNTAS + ((_PREGUNTA_RIESGOS,) if ambito == "project" else ())

    def _todos(fila: tuple) -> dict:
        return {"clave": fila[0], "textos": {"es": fila[1], "en": fila[2], "zh": fila[3]}}
    formulario = adaptadores.pir_desde_editor({"secciones": [
        {"clave": "criterios", "preguntas": [_todos(c) for c in criterios]},
        {"clave": "preguntas", "preguntas": [_todos(p) for p in preguntas]}]})
    return {"criterios": [_en(c, idioma) for c in criterios], "preguntas": [_en(p, idioma) for p in preguntas],
            "formulario": formulario}


# ── Configuración ────────────────────────────────────────────────────────────

def config(db: Session, org: Optional[str]) -> PirConfiguracion:
    fila = db.query(PirConfiguracion).filter(PirConfiguracion.organization_id == org).first()
    if fila is not None:
        return fila
    return PirConfiguracion(organization_id=org, dias_cambio=7, dias_proyecto=30, aviso_dias_antes=2,
                            segregacion=True, momento_cambio="implantacion", momento_proyecto="ambos",
                            obligatorio_normal=True, obligatorio_emergencia=True, obligatorio_estandar=False,
                            obligatorio_proyecto=False, proyecto_acciones_id=None, ia_activada=False)


def config_dict(c: PirConfiguracion) -> dict:
    return {k: getattr(c, k) for k in _CAMPOS_CONFIG}


def _valor_de_config(db: Session, org, campo: str, tipo, valor):
    if campo == "proyecto_acciones_id":
        valor = valor or None
        if valor:
            from app.models.project import Project
            if db.query(Project.id).filter(Project.id == valor, Project.organization_id == org).first() is None:
                raise error(404, "no_encontrado", que="proyecto")
        return valor
    if tipo is int:
        valor = int(valor)
        if valor < 0 or valor > 365:
            raise error(422, "pir_config_no_valida", campo=campo)
        return valor
    if tipo is bool:
        return bool(valor)
    return valor


def guardar_config(db: Session, usuario, datos: dict) -> dict:
    from app.services.audit import audit_log
    org = org_de(usuario)
    fila = db.query(PirConfiguracion).filter(PirConfiguracion.organization_id == org).first()
    antes = config_dict(fila or config(db, org))
    if fila is None:
        fila = config(db, org)
        db.add(fila)
    for campo, tipo in _CAMPOS_CONFIG.items():
        if campo in datos:
            setattr(fila, campo, _valor_de_config(db, org, campo, tipo, datos[campo]))
    if fila.momento_cambio not in MOMENTOS_CAMBIO:
        raise error(422, "pir_config_no_valida", campo="momento_cambio")
    if fila.momento_proyecto not in MOMENTOS_PROYECTO:
        raise error(422, "pir_config_no_valida", campo="momento_proyecto")
    fila.updated_por = usuario.id
    db.flush()
    audit_log(db, usuario, "UPDATE", "pir_configuracion", fila.id, "PIR", old_values=antes, new_values=config_dict(fila))
    db.commit()
    return config_dict(fila)


def obligatorio_por_defecto(c: PirConfiguracion, ambito: str, tipo: Optional[str]) -> bool:
    if ambito == "change":
        return bool({"normal": c.obligatorio_normal, "emergency": c.obligatorio_emergencia,
                     "standard": c.obligatorio_estandar}.get(tipo or "normal", c.obligatorio_normal))
    return bool(c.obligatorio_proyecto)


# ── Plantillas ───────────────────────────────────────────────────────────────

def _lista(raw) -> list:
    try:
        v = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return []
    return v if isinstance(v, list) else []


def _motor(db: Session, p: PirPlantilla):
    from app.models.formularios import FrmPlantilla
    return db.get(FrmPlantilla, p.id) if p is not None and p.id else None


def _idioma_de(db: Session, org: Optional[str]) -> str:
    from app.services.formato_regional import idioma
    return idioma(db, org_id=org) or IDIOMA_DE_RESPALDO


def _vigente(db: Session, p: Optional[PirPlantilla]):
    """(versión vigente del motor, su definición) de la plantilla, o (None, definición vacía)."""
    from app.services.formularios import modulos
    fp = _motor(db, p) if db is not None and p is not None else None
    if fp is None:
        return None, {"secciones": []}
    v = modulos.vigente(db, fp)
    return v, modulos.definicion(db, v)


def cuestionario_de_plantilla(db: Session, p: PirPlantilla, idioma: Optional[str] = None) -> tuple[list, list]:
    """(criterios, preguntas) `[{clave, texto}]` de la plantilla, leídos del motor común (F7); el texto en
    `idioma` (por defecto, el de la empresa) si lo tiene."""
    from app.services.formularios import adaptadores
    if db is None or p is None:
        return [], []
    _v, d = _vigente(db, p)
    return adaptadores.pir_desde_motor(d, idioma=idioma or _idioma_de(db, p.organization_id), con_respuestas=False)


def definir_cuestionario(db: Session, org: str, plantilla_id: Optional[str], ambito: str, criterios: list,
                         preguntas: list, idioma: str, usuario_id: Optional[str] = None, *,
                         nombre: Optional[str] = None, marcar_vigente: bool = True,
                         definicion: Optional[dict] = None, base: Optional[dict] = None):
    """Guarda (o reutiliza) la versión del motor con estos criterios y preguntas. Sin plantilla de PIR,
    va a la plantilla de fábrica del ámbito (`pir_fabrica_<ámbito>`). Devuelve la versión.

    `definicion`: la del constructor común, ya con las reglas del módulo (gana a `criterios`/`preguntas`).
    `base`: la definición actual del cuestionario (de una PIR): lo que no cambia se conserva con sus
    traducciones (`adaptadores.pir_combinada`)."""
    from app.services.formularios import adaptadores, modulos
    if plantilla_id:
        fp = modulos.plantilla_de_modulo(db, org, uso="pir", plantilla_id=plantilla_id,
                                         nombres={"es": nombre} if nombre else None, usuario_id=usuario_id)
    else:
        fp = modulos.plantilla_de_modulo(db, org, uso="pir", clave=f"pir_fabrica_{ambito}",
                                         nombres=dict(adaptadores.NOMBRES[f"pir_{ambito}"]), usuario_id=usuario_id)
    if definicion is not None:
        datos = definicion
    elif base is not None:
        datos = adaptadores.pir_combinada(base, criterios, preguntas, idioma)
    else:
        datos = adaptadores.pir_definicion(criterios, preguntas, idioma)
    return modulos.definir(db, fp, datos, usuario_id=usuario_id, marcar_vigente=marcar_vigente)


def _formulario_de_editor(raw) -> dict:
    """La definición del constructor común con las reglas de la PIR; 422 si algo no vale."""
    from app.services.formularios import adaptadores, esquema
    if not isinstance(raw, dict):
        raise error(422, "pir_plantilla_no_valida", campo="formulario")
    datos = adaptadores.pir_desde_editor(raw)
    for s in datos["secciones"]:
        for p in s["preguntas"]:
            if not p["textos"]:
                raise error(422, "pir_plantilla_no_valida", campo=s["clave"])
    esquema.normalizar(datos)       # textos, idiomas y longitudes como el motor (422 frm_contenido_no_valido)
    return datos


def _limpiar_items(items, campo: str) -> list:
    """`[{clave, texto}]` sin vacíos ni claves repetidas; la clave sale del texto si falta."""
    import re
    vistos, salida = set(), []
    for i, it in enumerate(items or []):
        if not isinstance(it, dict):
            raise error(422, "pir_plantilla_no_valida", campo=campo)
        texto = str(it.get("texto") or "").strip()
        if not texto:
            continue
        clave = str(it.get("clave") or "").strip() or re.sub(r"[^a-z0-9]+", "_", texto.lower())[:40].strip("_") or f"c{i}"
        if clave in vistos:
            raise error(422, "pir_plantilla_no_valida", campo=campo)
        vistos.add(clave)
        salida.append({"clave": clave, "texto": texto[:500]})
    return salida


def plantilla_dict(p: PirPlantilla, db: Optional[Session] = None) -> dict:
    from sqlalchemy.orm import object_session
    from app.services.formularios import adaptadores
    db = db or object_session(p)
    v, d = _vigente(db, p) if db is not None else (None, {"secciones": []})
    criterios, preguntas = adaptadores.pir_desde_motor(d, idioma=_idioma_de(db, p.organization_id),
                                                       con_respuestas=False) if db is not None else ([], [])
    return {"id": p.id, "nombre": p.nombre, "ambito": p.ambito, "tipo": p.tipo, "obligatorio": p.obligatorio,
            "dias": p.dias, "criterios": criterios, "preguntas": preguntas,
            # Cierre de F7: para el constructor común (textos en cada idioma) y la versión que tomarán las PIR nuevas.
            "formulario": {"version_id": v.id if v is not None else None,
                           "version": v.numero if v is not None else None, "definicion": d},
            "activo": bool(p.activo), "updated_at": (p.updated_at or p.created_at).isoformat()
            if (p.updated_at or p.created_at) else None}


def _auditable(d: dict) -> dict:
    """Lo que va a la auditoría: los datos y la versión del cuestionario (no la definición entera)."""
    f = d.get("formulario") or {}
    return {**{k: v for k, v in d.items() if k != "formulario"}, "version": f.get("version")}


def listar_plantillas(db: Session, usuario, ambito: Optional[str] = None) -> list[dict]:
    q = db.query(PirPlantilla).filter(PirPlantilla.organization_id == org_de(usuario))
    if ambito:
        q = q.filter(PirPlantilla.ambito == ambito)
    return [plantilla_dict(p, db) for p in q.order_by(PirPlantilla.ambito, PirPlantilla.tipo, PirPlantilla.nombre).all()]


def _cargar_plantilla(db: Session, usuario, pid: str) -> PirPlantilla:
    p = db.query(PirPlantilla).filter(PirPlantilla.id == pid,
                                      PirPlantilla.organization_id == org_de(usuario)).first()
    if p is None:
        raise error(404, "no_encontrado", que="plantilla")
    return p


def _aplicar_ficha_de_plantilla(p, datos: dict) -> None:
    """Nombre, ámbito, tipo, obligatoriedad y días (los que vengan)."""
    if "nombre" in datos:
        p.nombre = str(datos["nombre"] or "").strip()[:200]
    if "ambito" in datos:
        if datos["ambito"] not in AMBITOS:
            raise error(422, "pir_plantilla_no_valida", campo="ambito")
        p.ambito = datos["ambito"]
    if "tipo" in datos:
        p.tipo = (str(datos["tipo"]).strip() or None) if datos["tipo"] else None
    if "obligatorio" in datos:
        p.obligatorio = None if datos["obligatorio"] is None else bool(datos["obligatorio"])
    if "dias" in datos:
        p.dias = None if datos["dias"] in (None, "") else int(datos["dias"])
        if p.dias is not None and not 0 <= p.dias <= 365:
            raise error(422, "pir_plantilla_no_valida", campo="dias")


def _exigir_plantilla_valida(p) -> None:
    if not p.nombre or p.ambito not in AMBITOS:
        raise error(422, "campos_obligatorios", campos="nombre, ambito")
    if p.ambito == "change" and p.tipo and p.tipo not in TIPOS_DE_CAMBIO:
        raise error(422, "pir_plantilla_no_valida", campo="tipo")


def guardar_plantilla(db: Session, usuario, datos: dict, pid: Optional[str] = None) -> dict:
    from app.services.audit import audit_log
    p = _cargar_plantilla(db, usuario, pid) if pid else PirPlantilla(organization_id=org_de(usuario),
                                                                     creado_por=usuario.id)
    antes = _auditable(plantilla_dict(p, db)) if pid else None
    criterios, preguntas = cuestionario_de_plantilla(db, p) if pid else ([], [])
    cuestionario = False
    formulario = _formulario_de_editor(datos["formulario"]) if datos.get("formulario") is not None else None
    _aplicar_ficha_de_plantilla(p, datos)
    if "criterios" in datos:
        criterios, cuestionario = _limpiar_items(datos["criterios"], "criterios"), True
    if "preguntas" in datos:
        preguntas, cuestionario = _limpiar_items(datos["preguntas"], "preguntas"), True
    if "activo" in datos:
        p.activo = bool(datos["activo"])
    _exigir_plantilla_valida(p)
    db.add(p)
    db.flush()
    if formulario is not None or cuestionario or not pid:
        definir_cuestionario(db, p.organization_id, p.id, p.ambito, criterios, preguntas,
                             _idioma_de(db, p.organization_id), getattr(usuario, "id", None),
                             nombre=p.nombre, definicion=formulario,
                             base=_vigente(db, p)[1] if pid and formulario is None else None)
    audit_log(db, usuario, "UPDATE" if pid else "CREATE", "pir_plantilla", p.id, p.nombre, old_values=antes,
              new_values=_auditable(plantilla_dict(p, db)))
    db.commit()
    return plantilla_dict(p, db)


def borrar_plantilla(db: Session, usuario, pid: str) -> None:
    from app.services.audit import audit_log
    p = _cargar_plantilla(db, usuario, pid)
    audit_log(db, usuario, "DELETE", "pir_plantilla", p.id, p.nombre, old_values=_auditable(plantilla_dict(p, db)))
    fp = _motor(db, p)
    if fp is not None:
        # Sus versiones siguen: las PIR ya hechas apuntan a ellas (F7). Se retira, no se borra.
        fp.estado = "retirada"
    db.delete(p)
    db.commit()


def traducir_formulario(db: Session, usuario, datos: dict, *, origen: Optional[str] = None,
                        destinos: Optional[list] = None, usar_servicio: bool = False) -> dict:
    """Propuesta de traducción de la plantilla que se está editando (no guarda; cierre de F7)."""
    from app.services.formularios.traduccion import traducir_definicion
    org = org_de(usuario)
    return traducir_definicion(db, usuario, _formulario_de_editor(datos), origen=origen or _idioma_de(db, org),
                               destinos=destinos, usar_servicio=usar_servicio, org=org, que="pir_plantilla")


def resolver(db: Session, org: Optional[str], ambito: str, tipo: Optional[str], idioma: Optional[str] = None) -> dict:
    """`{plantilla_id, version_id, criterios, preguntas, obligatorio, dias}` para una PIR nueva. `version_id`:
    la versión vigente del motor de la plantilla (cierre de F7), si la plantilla tiene cuestionario propio."""
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    c = config(db, org)
    base = db.query(PirPlantilla).filter(PirPlantilla.organization_id == org, PirPlantilla.ambito == ambito,
                                         PirPlantilla.activo.is_(True))
    p = (base.filter(PirPlantilla.tipo == tipo).order_by(PirPlantilla.created_at).first() if tipo else None) \
        or base.filter(PirPlantilla.tipo.is_(None)).order_by(PirPlantilla.created_at).first()
    fabrica = de_fabrica(ambito, idioma)
    v, d = _vigente(db, p) if p is not None else (None, {"secciones": []})
    from app.services.formularios import adaptadores
    propios_c, propios_p = adaptadores.pir_desde_motor(d, idioma=idioma, con_respuestas=False)
    criterios = propios_c or fabrica["criterios"]
    preguntas = propios_p or fabrica["preguntas"]
    obligatorio = p.obligatorio if p is not None and p.obligatorio is not None else obligatorio_por_defecto(c, ambito, tipo)
    dias = p.dias if p is not None and p.dias is not None else (c.dias_cambio if ambito == "change" else c.dias_proyecto)
    return {"plantilla_id": p.id if p is not None else None,
            "version_id": v.id if v is not None and (propios_c or propios_p) else None,
            "criterios": criterios, "preguntas": preguntas,
            "obligatorio": bool(obligatorio), "dias": int(dias)}
