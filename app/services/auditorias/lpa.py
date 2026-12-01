"""Auditorías F3: LPA (auditorías por capas) — niveles, banco de preguntas por ejecución y cobertura por capa.

Docs: docs/AUDITORIAS.md §12.4 (y la práctica del sector de la propuesta §1.3 y §4.7).

- **Niveles** (`aud_niveles_lpa`, sembrados desde `app/data/auditorias/niveles_lpa.yaml`, editables por empresa
  con `auditorias.administrar`): nivel, nombres es/en/zh, rol de quien audita en ese nivel, equipo, frecuencia por
  defecto (RRULE, la de los planes del nivel que no traen la suya) y a qué nivel escala.
- **Banco por ejecución** (`seleccionar_preguntas`): al generar cada auditoría de un plan con banco, se copian a
  `aud_auditorias.preguntas_banco` `n` preguntas del banco de la empresa que apliquen al nivel del plan:
  `aleatoria` (muestra y orden al azar en cada auditoría, para que no se respondan de memoria) o `rotativa`
  (bloques consecutivos que van rotando, para cubrir todo el banco). La copia es una sección más de la
  definición (`ejecucion.definicion`), evaluada con la MISMA lógica común: cambiar el banco no altera auditorías
  hechas (F1 §10.6).
- **Cobertura por capa** (`cobertura`): por nivel, auditorías previstas, hechas a tiempo, tarde, vencidas y
  pendientes, % de cumplimiento del plan, ámbitos cubiertos, % de NOK y NOK repetidos (misma pregunta fallada en
  dos o más auditorías del mismo ámbito en el rango).
"""
from __future__ import annotations

import random
from datetime import date
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.models.auditorias import ORIGEN_MODULO, AudAuditoria, AudNivelLpa, AudPlan, AudRespuesta
from app.models.formularios import FrmBanco
from app.services.auditorias import catalogo, recurrencia
from app.services.auditorias.comun import auditar, org_de, org_o_nada, propio

_AZAR = random.SystemRandom()
IDIOMAS = ("es", "en", "zh")


# ── Niveles ──────────────────────────────────────────────────────────────────

def ser_nivel(db: Session, n: AudNivelLpa) -> dict:
    planes = db.query(func.count(AudPlan.id)).filter(AudPlan.organization_id == n.organization_id,
                                                     AudPlan.nivel_lpa == n.nivel).scalar() or 0
    return {"id": n.id, "nivel": n.nivel, "nombres": n.nombres or {}, "rol": n.rol, "equipo": n.equipo,
            "frecuencia": n.frecuencia, "escala_a_nivel": n.escala_a_nivel, "activo": bool(n.activo), "planes": planes}


def listar_niveles(db: Session, usuario) -> list[dict]:
    org = org_o_nada(usuario)
    if not org:
        return []
    if db.query(AudNivelLpa.id).filter(AudNivelLpa.organization_id == org).first() is None:
        catalogo.sembrar_niveles(db, org)      # empresa dada de alta después del arranque
        db.commit()
    return [ser_nivel(db, n) for n in db.query(AudNivelLpa).filter(AudNivelLpa.organization_id == org)
            .order_by(AudNivelLpa.nivel).all()]


def _aplicar_nivel(db: Session, n: AudNivelLpa, datos: dict) -> None:
    if "nombres" in datos:
        nombres = datos.get("nombres") or {}
        if not isinstance(nombres, dict) or not all(isinstance(nombres.get(i), str) and nombres[i].strip()
                                                    for i in IDIOMAS):
            raise error(422, "aud_campo_no_valido", campo="nombres")
        n.nombres = {k: str(v).strip()[:200] for k, v in nombres.items() if isinstance(v, str)}
    if "rol" in datos:
        n.rol = (str(datos["rol"]).strip()[:40] or None) if datos.get("rol") else None
    if "equipo" in datos:
        n.equipo = (str(datos["equipo"]).strip()[:100] or None) if datos.get("equipo") else None
    if "frecuencia" in datos:
        n.frecuencia = recurrencia.normalizar(datos.get("frecuencia"))
    if "escala_a_nivel" in datos:
        e = datos.get("escala_a_nivel")
        if e is not None and (isinstance(e, bool) or not isinstance(e, int) or not 1 <= e <= 20 or e == n.nivel):
            raise error(422, "aud_campo_no_valido", campo="escala_a_nivel")
        n.escala_a_nivel = e
    if "activo" in datos:
        n.activo = bool(datos["activo"])


