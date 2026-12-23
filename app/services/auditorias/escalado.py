"""Auditorías F3: escalado por reglas (`aud_reglas_escalado` → `aud_escalados`), docs/AUDITORIAS.md §12.5.

**D9 medido (30-11-2026).** El motor de políticas común (`app/services/politicas/`) decide sobre UNA entidad cuando
el dominio la evalúa (envío de un gasto, una ausencia…): no barre en el tiempo («vencida hace 24 h»), no lleva la
cuenta de a quién se ha escalado ya ni sube de nivel. Las automatizaciones (`automations_service`) disparan sobre
proyectos y tareas. Ninguno cubre las cuatro condiciones, así que van **reglas propias del módulo** (ya previstas
en la 225) y lo común se reutiliza: avisos por el sistema común (`notifications.notify_user` en el idioma de quien
recibe, con sus preferencias y resumen diario), proceso BPM por el motor BPM existente (`bpmn_engine.iniciar`) y
registro encadenado (`audit_log`).

Eventos (`EVENTOS_DE_ESCALADO`), todos sobre filas del módulo (`origen = 'auditorias'`):

| Evento | Qué | Desde cuándo cuentan las `tras_horas` |
|---|---|---|
| `auditoria_vencida` | planificada, asignada o en curso con la ventana (o la fecha prevista) pasada | fin del día límite |
| `accion_vencida` | acción abierta o en curso con el plazo pasado | fin del día del plazo |
| `nc_mayor` | hallazgo `nc_mayor` sin cerrar | su alta |
| `nota_roja` | auditoría enviada, en revisión o cerrada con semáforo rojo (o nota ≤ `nota_max`) | su envío |

`condicion` (opcional, JSON): `tipos` (claves de tipo), `familias`, `nota_max` (nota_roja). Destino:
`responsable` (quien lleva la auditoría; en una acción, su responsable), `auditado` (responsable del ámbito),
`nivel_superior` (responsable del ámbito padre; si no hay, el nivel LPA al que escala el de la auditoría —las
personas de su rol, hasta 20—; si tampoco, quien lleva la auditoría), `rol` (`destino_valor`, hasta 20 personas) o
`usuario` (`destino_valor`, una persona de la empresa).

Cada regla escala cada objeto UNA vez (único `uq_aud_escalados_org_regla_objeto`, migración 231): varias reglas del
mismo evento con distintas horas hacen los niveles (24 h al responsable, 72 h al nivel superior…). Cuando el
objeto deja de cumplir la condición (se hizo, se cerró) el escalado queda resuelto (`resuelto_en`). Si la regla
lleva `proceso_bpm` y la empresa tiene ese proceso propio publicado, se abre una instancia (clave de negocio =
código del objeto); si no, el escalado guarda la clave del proceso en su detalle (sin instancia). Lo corre la tarea
periódica `auditorias_escalar` por empresa (beat / APScheduler) si `aud_configuracion.escalado_activo`.
"""
from __future__ import annotations

import logging
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from typing import Optional

import yaml
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, lazyload

from app.core.codigos_de_error import error
from app.db.precarga import precargar
from app.models.auditorias import (
    DESTINOS_DE_ESCALADO, EVENTOS_DE_ESCALADO, FAMILIAS, ORIGEN_MODULO, AudAccion, AudAmbito, AudAuditoria,
    AudEscalado, AudHallazgo, AudNivelLpa, AudReglaEscalado, AudTipo,
)
from app.services.auditorias.comun import (
    auditar, auditar_sistema, avisar, nombre_de, org_de, org_o_nada, propio, usuario_de_la_empresa,
)
from app.services.auditorias.datos import config

logger = logging.getLogger("contecflow.auditorias")

SEMILLA = Path(__file__).resolve().parents[2] / "data" / "auditorias" / "reglas_escalado.yaml"
IDIOMAS = ("es", "en", "zh")
MAX_DESTINATARIOS = 20
ABIERTAS = ("planificada", "asignada", "en_curso")
HECHAS = ("enviada", "en_revision", "informe", "cerrada")
#: Entidad del registro por evento.
ENTIDAD = {"auditoria_vencida": "auditoria", "accion_vencida": "accion", "nc_mayor": "hallazgo",
           "nota_roja": "auditoria"}


