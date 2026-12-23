"""BI Data Storytelling — generates executive narrative from the catalogue KPIs.

24-11-2026 (cierre de F5, docs/MOTOR_ANALITICO.md §15.2): los KPI salen del catálogo único del
motor, del informe de sistema `exec_kpi_summary` del generador único (`analitica/informes.py`),
ejecutado con la identidad de sistema de la empresa (proceso `narrativa`): la misma cifra que BI,
Nexus y las teselas, con métrica, versión y recibo por KPI. Antes salía del resumen de KPI del motor de consultas antiguo (`query_engine`).

Flow:
  1. Pull KPI context from the catalogue (generador único, identidad de sistema)
  2. Check Redis cache (TTL 1h)
  3. Call AI provider (provider-agnostic: Claude, GPT-4, Gemini, etc.)
  4. Cache and return

Resolution order for AI provider:
  - Default configured provider for organization
  - Fallback to any available provider (if primary fails)
  - Error message if no providers available

Public API:
    generate_narrative(org_id, lang=None, user_id=None) -> dict

Auditoria 2026-11 (hallazgo 30): sin `lang`, el idioma es el del usuario / la
organizacion (`formato_regional.idioma`, `"es"` solo de ultimo respaldo), y los
importes van en la moneda de la organizacion, no en `€` fijo.
"""
from __future__ import annotations

import hashlib
import json
import logging
from typing import Optional
from app.core.config import settings  # topes de tokens de IA (19-11-2026)
from app.services.textos_de_salida import texto
from app.core.resumen_de_error import resumen_de_error
from app.services.analitica import informes
from app.services.analitica.gobierno.sistema import identidad_de_sistema
from app.services.analytics_service import cache_get, cache_set
from app.services.formato_regional import formatear_importe, nombre_del_idioma

logger = logging.getLogger(__name__)

STORYTELLING_PROMPT = """Eres el analista de negocio de la empresa{sector}.
Tu trabajo es escribir un resumen ejecutivo conciso (máximo 5 párrafos) en {lang}
basándote exclusivamente en los siguientes KPIs del período actual.

No inventes datos. Si un valor es None o 0, indícalo como "sin datos".
Los importes están en {moneda} (símbolo «{simbolo}»).
Usa un tono profesional, orientado a decisiones. Incluye:
  1. Estado general del portfolio de proyectos (activos, margen medio y proyectos en riesgo alto)
  2. Actividad y facturabilidad (horas del mes, % facturable)
  3. Pipeline comercial (revenue ponderado y oportunidades abiertas)
  4. Servicio (tickets abiertos) y riesgos o alertas relevantes
  5. Recomendación ejecutiva de 1 frase
Ignora la clave «origenes» (es la trazabilidad de cada cifra).

KPIs:
{kpis_json}
"""



def _sector(org_id: Optional[str]) -> str:
    """` (sector: X)` si la empresa lo configuro (`COMPANY_SECTOR`); vacio si no.

    18-11-2026: el prompt decia «una empresa de consultoria IT» para todas.
    """
    try:
        from app.db.session import SessionLocal
        from app.services.settings_service import get_runtime_str
        db = SessionLocal()
        from app.db.contexto_de_tenant import fijar_contexto as _fijar_contexto
        _fijar_contexto(db, org_id, "ajustes globales")  # auditoría 22-11-2026: TENANT_SESION_SIN_CONTEXTO=cerrar
        try:
            valor = (get_runtime_str(db, "COMPANY_SECTOR", org_id) or "").strip()
        finally:
            db.close()
    except Exception:
        logger.debug("_sector: ajuste no legible", exc_info=True)
        valor = ""
    return f" (sector: {valor})" if valor else ""