def crear_nivel(db: Session, usuario, datos: dict) -> dict:
    org = org_de(usuario)
    numero = datos.get("nivel")
    if isinstance(numero, bool) or not isinstance(numero, int) or not 1 <= numero <= 20:
        raise error(422, "aud_campo_no_valido", campo="nivel")
    if db.query(AudNivelLpa.id).filter(AudNivelLpa.organization_id == org, AudNivelLpa.nivel == numero).first():
        raise error(409, "aud_nivel_repetido", nivel=numero)
    n = AudNivelLpa(organization_id=org, nivel=numero, nombres={}, activo=True)
    _aplicar_nivel(db, n, {"nombres": datos.get("nombres"), **datos})
    db.add(n)
    db.flush()
    auditar(db, usuario, "CREATE", "nivel_lpa", n.id, str(n.nivel),
            despues={"rol": n.rol, "frecuencia": n.frecuencia, "escala_a_nivel": n.escala_a_nivel})
    db.commit()
    return ser_nivel(db, n)


def editar_nivel(db: Session, usuario, nivel_id: str, datos: dict) -> dict:
    n = propio(db, AudNivelLpa, nivel_id, usuario, "nivel_lpa")
    antes = {"rol": n.rol, "frecuencia": n.frecuencia, "escala_a_nivel": n.escala_a_nivel, "activo": bool(n.activo)}
    _aplicar_nivel(db, n, {k: v for k, v in datos.items() if k != "nivel"})
    auditar(db, usuario, "UPDATE", "nivel_lpa", n.id, str(n.nivel), antes=antes,
            despues={"rol": n.rol, "frecuencia": n.frecuencia, "escala_a_nivel": n.escala_a_nivel,
                     "activo": bool(n.activo)})
    db.commit()
    return ser_nivel(db, n)


def borrar_nivel(db: Session, usuario, nivel_id: str) -> dict:
    """Sin planes ni auditorías del nivel se borra; si no, 409 (se desactiva)."""
    n = propio(db, AudNivelLpa, nivel_id, usuario, "nivel_lpa")
    org = n.organization_id
    usado = db.query(AudPlan.id).filter(AudPlan.organization_id == org, AudPlan.nivel_lpa == n.nivel).first() \
        or db.query(AudAuditoria.id).filter(AudAuditoria.organization_id == org,
                                            AudAuditoria.nivel_lpa == n.nivel).first()
    if usado:
        raise error(409, "aud_nivel_en_uso", nivel=n.nivel)
    auditar(db, usuario, "DELETE", "nivel_lpa", n.id, str(n.nivel), antes={"nombres": n.nombres})
    db.delete(n)
    db.commit()
    return {"borrado": True}


# ── Banco de preguntas por ejecución ─────────────────────────────────────────

def _claves_de_version(db: Session, version) -> set:
    from app.services.formularios import esquema
    if version is None:
        return set()
    c = esquema.contenido(db, version)
    return {p["clave"] for s in c["secciones"] for p in s.get("preguntas") or []}