def ahora() -> datetime:
    from app.core.timeutil import utcnow_aware  # PENDIENTE 146: un único reloj
    return utcnow_aware()


def _aware(d: Optional[datetime]) -> Optional[datetime]:
    if d is None:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _fin_del_dia(dia) -> datetime:
    return datetime.combine(dia, time.max).replace(tzinfo=timezone.utc)


# ── Semilla y reglas ─────────────────────────────────────────────────────────

def cargar_semilla(ruta: Optional[Path] = None) -> list[dict]:
    ruta = ruta or SEMILLA
    if not ruta.exists():
        return []
    with ruta.open(encoding="utf8") as f:
        filas = yaml.safe_load(f) or []
    buenas = []
    for r in filas:
        nombres = r.get("nombres") or {}
        if not r.get("clave") or r.get("evento") not in EVENTOS_DE_ESCALADO \
                or r.get("destino", "responsable") not in DESTINOS_DE_ESCALADO \
                or not all(isinstance(nombres.get(i), str) and nombres[i].strip() for i in IDIOMAS):
            logger.warning("Regla de escalado sembrada no válida: %s", r.get("clave"))
            continue
        buenas.append(r)
    return buenas


def sembrar_reglas(db: Session, org: str) -> int:
    """Crea las reglas por defecto que falten (por clave); lo que la empresa cambió no se toca. No confirma."""
    hay = {c for (c,) in db.query(AudReglaEscalado.clave).filter(AudReglaEscalado.organization_id == org)}
    nuevas = 0
    for r in cargar_semilla():
        if r["clave"] in hay:
            continue
        try:
            with db.begin_nested():
                db.add(AudReglaEscalado(organization_id=org, clave=r["clave"], nombres=dict(r["nombres"]),
                                        evento=r["evento"], condicion=r.get("condicion"),
                                        tras_horas=int(r.get("tras_horas") or 0),
                                        destino=r.get("destino") or "responsable", destino_valor=r.get("destino_valor"),
                                        proceso_bpm=r.get("proceso_bpm"), activo=True))
            nuevas += 1
        except IntegrityError:
            logger.info("Regla de escalado %s ya sembrada (%s)", r["clave"], org)
    return nuevas


def ser_regla(r: AudReglaEscalado) -> dict:
    return {"id": r.id, "clave": r.clave, "nombres": r.nombres or {}, "evento": r.evento,
            "condicion": r.condicion or {}, "tras_horas": r.tras_horas, "destino": r.destino,
            "destino_valor": r.destino_valor, "proceso_bpm": r.proceso_bpm, "activo": bool(r.activo)}


def listar_reglas(db: Session, usuario) -> list[dict]:
    org = org_o_nada(usuario)
    if not org:
        return []
    if db.query(AudReglaEscalado.id).filter(AudReglaEscalado.organization_id == org).first() is None:
        sembrar_reglas(db, org)
        db.commit()
    return [ser_regla(r) for r in db.query(AudReglaEscalado).filter(AudReglaEscalado.organization_id == org)
            .order_by(AudReglaEscalado.evento, AudReglaEscalado.tras_horas, AudReglaEscalado.clave).all()]


def _condicion(v) -> Optional[dict]:
    if v in (None, {}, ""):
        return None
    if not isinstance(v, dict) or set(v) - {"tipos", "familias", "nota_max"}:
        raise error(422, "aud_campo_no_valido", campo="condicion")
    salida: dict = {}
    for k in ("tipos", "familias"):
        if v.get(k):
            lista = v[k]
            if not isinstance(lista, list) or not all(isinstance(x, str) for x in lista) or len(lista) > 100:
                raise error(422, "aud_campo_no_valido", campo=f"condicion.{k}")
            if k == "familias" and set(lista) - set(FAMILIAS):
                raise error(422, "aud_campo_no_valido", campo="condicion.familias")
            salida[k] = list(dict.fromkeys(lista))
    if v.get("nota_max") is not None:
        n = v["nota_max"]
        if isinstance(n, bool) or not isinstance(n, (int, float)) or not 0 <= n <= 1000:
            raise error(422, "aud_campo_no_valido", campo="condicion.nota_max")
        salida["nota_max"] = float(n)
    return salida or None