def _to_number(value, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except Exception:
        logger.debug("Storytelling _to_number coercion failed for value=%r; using default", value, exc_info=True)
        return default


def _build_cache_key(org_id: Optional[str], lang: str) -> str:
    # Versioned key to invalidate stale narratives after KPI/LLM improvements.
    # v3 (revisión 2026-11): con el idioma, y fuera las narrativas cortadas a
    # media frase que guardó la v2.
    # v4 (24-11-2026): KPI del catálogo único. v5 (30-11-2026): margen, oportunidades y riesgo.
    raw = f"bi_narrative:v5:{org_id or 'global'}:{lang}"
    return hashlib.md5(raw.encode()).hexdigest()  # noqa: S324


#: Informe de sistema del que salen los KPI de la narrativa, y el nombre de cada KPI.
INFORME_DE_KPI = "exec_kpi_summary"
KPI_DE_METRICA = {
    "proyectos_activos": "active_projects",
    "horas_imputadas": "hours_mtd",
    "porcentaje_facturable": "billability_pct",
    "pipeline_ponderado": "pipeline_weighted",
    "tickets_abiertos": "open_tickets",
    # F5b (30-11-2026, docs/MOTOR_ANALITICO.md §17.5): vuelven con métricas escalares del catálogo.
    "margen_medio_proyectos": "avg_margin_pct",
    "oportunidades_abiertas": "open_opps",
    "proyectos_riesgo_alto": "high_risk_projects",
}


def kpis_del_catalogo(db, org_id: str) -> dict:
    """Los KPI del informe `exec_kpi_summary` con la identidad de sistema de la empresa.

    Cada KPI lleva su origen en `origenes` (métrica, versión, recibo); uno que el catálogo no sirve
    (p. ej. en borrador) queda en None con su motivo, y la narrativa lo dice como «sin datos».
    """
    r = informes.ejecutar(db, identidad_de_sistema(org_id, "narrativa"), INFORME_DE_KPI)
    kpis: dict = {"source": "catalogo", "origenes": {}}
    for b in r["bloques"]:
        nombre = KPI_DE_METRICA.get(b["metrica"], b["metrica"])
        if b.get("error"):
            kpis[nombre] = None
            kpis["origenes"][nombre] = {"metrica": b["metrica"], "motivo": (b["error"] or {}).get("code")}
            continue
        filas = b.get("filas") or []
        try:
            kpis[nombre] = round(float(filas[0][-1] or 0), 2) if filas else 0.0
        except (TypeError, ValueError, IndexError):
            kpis[nombre] = None
        kpis["origenes"][nombre] = {"metrica": b["metrica"], "version": b.get("version"),
                                    "recibo": (b.get("recibo") or {}).get("id")}
    return kpis


def _get_kpi_context(org_id: Optional[str]) -> dict:
    """KPI del catálogo (sesión propia con el contexto de la empresa)."""
    if not org_id:
        return {"source": "unavailable", "error": texto("ok.sin_empresa")}
    try:
        from app.db.contexto_de_tenant import fijar_contexto as _fijar_contexto
        from app.db.session import SessionLocal
        db = SessionLocal()
        _fijar_contexto(db, org_id, "narrativa del catálogo")
        try:
            return kpis_del_catalogo(db, org_id)
        finally:
            db.close()
    except Exception as exc:
        logger.warning("Catalogue KPI fetch failed, using minimal context: %s", exc)
        return {"source": "unavailable", **resumen_de_error(exc)}


def _regional(org_id: Optional[str], user_id: Optional[str], lang: Optional[str]) -> tuple[str, str, str]:
    """(idioma, codigo de moneda, simbolo) de la organizacion / el usuario."""
    # import tardío: los tests sustituyen `idioma`
    from app.services.formato_regional import codigo_de_moneda, idioma, simbolo_de_moneda
    try:
        from app.db.session import SessionLocal
        db = SessionLocal()
        from app.db.contexto_de_tenant import fijar_contexto as _fijar_contexto
        _fijar_contexto(db, org_id, "formato regional global")  # auditoría 22-11-2026: TENANT_SESION_SIN_CONTEXTO=cerrar
    except Exception:
        logger.debug("_regional: sin sesion; ajustes globales", exc_info=True)
        db = None
    try:
        return (lang or idioma(db, user_id=user_id, org_id=org_id),
                codigo_de_moneda(db, org_id), simbolo_de_moneda(db, org_id))
    finally:
        if db is not None:
            db.close()


def generate_narrative(
    org_id: Optional[str] = None,
    lang: Optional[str] = None,
    force_refresh: bool = False,
    user_id: Optional[str] = None,
) -> dict:
    """Generate (or return cached) executive narrative for the given org.

    Returns:
        {
            "narrative": "...",
            "kpis": {...},
            "lang": "es",
            "cached": True/False,
            "source": "olap" | "postgresql" | "unavailable"
        }
    """

    lang, moneda, simbolo = _regional(org_id, user_id, lang)
    cache_key = _build_cache_key(org_id, lang)

    if not force_refresh:
        cached = cache_get(cache_key)
        if cached:
            logger.debug("Storytelling cache hit for org=%s", org_id)
            return {**cached, "cached": True}

    kpis = _get_kpi_context(org_id)

    # Build prompt
    lang_label = nombre_del_idioma(lang)
    prompt_text = STORYTELLING_PROMPT.format(
        sector=_sector(org_id),
        lang=lang_label,
        moneda=moneda,
        simbolo=simbolo,
        kpis_json=json.dumps(kpis, ensure_ascii=False, indent=2),
    )

    narrative_text = ""
    try:
        from app.db.session import SessionLocal
        from app.services.ai_provider_service import call_ai
        from app.services.formato_regional import instruccion_de_idioma

        db = SessionLocal()
        from app.db.contexto_de_tenant import fijar_contexto as _fijar_contexto
        _fijar_contexto(db, org_id, "IA sin empresa")  # auditoría 22-11-2026: TENANT_SESION_SIN_CONTEXTO=cerrar
        try:
            narrative_text = call_ai(
                db,
                messages=[{"role": "user", "content": prompt_text}],
                system="Eres un analista financiero ejecutivo. " + instruccion_de_idioma(lang),
                module="bi_storytelling",
                user_id=None,
                max_tokens=settings.AI_MEDIUM_ANSWER_MAX_TOKENS,
                is_superadmin=False,
                organization_id=org_id,
            )
        finally:
            db.close()

        # Revisión 2026-11: cualquier aviso de la IA (sin proveedor, error del
        # proveedor…) va a la plantilla; antes sólo se reconocía uno y el texto
        # del error se enseñaba y se guardaba una hora como si fuera el resumen.
        from app.services.ai_provider_service import es_aviso_de_ia
        if not narrative_text or es_aviso_de_ia(narrative_text):
            raise RuntimeError("La IA no dio un resumen")
    except Exception as exc:
        logger.warning("LLM narrative generation failed: %s", exc)
        narrative_text = _fallback_narrative(kpis, lang, simbolo)

    result = {
        "narrative": narrative_text,
        "kpis": kpis,
        "lang": lang,
        "cached": False,
        "source": kpis.get("source", "unknown"),
    }

    try:
        cache_set(cache_key, result, ttl_seconds=3600)
    except Exception as exc:  # motivo: cache opcional; el resultado ya se calculo
        logger.debug("Cache write failed (non-fatal): %s", exc)

    return result


def _fallback_narrative(kpis: dict, lang: str, simbolo: str) -> str:
    """Simple template fallback when LLM is unavailable (KPI del catálogo; None = sin datos)."""

    def entero(v): return int(_to_number(v))
    def decimal(v): return formatear_importe(_to_number(v), "", decimales=1, idioma=lang).strip()

    # 30-11-2026: del catálogo en es/en/zh (antes castellano o inglés fijos, sin chino).
    # 16-12-2026: solo se cuenta lo que tiene dato. Una métrica sin certificar salía como «0 proyectos en curso».
    frases = [texto(f"bi.narrativa.{clave}", lang, **{variable: valor(kpis[kpi])}) for kpi, clave, variable, valor in (
        ("active_projects", "proyectos", "n", entero),
        ("hours_mtd", "horas", "horas", decimal),
        ("billability_pct", "facturable", "facturable", decimal),
        ("pipeline_weighted", "pipeline", "pipeline",
         lambda v: formatear_importe(round(_to_number(v), 0), simbolo, idioma=lang)),
        ("open_tickets", "tickets", "n", entero),
        ("avg_margin_pct", "margen", "margen", decimal),
        ("open_opps", "oportunidades", "n", entero),
        ("high_risk_projects", "riesgo", "n", entero),
    ) if kpis.get(kpi) is not None]
    return texto("bi.narrativa.cabecera", lang) + ("".join(frases).strip() or texto("bi.narrativa.sin_datos", lang))
