"""Shared AI primitives and helpers for the ai_modules service package."""
from __future__ import annotations
import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.services.ai_provider_service import call_ai
from app.models.imputation import Imputation

_log = logging.getLogger(__name__)



def _a_lista(vector) -> list:
    """El codificador TF-IDF devuelve listas y sentence-transformers arrays.

    Auditoria 2026-11: se hacia `.tolist()` siempre; con TF-IDF lanzaba
    AttributeError, se tragaba, y no se guardaba ningun vector (salvo si el
    motor semantico habia cargado antes el modelo en el mismo proceso).
    """
    return vector.tolist() if hasattr(vector, "tolist") else list(vector)



def _default_model(db=None, org_id: Optional[str] = None) -> str:
    if db is not None:
        try:
            from app.services.settings_service import get_runtime_str
            ui_val = get_runtime_str(db, "CONTECFLOW_AI_MODEL", org_id)
            if ui_val:
                return ui_val
        except Exception:
            _log.debug("_default_model: fallo best-effort ignorado", exc_info=True)
    return settings.CONTECFLOW_AI_MODEL




def call_ai_unified(db, messages, system=None, module="v16", user_id=None, max_tokens=None,
                    organization_id=None):
    """La puerta común de la IA (`call_ai`): proveedor, gobernanza y tope de gasto.

    Revisión 2026-11: si `call_ai` no tenía proveedor o fallaba, esto llamaba a
    Anthropic directamente, sin gobernanza ni tope y sólo con su clave. Ahora
    `call_ai` ya mira la base, el `.env` y la credencial de interfaz; si aun así
    devuelve un aviso, el aviso sube como error y cada módulo lo trata.
    """
    from app.services.ai_provider_service import es_aviso_de_ia
    if max_tokens is None:  # 19-11-2026: antes 1000 fijo
        max_tokens = settings.AI_LONG_ANSWER_MAX_TOKENS
    texto = call_ai(db, messages, system=system, module=module, user_id=user_id, max_tokens=max_tokens,
                    organization_id=organization_id)
    if es_aviso_de_ia(texto):
        raise RuntimeError(texto)
    return texto


def extract_text(response) -> str:
    return "\n".join(b["text"] for b in response.get("content", []) if b.get("type") == "text")


def _parse_llm_json(raw: str, pattern: str = r"\{.*\}"):
    """Extrae y parsea el primer bloque JSON de la respuesta LLM.

    LLMs devuelven JSON imperfecto a menudo: markdown fences, trailing commas,
    prefijos de explicación. Este helper:
      1. Quita fences ``` ```json ``` ``` o ``` ``` ``` (item #74).
      2. Busca con la regex (default ``{...}``; usar ``[.*]`` para arrays).
      3. Intenta ``json.loads`` directo.
      4. Si falla, sanea trailing commas y reintenta.

    Devuelve ``None`` si no encuentra match. Lanza ``json.JSONDecodeError``
    solo si el saneado también falla → el caller puede capturarlo.
    """
    import json as __json
    import re as __re
    if not raw:
        return None
    # Item #74: strip markdown fences. El LLM a veces envuelve el JSON en
    # ```json … ``` o ``` … ```; el regex `\{.*\}` lo cazaba bien porque las
    # llaves siguen presentes, pero los fence delimiters dejan caracteres
    # extra (espacios, "json") al inicio del primer match que rompe parses.
    cleaned_raw = __re.sub(r"```(?:json)?\s*", "", raw, flags=__re.IGNORECASE)
    cleaned_raw = cleaned_raw.replace("```", "")
    m = __re.search(pattern, cleaned_raw, __re.DOTALL)
    if not m:
        return None
    try:
        return __json.loads(m.group(0))
    except __json.JSONDecodeError:
        cleaned = __re.sub(r",\s*([}\]])", r"\1", m.group(0))
        return __json.loads(cleaned)


# Gestor documental F4 (30-11-2026): `compute_kb_embedding` y `kb_vector_search` (vector propio de la
# KB de IA, `ai_kb_articles`) se retiraron: la KB es una sola (`sd_kb_articles`) y sus vectores
# viven en el índice común de conocimiento (`app/services/conocimiento`, fuente `kb`).


def log_action(db, user_id, module, action_type, input_s=None, output_s=None,
               entities=None, tokens=0, latency=0, status="success"):
    """Baja (auditoría 22-11-2026): una sola implementación (`ai_chat.core_service.log_action`);
    esta era una copia literal."""
    from app.services.ai_chat.core_service import log_action as _log_action
    return _log_action(db, user_id, module, action_type, input_s, output_s, entities, tokens, latency, status)