def _regla_nombres(r: AudReglaEscalado, datos: dict) -> None:
    nombres = datos.get("nombres") or {}
    if not isinstance(nombres, dict) or not all(isinstance(nombres.get(i), str) and nombres[i].strip()
                                                for i in IDIOMAS):
        raise error(422, "aud_campo_no_valido", campo="nombres")
    r.nombres = {k: str(v).strip()[:200] for k, v in nombres.items() if isinstance(v, str)}


def _regla_evento(r: AudReglaEscalado, datos: dict) -> None:
    if datos.get("evento") not in EVENTOS_DE_ESCALADO:
        raise error(422, "aud_campo_no_valido", campo="evento")
    r.evento = datos["evento"]


def _regla_condicion(r: AudReglaEscalado, datos: dict) -> None:
    r.condicion = _condicion(datos.get("condicion"))


def _regla_tras_horas(r: AudReglaEscalado, datos: dict) -> None:
    h = datos.get("tras_horas")
    if isinstance(h, bool) or not isinstance(h, int) or not 0 <= h <= 24 * 366:
        raise error(422, "aud_campo_no_valido", campo="tras_horas")
    r.tras_horas = h


def _regla_destino(r: AudReglaEscalado, datos: dict) -> None:
    if datos.get("destino") not in DESTINOS_DE_ESCALADO:
        raise error(422, "aud_campo_no_valido", campo="destino")
    r.destino = datos["destino"]


def _regla_destino_valor(r: AudReglaEscalado, datos: dict) -> None:
    r.destino_valor = (str(datos["destino_valor"]).strip()[:100] or None) if datos.get("destino_valor") else None


def _regla_proceso_bpm(r: AudReglaEscalado, datos: dict) -> None:
    import re
    clave = (datos.get("proceso_bpm") or "").strip() or None
    if clave and not re.match(r"^[a-z][a-z0-9_]{0,59}$", clave):
        raise error(422, "aud_campo_no_valido", campo="proceso_bpm")
    r.proceso_bpm = clave


def _regla_activo(r: AudReglaEscalado, datos: dict) -> None:
    r.activo = bool(datos["activo"])


#: Campos editables de la regla con su validación, en el orden en que se aplican (y en que fallan).
_CAMPOS_REGLA = (
    ("nombres", _regla_nombres), ("evento", _regla_evento), ("condicion", _regla_condicion),
    ("tras_horas", _regla_tras_horas), ("destino", _regla_destino), ("destino_valor", _regla_destino_valor),
    ("proceso_bpm", _regla_proceso_bpm), ("activo", _regla_activo),
)


def _aplicar_regla(db: Session, r: AudReglaEscalado, datos: dict) -> None:
    for campo, aplicar in _CAMPOS_REGLA:
        if campo in datos:
            aplicar(r, datos)
    if r.destino in ("rol", "usuario") and not r.destino_valor:
        raise error(422, "aud_campo_no_valido", campo="destino_valor")
    if r.destino == "usuario":
        usuario_de_la_empresa(db, r.organization_id, r.destino_valor, "destino_valor")


def _foto(r: AudReglaEscalado) -> dict:
    return {"evento": r.evento, "tras_horas": r.tras_horas, "destino": r.destino, "destino_valor": r.destino_valor,
            "condicion": r.condicion, "proceso_bpm": r.proceso_bpm, "activo": bool(r.activo)}


def crear_regla(db: Session, usuario, datos: dict) -> dict:
    import re
    org = org_de(usuario)
    clave = (datos.get("clave") or "").strip()
    if not re.match(r"^[a-z][a-z0-9_]{0,59}$", clave):
        raise error(422, "aud_campo_no_valido", campo="clave")
    if db.query(AudReglaEscalado.id).filter(AudReglaEscalado.organization_id == org,
                                            AudReglaEscalado.clave == clave).first():
        raise error(409, "aud_regla_repetida", clave=clave)
    if not datos.get("evento"):
        raise error(422, "aud_campo_no_valido", campo="evento")
    r = AudReglaEscalado(organization_id=org, clave=clave, nombres={}, evento="", tras_horas=0,
                         destino="responsable", activo=True)
    _aplicar_regla(db, r, {"nombres": datos.get("nombres"), **datos})
    db.add(r)
    db.flush()
    auditar(db, usuario, "CREATE", "regla_escalado", r.id, r.clave, despues=_foto(r))
    db.commit()
    return ser_regla(r)