def seleccionar_preguntas(db: Session, plan: AudPlan, version=None) -> Optional[dict]:
    """Copia de `n` preguntas del banco del plan para UNA auditoría (`aleatoria` o `rotativa`), filtradas por el
    nivel LPA del plan. Devuelve `{"banco", "titulos", "seleccion", "preguntas": [...]}` o None si no hay banco."""
    from app.services.formularios import bancos, esquema
    if not plan.banco_clave or not plan.banco_preguntas:
        return None
    b = db.query(FrmBanco).filter(FrmBanco.organization_id == plan.organization_id,
                                  FrmBanco.clave == plan.banco_clave).first()
    if b is None or not b.activo:
        return None
    ocupadas = _claves_de_version(db, version)
    todas = []
    for p in bancos._preguntas(db, b):
        d = {k: getattr(p, k) for k in esquema.CAMPOS_PREGUNTA if k != "orden"}
        niveles = d.get("niveles_lpa")
        if plan.nivel_lpa is not None and isinstance(niveles, list) and niveles and plan.nivel_lpa not in niveles:
            continue
        if d.get("tipo") == "instruccion":
            continue
        d["visible_si"] = d["obligatoria_si"] = None      # en un banco no hay lógica (F1 §10.6)
        if d["clave"] in ocupadas:                        # no pisar una pregunta del formulario
            d["clave"] = f"{d['clave']}_b"[:80]
        todas.append(d)
    if not todas:
        return None
    n = min(int(plan.banco_preguntas), len(todas))
    if plan.banco_seleccion == "rotativa":
        hechas = db.query(func.count(AudAuditoria.id)).filter(AudAuditoria.organization_id == plan.organization_id,
                                                              AudAuditoria.plan_id == plan.id).scalar() or 0
        inicio = (hechas * n) % len(todas)
        elegidas = [todas[(inicio + i) % len(todas)] for i in range(n)]
    else:
        elegidas = _AZAR.sample(todas, n)                 # muestra y orden al azar
    for i, p in enumerate(elegidas):
        p["orden"] = i
    return {"banco": b.clave, "titulos": b.nombres or {}, "seleccion": plan.banco_seleccion or "aleatoria",
            "preguntas": elegidas}


def seccion_de_banco(a: AudAuditoria, claves_de_seccion: set) -> Optional[dict]:
    """La copia del banco como una sección más de la definición (la evalúa `formularios/evaluar.py`)."""
    copia = a.preguntas_banco
    if not isinstance(copia, dict) or not copia.get("preguntas"):
        return None
    clave = "banco_lpa"
    while clave in claves_de_seccion:
        clave = f"{clave}_x"
    return {"clave": clave, "orden": 10_000, "titulos": copia.get("titulos") or {}, "descripciones": None,
            "peso": 1.0, "visible_si": None, "preguntas": list(copia["preguntas"]), "banco": copia.get("banco")}


# ── Cobertura por capa ───────────────────────────────────────────────────────

def nok_repetidos(db: Session, org: str, auditorias: list) -> int:
    """Pares (ámbito, pregunta) que fallan en dos o más de estas auditorías: la «NC repetida» (F3 por capa; F6 la
    mide también para todo el módulo con `nc_repetidas_de`). Una sola definición para pantalla, panel y catálogo."""
    ids = [a.id for a in auditorias]
    if not ids:
        return 0
    fallos = db.query(AudRespuesta.auditoria_id, AudRespuesta.pregunta_clave).filter(
        AudRespuesta.organization_id == org, AudRespuesta.auditoria_id.in_(ids),
        AudRespuesta.falla.is_(True)).all()
    ambito_de = {a.id: a.ambito_id for a in auditorias}
    cuenta: dict = {}
    for aid, clave in fallos:
        k = (ambito_de.get(aid), clave)
        cuenta[k] = cuenta.get(k, 0) + 1
    return sum(1 for v in cuenta.values() if v >= 2)


def nc_repetidas_de(db: Session, org: Optional[str], d: date, h: date) -> int:
    """NC repetidas del módulo (todas las capas y tipos) entre las auditorías no anuladas con fecha prevista en el
    rango. La usan el panel y la métrica `auditorias_nc_repetidas` (`app/services/metrics/auditorias.py`)."""
    if not org:
        return 0
    auds = db.query(AudAuditoria).filter(AudAuditoria.organization_id == org, AudAuditoria.origen == ORIGEN_MODULO,
                                         AudAuditoria.estado != "anulada", AudAuditoria.fecha_prevista >= d,
                                         AudAuditoria.fecha_prevista <= h).all()
    return nok_repetidos(db, org, auds)