def burnout_score(weekly_hours: list, sobrecarga: float = 42.0) -> float:
    """
    Multi-factor burnout probability (0–0.99):
      - Weighted average (most recent 2 weeks weighted 2×)
      - Trend factor (increasing load adds up to +0.15)
      - Coefficient of Variation (high variance = additional stress)
      - Consecutive overloaded weeks (>42h each adds +0.08)
    """
    n = len(weekly_hours)
    if n == 0:
        return 0.0
    weights = ([2, 2] + [1] * max(n - 2, 0))[:n]
    wavg    = sum(h * w for h, w in zip(weekly_hours, weights)) / sum(weights)  # noqa: B905
    if wavg < 30:
        return 0.0

    base = max(0.0, (wavg - 35) / 25)

    if n > 1:
        trend = (weekly_hours[0] - weekly_hours[-1]) / max(weekly_hours[-1], 1)
        trend_factor = max(0.0, min(trend * 0.15, 0.15))
    else:
        trend_factor = 0.0

    mean = sum(weekly_hours) / n
    variance = sum((h - mean) ** 2 for h in weekly_hours) / n
    std = variance ** 0.5
    cv  = std / max(mean, 1)
    cv_factor = min(cv * 0.05, 0.08)

    # 19-11-2026: `sobrecarga` = UMBRAL_SOBRECARGA_HORAS_SEMANA de la empresa (por defecto 42).
    consecutive = sum(1 for h in weekly_hours if h > sobrecarga)
    consec_factor = consecutive * 0.08

    return min(base + trend_factor + cv_factor + consec_factor, 0.99)


def chunk_text(text: str, chunk_size: int = 6000, overlap: int = 500) -> list:
    """Split text into overlapping chunks so no content is lost."""
    chunks, start = [], 0
    while start < len(text):
        chunks.append(text[start:start + chunk_size])
        start += chunk_size - overlap
    return chunks


def map_reduce_analysis(
    text: str,
    map_system: str,
    map_user_prefix: str,
    reduce_system: str,
    reduce_user_suffix: str,
    db,
    module: str,
    user_id: str,
    map_tokens: int = 1500,
    reduce_tokens: int = 3000,
) -> str:
    chunks = chunk_text(text)

    if len(chunks) == 1:
        prompt = f"{map_user_prefix}\n\n{text}\n\n{reduce_user_suffix}"
        return call_ai_unified(
            db, [{"role": "user", "content": prompt}],
            system=reduce_system, module=module, user_id=user_id, max_tokens=reduce_tokens,
        )

    partials = []
    for i, chunk in enumerate(chunks):
        prompt = (
            f"{map_user_prefix}\n\n"
            f"[Fragmento {i + 1} de {len(chunks)}]:\n{chunk}\n\n"
            "Extrae los puntos más importantes de este fragmento en texto libre. Sé conciso."
        )
        partial = call_ai_unified(
            db, [{"role": "user", "content": prompt}],
            system=map_system, module=module, user_id=user_id, max_tokens=map_tokens,
        )
        partials.append(f"--- Fragmento {i + 1} ---\n{partial}")

    combined = "\n\n".join(partials)
    reduce_prompt = (
        f"Los siguientes son los análisis parciales de cada fragmento del documento completo:\n\n"
        f"{combined}\n\n"
        f"{reduce_user_suffix}"
    )
    return call_ai_unified(
        db, [{"role": "user", "content": reduce_prompt}],
        system=reduce_system, module=module, user_id=user_id, max_tokens=reduce_tokens,
    )


def _coste_por_hora_vigente(perfiles: list, fecha) -> float | None:
    """El coste/hora que estaba vigente en esa fecha, o `None` si no hay.

    Auditoria 2026-09: esto era una clausura dentro de `_project_internal_cost`,
    que con ella llegaba a complejidad 16. Y no es un trozo de ese calculo: es
    una pregunta con nombre propio —«cuanto costaba la hora de esta persona el
    dia 15 de marzo»— que ademas tiene una regla de desempate que merece estar
    escrita en un sitio donde se pueda leer.

    La regla: gana el perfil cuya vigencia `[valid_from, valid_to]` contiene la
    fecha. Si ninguno la contiene —la imputacion es anterior al primer perfil
    registrado, que pasa al dar de alta a alguien con historico— se usa **el
    abierto mas reciente**, es decir el vigente hoy. Es una aproximacion
    deliberada: mejor el coste actual que ninguno, y el porcentaje de cobertura
    que devuelve la funcion que llama dice cuanto se calculo asi.
    """
    if not perfiles:
        return None
    for perfil in perfiles:
        desde, hasta = perfil.valid_from, perfil.valid_to
        if desde and fecha < desde:
            continue
        if hasta is not None and fecha > hasta:
            continue
        return float(perfil.cost_per_hour or 0)

    abiertos = [p for p in perfiles if p.valid_to is None]
    if abiertos:
        abiertos.sort(key=lambda p: p.valid_from or 0, reverse=True)
        return float(abiertos[0].cost_per_hour or 0)
    return None