def editar_regla(db: Session, usuario, regla_id: str, datos: dict) -> dict:
    r = propio(db, AudReglaEscalado, regla_id, usuario, "regla_escalado")
    antes = _foto(r)
    _aplicar_regla(db, r, {k: v for k, v in datos.items() if k != "clave"})
    auditar(db, usuario, "UPDATE", "regla_escalado", r.id, r.clave, antes=antes, despues=_foto(r))
    db.commit()
    return ser_regla(r)


def borrar_regla(db: Session, usuario, regla_id: str) -> dict:
    """Sin escalados se borra; con ellos se desactiva (el registro conserva la regla)."""
    r = propio(db, AudReglaEscalado, regla_id, usuario, "regla_escalado")
    if db.query(AudEscalado.id).filter(AudEscalado.organization_id == r.organization_id,
                                       AudEscalado.regla_id == r.id).first():
        r.activo = False
        auditar(db, usuario, "UPDATE", "regla_escalado", r.id, r.clave, despues={"activo": False})
        db.commit()
        return {"borrado": False, "desactivado": True}
    auditar(db, usuario, "DELETE", "regla_escalado", r.id, r.clave, antes=_foto(r))
    db.delete(r)
    db.commit()
    return {"borrado": True, "desactivado": False}


# ── Registro ─────────────────────────────────────────────────────────────────

def ser_escalado(db: Session, e: AudEscalado, reglas: Optional[dict] = None) -> dict:
    r = (reglas or {}).get(e.regla_id) if reglas is not None else (db.get(AudReglaEscalado, e.regla_id)
                                                                    if e.regla_id else None)
    detalle = e.detalle or {}
    auditoria_id = detalle.get("auditoria_id")
    return {"id": e.id, "regla_id": e.regla_id, "regla": r.clave if r else None,
            "regla_nombres": (r.nombres if r else None) or {}, "evento": e.evento, "entidad": e.entidad,
            "entidad_id": e.entidad_id, "codigo": detalle.get("codigo"), "nivel": e.nivel,
            "destinatario_id": e.destinatario_id, "destinatario": nombre_de(db, e.destinatario_id),
            "bpm_instancia_id": e.bpm_instancia_id, "proceso_bpm": detalle.get("proceso_bpm"),
            "en": e.en.isoformat() if e.en else None, "resuelto_en": e.resuelto_en.isoformat() if e.resuelto_en else None,
            "url": f"/auditorias/{auditoria_id}" if auditoria_id else None}


def listar_escalados(db: Session, usuario, *, solo_abiertos: bool = False, evento: Optional[str] = None,
                     limite: int = 500) -> list[dict]:
    org = org_o_nada(usuario)
    if not org:
        return []
    q = db.query(AudEscalado).filter(AudEscalado.organization_id == org)
    if solo_abiertos:
        q = q.filter(AudEscalado.resuelto_en.is_(None))
    if evento:
        q = q.filter(AudEscalado.evento == evento)
    reglas = {r.id: r for r in db.query(AudReglaEscalado).filter(AudReglaEscalado.organization_id == org)}
    filas = q.order_by(AudEscalado.en.desc()).limit(max(1, min(int(limite or 500), 2000))).all()
    from app.models.user import User
    _personas = precargar(db, User, (e.destinatario_id for e in filas), lazyload("*"))      # PENDIENTE 89
    return [ser_escalado(db, e, reglas) for e in filas]


def resolver_a_mano(db: Session, usuario, escalado_id: str) -> dict:
    e = propio(db, AudEscalado, escalado_id, usuario, "escalado")
    if e.resuelto_en is None:
        e.resuelto_en = ahora()
        auditar(db, usuario, "RESOLVE", "escalado", e.id, (e.detalle or {}).get("codigo"),
                despues={"evento": e.evento, "entidad": e.entidad, "entidad_id": e.entidad_id})
        db.commit()
    return ser_escalado(db, e)