def cobertura(db: Session, usuario, *, desde=None, hasta=None) -> dict:
    from app.services.auditorias.planificacion import hoy
    org = org_o_nada(usuario)
    d = _fecha(desde, "desde") or date(hoy().year, 1, 1)
    h = _fecha(hasta, "hasta") or date(hoy().year, 12, 31)
    if h < d:
        raise error(422, "aud_campo_no_valido", campo="hasta")
    return cobertura_de(db, org, d, h)


def cobertura_de(db: Session, org: Optional[str], d: date, h: date) -> dict:
    """La cobertura por capa sin «quién» (F6): la pantalla LPA y la métrica `auditorias_lpa_por_capa`."""
    from app.services.auditorias.planificacion import _cerrar, _vacio, clasificar, hoy
    from app.services.formularios.evaluar import redondear
    salida = {"desde": d.isoformat(), "hasta": h.isoformat(), "niveles": []}
    if not org:
        return salida
    niveles = db.query(AudNivelLpa).filter(AudNivelLpa.organization_id == org).order_by(AudNivelLpa.nivel).all()
    auds = db.query(AudAuditoria).filter(AudAuditoria.organization_id == org, AudAuditoria.origen == ORIGEN_MODULO,
                                         AudAuditoria.nivel_lpa.isnot(None), AudAuditoria.estado != "anulada",
                                         AudAuditoria.fecha_prevista >= d, AudAuditoria.fecha_prevista <= h).all()
    por_nivel: dict[int, list] = {}
    for a in auds:
        por_nivel.setdefault(a.nivel_lpa, []).append(a)
    ambitos_plan: dict[int, set] = {}
    for plan in db.query(AudPlan).filter(AudPlan.organization_id == org, AudPlan.nivel_lpa.isnot(None),
                                         AudPlan.activo.is_(True)):
        ambitos_plan.setdefault(plan.nivel_lpa, set()).update(plan.ambito_ids or [])
    dia = hoy()
    vistos = {n.nivel for n in niveles}
    for numero in sorted(vistos | set(por_nivel)):
        n = next((x for x in niveles if x.nivel == numero), None)
        lista = por_nivel.get(numero, [])
        g = _vacio()
        for a in lista:
            g["total"] += 1
            g[clasificar(a, dia)] += 1
        _cerrar(g)
        ids = [a.id for a in lista]
        respuestas = nok = 0
        repetidos = 0
        if ids:
            respuestas = db.query(func.count(AudRespuesta.id)).filter(
                AudRespuesta.organization_id == org, AudRespuesta.auditoria_id.in_(ids),
                AudRespuesta.na.is_(False)).scalar() or 0
            nok = db.query(func.count(AudRespuesta.id)).filter(
                AudRespuesta.organization_id == org, AudRespuesta.auditoria_id.in_(ids),
                AudRespuesta.falla.is_(True)).scalar() or 0
            repetidos = nok_repetidos(db, org, lista)
        cubiertos = {a.ambito_id for a in lista if a.ambito_id and clasificar(a, dia) in ("a_tiempo", "tarde")}
        previstos = ambitos_plan.get(numero, set())
        salida["niveles"].append({
            "nivel": numero, "nombres": (n.nombres if n else None) or {}, "rol": n.rol if n else None,
            "frecuencia": n.frecuencia if n else None, **g, "respuestas": respuestas, "nok": nok,
            "pct_nok": redondear(100 * nok / respuestas) if respuestas else None, "nok_repetidos": repetidos,
            "ambitos_previstos": len(previstos), "ambitos_cubiertos": len(cubiertos & previstos) if previstos
            else len(cubiertos)})
    return salida


def _fecha(v, campo):
    from app.services.auditorias.ejecucion import fecha
    return fecha(v, campo)