def _perfiles_por_usuario(db: Session, UserCostProfile, imputaciones: list) -> dict:
    """Los perfiles de coste de todos los implicados, en una sola consulta.

    Se carga de golpe y no por imputacion a proposito: un proyecto con mil
    imputaciones serian mil consultas, y el calculo lo dispara un panel.
    """
    ids = {i.user_id for i in imputaciones if i.user_id}
    if not ids:
        return {}
    por_usuario: dict = {}
    for fila in db.query(UserCostProfile).filter(
            UserCostProfile.user_id.in_(list(ids))).all():
        por_usuario.setdefault(fila.user_id, []).append(fila)
    return por_usuario


def _coste_de_una_imputacion(imp, horas: float, perfiles_por_usuario: dict,
                             tarifa_de_respaldo: float) -> tuple[float, bool]:
    """Lo que costo esa imputacion, y si sale de un dato real.

    La cascada de fuentes, en orden: el importe ya calculado en la fila, el
    coste/hora vigente de esa persona, y como ultimo recurso una tarifa global.
    El booleano de vuelta es lo que alimenta el `coverage_pct`, que es la forma
    honesta de decir cuanto de este numero es dato y cuanto es estimacion.
    """
    if imp.cost_amount is not None and imp.cost_amount > 0:
        return float(imp.cost_amount), True

    tarifa = (_coste_por_hora_vigente(perfiles_por_usuario.get(imp.user_id, []), imp.date)
              if imp.user_id else None)
    if tarifa is not None and tarifa > 0:
        return horas * tarifa, True
    return horas * tarifa_de_respaldo, False


def _project_internal_cost(db: Session, project_id: str) -> dict:
    """Calcula el coste INTERNO de un proyecto (lo que gastamos en sueldos +
    overhead), no lo que facturamos al cliente.

    Item #83: antes Oracle solo conocía ``hours × billing_rate`` (revenue).
    Para detectar pérdidas reales necesitamos comparar el presupuesto contra
    el coste real, que viene de ``UserCostProfile.cost_per_hour`` (salario +
    impuestos + overhead) por user, válido en la fecha de cada imputación.

    Cascada de fuentes (en orden de preferencia):
      1. ``Imputation.cost_amount`` si está populado → usarlo directamente.
      2. ``hours × UserCostProfile.cost_per_hour`` válido para esa fecha.
      3. ``hours × AI_REVENUE_HOURLY_RATE_FALLBACK`` (último recurso).

    Devuelve ``{"cost_eur": float, "method": str, "coverage_pct": float}``
    donde ``coverage_pct`` indica qué porcentaje de las horas se calculó con
    datos reales (cost_amount o cost_profile) vs fallback global.
    """
    return _costes_internos(db, [project_id])[project_id]


def _costes_internos(db: Session, project_ids: list) -> dict:
    """El coste interno de varios proyectos con dos consultas: `{project_id: {"cost_eur", "method", "coverage_pct"}}`.

    Punto 41 (09-12-2026, casos 5 y 7 de RENDIMIENTO): antes, por proyecto, sus imputaciones enteras y sus perfiles
    de coste (dos consultas por proyecto, y dos veces por proyecto en el Oracle). Ahora solo las columnas que usa el
    cálculo, de todos los proyectos a la vez, y los perfiles de todas las personas implicadas.
    """
    from app.models.user_cost import UserCostProfile
    from app.core.config import settings as _s

    fallback_rate = float(getattr(_s, "AI_REVENUE_HOURLY_RATE_FALLBACK", 85.0) or 85.0)
    por_proyecto: dict = {pid: [] for pid in project_ids}
    if project_ids:
        for imp in db.query(Imputation.project_id, Imputation.user_id, Imputation.hours, Imputation.cost_amount,
                            Imputation.date).filter(Imputation.project_id.in_(list(set(project_ids)))).all():
            por_proyecto[imp.project_id].append(imp)
    profiles_by_user = _perfiles_por_usuario(db, UserCostProfile, [i for imps in por_proyecto.values() for i in imps])
    return {pid: _coste_interno(imps, profiles_by_user, fallback_rate) for pid, imps in por_proyecto.items()}