# ── Evaluación (tarea periódica por empresa) ─────────────────────────────────

def _tipos(db: Session, org: str) -> dict:
    return {t.clave: t for t in db.query(AudTipo).filter(AudTipo.organization_id == org)}


def _cumple_condicion(regla: AudReglaEscalado, a: AudAuditoria, tipos: dict) -> bool:
    c = regla.condicion or {}
    if c.get("tipos") and a.tipo not in c["tipos"]:
        return False
    if c.get("familias"):
        t = tipos.get(a.tipo)
        if t is None or t.familia not in c["familias"]:
            return False
    return True


def _auditorias_vencidas(db: Session, regla: AudReglaEscalado, momento: datetime, tipos: dict,
                         margen: timedelta) -> list[tuple]:
    salida: list[tuple] = []
    for a in db.query(AudAuditoria).filter(AudAuditoria.organization_id == regla.organization_id,
                                           AudAuditoria.origen == ORIGEN_MODULO,
                                           AudAuditoria.estado.in_(ABIERTAS)):
        lim = a.ventana_hasta or a.fecha_prevista
        if lim is not None and _fin_del_dia(lim) + margen <= momento and _cumple_condicion(regla, a, tipos):
            salida.append(("auditoria", a, a, _fin_del_dia(lim)))
    return salida


def _notas_rojas(db: Session, regla: AudReglaEscalado, momento: datetime, tipos: dict,
                 margen: timedelta) -> list[tuple]:
    salida: list[tuple] = []
    nota_max = (regla.condicion or {}).get("nota_max")
    for a in db.query(AudAuditoria).filter(AudAuditoria.organization_id == regla.organization_id,
                                           AudAuditoria.origen == ORIGEN_MODULO,
                                           AudAuditoria.estado.in_(HECHAS)):
        roja = a.semaforo == "rojo" if nota_max is None else (a.nota is not None and a.nota <= nota_max)
        env = _aware(a.enviada_en)
        if roja and env is not None and env + margen <= momento and _cumple_condicion(regla, a, tipos):
            salida.append(("auditoria", a, a, env))
    return salida


def _nc_mayores(db: Session, regla: AudReglaEscalado, momento: datetime, tipos: dict,
                margen: timedelta) -> list[tuple]:
    salida: list[tuple] = []
    q = db.query(AudHallazgo, AudAuditoria).join(AudAuditoria, AudAuditoria.id == AudHallazgo.auditoria_id).filter(
        AudHallazgo.organization_id == regla.organization_id, AudHallazgo.origen == ORIGEN_MODULO,
        AudHallazgo.tipo == "nc_mayor", AudHallazgo.estado != "cerrado")
    for h, a in q.all():
        alta = _aware(h.created_at)
        if alta is not None and alta + margen <= momento and _cumple_condicion(regla, a, tipos):
            salida.append(("hallazgo", h, a, alta))
    return salida


def _acciones_vencidas(db: Session, regla: AudReglaEscalado, momento: datetime, tipos: dict,
                       margen: timedelta) -> list[tuple]:
    org = regla.organization_id
    salida: list[tuple] = []
    # La empresa en las tres tablas y dentro de la sentencia (análisis de aislamiento, F5).
    q = (db.query(AudAccion, AudHallazgo, AudAuditoria)
         .filter(AudAccion.organization_id == org, AudAccion.origen == ORIGEN_MODULO,
                 AudAccion.estado.in_(("abierta", "en_curso")), AudAccion.fecha_limite.isnot(None))
         .join(AudHallazgo, (AudHallazgo.id == AudAccion.hallazgo_id) & (AudHallazgo.organization_id == org))
         .join(AudAuditoria, (AudAuditoria.id == AudHallazgo.auditoria_id)
               & (AudAuditoria.organization_id == org)))
    for x, _h, a in q.all():
        if _fin_del_dia(x.fecha_limite) + margen <= momento and _cumple_condicion(regla, a, tipos):
            salida.append(("accion", x, a, _fin_del_dia(x.fecha_limite)))
    return salida


#: Qué objetos mira cada evento de escalado.
_CANDIDATOS_POR_EVENTO = {"auditoria_vencida": _auditorias_vencidas, "nota_roja": _notas_rojas,
                          "nc_mayor": _nc_mayores, "accion_vencida": _acciones_vencidas}


def candidatos(db: Session, regla: AudReglaEscalado, momento: datetime, tipos: dict) -> list[tuple]:
    """[(entidad, fila, auditoría, desde_cuando)] que cumplen la regla en `momento`."""
    buscar = _CANDIDATOS_POR_EVENTO.get(regla.evento)
    if buscar is None:
        return []
    return buscar(db, regla, momento, tipos, timedelta(hours=regla.tras_horas or 0))


def _rol(db: Session, org: str, rol: Optional[str]) -> list[str]:
    if not rol:
        return []
    from app.models.user import User
    return [u for (u,) in db.query(User.id).filter(User.organization_id == org, User.role == rol,
                                                   User.is_active.isnot(False))
            .order_by(User.id).limit(MAX_DESTINATARIOS)]


def destinatarios(db: Session, regla: AudReglaEscalado, entidad: str, fila, a: AudAuditoria) -> list[str]:
    org = regla.organization_id
    if regla.destino == "usuario":
        return [regla.destino_valor] if regla.destino_valor else []
    if regla.destino == "rol":
        return _rol(db, org, regla.destino_valor)
    if regla.destino == "auditado":
        return [a.auditado_id] if a.auditado_id else ([a.responsable_id] if a.responsable_id else [])
    if regla.destino == "nivel_superior":
        amb = db.get(AudAmbito, a.ambito_id) if a.ambito_id else None
        padre = db.get(AudAmbito, amb.padre_id) if amb is not None and amb.padre_id else None
        if padre is not None and padre.responsable_id:
            return [padre.responsable_id]
        if a.nivel_lpa is not None:
            n = db.query(AudNivelLpa).filter(AudNivelLpa.organization_id == org, AudNivelLpa.nivel == a.nivel_lpa).first()
            if n is not None and n.escala_a_nivel:
                sup = db.query(AudNivelLpa).filter(AudNivelLpa.organization_id == org,
                                                   AudNivelLpa.nivel == n.escala_a_nivel).first()
                gente = _rol(db, org, sup.rol if sup else None)
                if gente:
                    return gente
        return [a.responsable_id] if a.responsable_id else []
    # responsable
    if entidad == "accion" and getattr(fila, "responsable_id", None):
        return [fila.responsable_id]
    return [a.responsable_id] if a.responsable_id else []


def _abrir_bpm(db: Session, regla: AudReglaEscalado, org: str, quien: Optional[str], codigo: str) -> Optional[str]:
    """Instancia del proceso BPM de la regla si la empresa tiene ese proceso propio publicado. No rompe el escalado."""
    if not regla.proceso_bpm or not quien:
        return None
    try:
        from app.models.bpmn_process import BPMNProcess, BPMNProcessStatus
        from app.models.user import User
        from app.services.bpmn_engine import iniciar
        proc = db.query(BPMNProcess).filter(BPMNProcess.organization_id == org, BPMNProcess.key == regla.proceso_bpm,
                                            BPMNProcess.status == BPMNProcessStatus.published).first()
        persona = db.get(User, quien)
        if proc is None or persona is None:
            return None
        inst = iniciar(db, proc, persona, {"codigo": codigo, "regla": regla.clave, "evento": regla.evento},
                       business_key=codigo)
        return inst.id
    except Exception:
        db.rollback()
        logger.warning("Auditorías: no se pudo abrir el proceso BPM %s del escalado %s", regla.proceso_bpm, codigo,
                       exc_info=True)
        return None