def _costes_internos_sumados(db: Session, project_ids: list) -> dict:
    """``{pid: {"cost_eur", "personas"}}``: la cascada de `_project_internal_cost`, sumando en la base lo que ya trae
    importe, y cuántas personas distintas han imputado al proyecto.

    PENDIENTE 78 (13-12-2026, demo de 10 años): `_costes_internos` traía cada imputación a Python (≈900 por proyecto,
    ≈90 000 para un lote de la lista de proyectos). Ahora una pasada agrupada por proyecto y persona (la cubre el
    índice `ix_imputaciones_proyecto_persona`, migración 360) suma las que traen `cost_amount` (el 96 % en la demo) y
    da el equipo; a Python solo llegan las que necesitan perfil de coste o tarifa de respaldo, con la misma regla
    (`_coste_de_una_imputacion`). Mismo resultado, redondeado a céntimos como `cost_eur`.
    """
    from sqlalchemy import and_, case, func, or_
    from app.models.user_cost import UserCostProfile
    from app.core.config import settings as _s

    ids = list(dict.fromkeys(project_ids))
    total = dict.fromkeys(ids, 0.0)
    personas = dict.fromkeys(ids, 0)
    if not ids:
        return {}
    con_importe = and_(Imputation.hours > 0, Imputation.cost_amount > 0)
    for pid, _uid, suma in db.query(
            Imputation.project_id, Imputation.user_id,
            func.sum(case((con_importe, Imputation.cost_amount), else_=0))).filter(
            Imputation.project_id.in_(ids)).group_by(Imputation.project_id, Imputation.user_id).all():
        total[pid] += float(suma or 0)
        personas[pid] += 1
    resto = db.query(Imputation.project_id, Imputation.user_id, Imputation.hours, Imputation.cost_amount,
                     Imputation.date).filter(Imputation.project_id.in_(ids), Imputation.hours > 0,
                                             or_(Imputation.cost_amount.is_(None), Imputation.cost_amount <= 0)).all()
    if resto:
        fallback_rate = float(getattr(_s, "AI_REVENUE_HOURLY_RATE_FALLBACK", 85.0) or 85.0)
        perfiles = _perfiles_por_usuario(db, UserCostProfile, resto)
        for imp in resto:
            total[imp.project_id] += _coste_de_una_imputacion(imp, float(imp.hours), perfiles, fallback_rate)[0]
    return {pid: {"cost_eur": round(total[pid], 2), "personas": personas[pid]} for pid in ids}


def _coste_interno(imps: list, profiles_by_user: dict, fallback_rate: float) -> dict:
    """El coste interno de las imputaciones de un proyecto (ver `_project_internal_cost`)."""
    if not imps:
        return {"cost_eur": 0.0, "method": "no_data", "coverage_pct": 0.0}

    total_cost = 0.0
    real_hours = 0.0
    fallback_hours = 0.0

    for imp in imps:
        hours = float(imp.hours or 0)
        if hours <= 0:
            continue
        coste, con_dato_real = _coste_de_una_imputacion(
            imp, hours, profiles_by_user, fallback_rate)
        total_cost += coste
        if con_dato_real:
            real_hours += hours
        else:
            fallback_hours += hours

    total_hours = real_hours + fallback_hours
    coverage = (real_hours / total_hours * 100) if total_hours > 0 else 0.0

    if fallback_hours == 0 and real_hours > 0:
        method = "cost_profile"
    elif real_hours == 0:
        method = "fallback_only"
    else:
        method = "mixed"

    return {"cost_eur": round(total_cost, 2), "method": method, "coverage_pct": round(coverage, 1)}


def _scope_query_by_org(q, model, user_org):
    """Apply organization_id filter to a query if user is not superadmin.

    Centraliza el patrón ``if user_org and hasattr(model, ...): q.filter(...)``
    para reusarlo en helpers Oracle. Devuelve la query (mutable) ya filtrada.
    """
    if user_org and hasattr(model, "organization_id"):
        return q.filter(getattr(model, "organization_id") == user_org)  # noqa: B009
    return q


def _severity_from_probability(probability: float, db=None, org_id=None) -> str:
    """Probabilidad → critical/high/medium, con la escala común (`app.core.escalas`).

    Segunda auditoría 2026-11 (hallazgo 17): eran `> 0.75` / `> 0.5` propios;
    ahora `>=` RISK_PROBABILITY_* (0,75/0,50 por defecto) y suelo «medium».
    """
    from app.core.escalas import nivel_por_probabilidad
    return nivel_por_probabilidad(probability, db=db, org_id=org_id, suelo="medium")