def evaluar(db: Session, org: str, momento: Optional[datetime] = None) -> dict:
    """Escala lo que cumpla cada regla activa (una vez por regla y objeto) y resuelve lo que ya no la cumple.
    La llama la tarea `auditorias_escalar` por empresa; confirma al final de cada escalado."""
    momento = momento or ahora()
    informe = {"escalados": 0, "resueltos": 0, "bpm": 0}
    if not config(db, org).escalado_activo:
        return informe
    if db.query(AudReglaEscalado.id).filter(AudReglaEscalado.organization_id == org).first() is None:
        sembrar_reglas(db, org)
        db.commit()
    tipos = _tipos(db, org)
    reglas = db.query(AudReglaEscalado).filter(AudReglaEscalado.organization_id == org,
                                               AudReglaEscalado.activo.is_(True)).all()
    vigentes: dict[str, set] = {}
    for regla in reglas:
        for entidad, fila, a, desde in candidatos(db, regla, momento, tipos):
            vigentes.setdefault(regla.id, set()).add((entidad, fila.id))
            _escalar(db, org, regla, entidad, fila, a, desde, informe)
    _resolver(db, org, reglas, vigentes, momento, informe)
    db.commit()
    return informe


def _escalar(db: Session, org: str, regla: AudReglaEscalado, entidad: str, fila, a: AudAuditoria, desde: datetime,
             informe: dict) -> None:
    """Escala un objeto por una regla si aún no lo estaba: registro, avisos, auditoría y proceso BPM (confirma)."""
    hecho = db.query(AudEscalado.id).filter(AudEscalado.organization_id == org,
                                            AudEscalado.regla_id == regla.id,
                                            AudEscalado.entidad == entidad,
                                            AudEscalado.entidad_id == fila.id).first()
    if hecho is not None:
        return
    gente = [g for g in dict.fromkeys(destinatarios(db, regla, entidad, fila, a)) if g][:MAX_DESTINATARIOS]
    previos = db.query(AudEscalado.id).filter(AudEscalado.organization_id == org,
                                              AudEscalado.entidad == entidad,
                                              AudEscalado.entidad_id == fila.id).count()
    codigo = getattr(fila, "codigo", None) or a.codigo
    detalle = {"codigo": codigo, "auditoria_id": a.id, "auditoria": a.codigo, "desde": desde.isoformat(),
               "tras_horas": regla.tras_horas, "nota": a.nota, "proceso_bpm": regla.proceso_bpm,
               "destinatarios": len(gente)}
    e = AudEscalado(organization_id=org, regla_id=regla.id, evento=regla.evento, entidad=entidad,
                    entidad_id=fila.id, nivel=previos + 1, destinatario_id=gente[0] if gente else None,
                    detalle=detalle)
    try:
        with db.begin_nested():
            db.add(e)
            db.flush()
    except IntegrityError:
        return                             # lo escaló otro proceso a la vez
    for uid in gente:
        avisar(db, uid, f"escalado_{regla.evento}", codigo, a.id, f"/auditorias/{a.id}",
               auditoria=a.codigo, nivel=str(e.nivel))
    auditar_sistema(db, org, "ESCALATE", entidad, fila.id, codigo,
                    despues={"regla": regla.clave, "evento": regla.evento, "nivel": e.nivel,
                             "destinatarios": gente, "auditoria": a.codigo})
    db.commit()
    informe["escalados"] += 1
    instancia = _abrir_bpm(db, regla, org, gente[0] if gente else None, codigo)
    if instancia:
        e = db.get(AudEscalado, e.id)
        e.bpm_instancia_id = instancia
        db.commit()
        informe["bpm"] += 1


def _resolver(db: Session, org: str, reglas: list, vigentes: dict, momento: datetime, informe: dict) -> None:
    """Resuelve lo que ya no cumple su regla (o cuya regla se desactivó con el objeto ya resuelto)."""
    for e in db.query(AudEscalado).filter(AudEscalado.organization_id == org, AudEscalado.resuelto_en.is_(None)).all():
        if (e.entidad, e.entidad_id) in vigentes.get(e.regla_id, set()):
            continue
        if e.regla_id and e.regla_id not in {r.id for r in reglas}:
            continue                       # regla desactivada: no se sabe; queda abierto hasta resolverlo a mano
        e.resuelto_en = momento
        auditar_sistema(db, org, "RESOLVE", "escalado", e.id, (e.detalle or {}).get("codigo"),
                        despues={"evento": e.evento, "entidad": e.entidad, "entidad_id": e.entidad_id})
        informe["resueltos"] += 1
