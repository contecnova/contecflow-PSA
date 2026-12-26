"""Guarda: nada en duro que deba ser configuracion o constante (barrido 2026-11).

Solo cubre las categorias que se detectan sin falsos positivos. Cada excepcion va
en una lista explicita con su motivo; anadir una entrada exige justificarla.

Fuera de alcance a proposito: tests, migraciones de Alembic (historicas por
naturaleza) y datos de demostracion (`app/db/seed*`).
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
APP = RAIZ / "app"


def _ficheros():
    for p in sorted(APP.rglob("*.py")):
        rel = p.relative_to(RAIZ).as_posix()
        if rel.startswith("app/db/seed"):
            continue
        yield rel, p.read_text(encoding="utf-8")


def _cadenas(src: str):
    """(linea, valor) de cada literal de texto que no es un docstring."""
    arbol = ast.parse(src)
    docs = set()
    for n in ast.walk(arbol):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body:
            primero = n.body[0]
            if isinstance(primero, ast.Expr) and isinstance(primero.value, ast.Constant):
                docs.add(id(primero.value))
    for n in ast.walk(arbol):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs:
            yield n.lineno, n.value


# ── 1. Zonas horarias IANA ────────────────────────────────────────────────────
# La zona por defecto es `settings.DEFAULT_TIMEZONE` (y el ajuste por empresa).
_ZONA = re.compile(r"^(Europe|America|Asia|Africa|Australia|Atlantic|Pacific|Indian)/[A-Za-z_]+$")
_ZONA_PERMITIDA = {
    "app/core/config.py": "es la definicion de DEFAULT_TIMEZONE",
}


def test_sin_zona_horaria_literal():
    malos = [f"{rel}:{ln} {v!r}" for rel, src in _ficheros() if rel not in _ZONA_PERMITIDA
             for ln, v in _cadenas(src) if _ZONA.match(v)]
    assert not malos, "Zona horaria en duro; usa settings.DEFAULT_TIMEZONE:\n" + "\n".join(malos)


# ── 2. Locales BCP-47 ('es-ES') ───────────────────────────────────────────────
_LOCALE = re.compile(r"^[a-z]{2}[-_][A-Z]{2}$")
_LOCALE_PERMITIDO = {
    "app/core/config.py": "defaults de AZURE_STT_LANGUAGE / GOOGLE_STT_LANGUAGE",
    "app/services/formato_regional.py": "tabla idioma -> region por defecto (_REGION_POR_DEFECTO)",
}


def test_sin_locale_literal():
    malos = [f"{rel}:{ln} {v!r}" for rel, src in _ficheros() if rel not in _LOCALE_PERMITIDO
             for ln, v in _cadenas(src) if _LOCALE.match(v)]
    assert not malos, "Locale en duro; usa formato_regional.a_bcp47 / los ajustes:\n" + "\n".join(malos)


# ── 3. Idioma de respaldo ─────────────────────────────────────────────────────
# `or "es"` / `TEXTOS["es"]` como respaldo: va formato_regional.IDIOMA_DE_RESPALDO
# o settings.DEFAULT_LANGUAGE. Las CLAVES "es" de los catalogos de textos son datos.
# PENDIENTE 64 (10-12-2026, DECISIONES §9): tambien `idioma: str = "es"` / `idioma="es"` (van a `None` y la
# cadena `formato_regional.idioma_en_curso`), `return "es"`, `texto(clave, "es")` y una constante de respaldo
# con literal: el unico literal es el default de `DEFAULT_LANGUAGE` en `app/core/config.py`.
_RESPALDO = re.compile(r"""\bor\s+["']es["']|\[\s*["']es["']\s*\]|else\s+["']es["']"""
                       r"""|\bidioma\s*(:\s*[\w\[\]]+\s*)?=\s*["']es["']|\breturn\s+["']es["']"""
                       r"""|\btexto\([^)]*,\s*["']es["']\s*[,)]|IDIOMA_DE_RESPALDO\s*(:\s*\w+\s*)?=\s*["']""")
_RESPALDO_PERMITIDO = {
    "app/services/formularios/adaptadores.py": "5 funciones con copia congelada en la migracion 242 (vigilante "
                                               "test_formularios_f7): ahi \"es\" es el idioma FUENTE del contenido",
}


def test_sin_idioma_de_respaldo_literal():
    malos = [f"{rel}:{i}" for rel, src in _ficheros() if rel not in _RESPALDO_PERMITIDO
             for i, linea in enumerate(src.splitlines(), 1) if _RESPALDO.search(linea)]
    assert not malos, "Idioma de respaldo en duro; usa IDIOMA_DE_RESPALDO / idioma_en_curso:\n" + "\n".join(malos)


# Frontend (PENDIENTE 64): un solo literal, `IDIOMA_DE_RESPALDO` de `frontend/src/i18n/cadenaDeIdioma.ts`.
_FRONT = RAIZ / "frontend" / "src"
# (`=== 'es'` no cuenta: el castellano es el idioma FUENTE de catálogos y formularios, no un respaldo.)
_RESPALDO_FRONT = re.compile(r"""(\|\||\?\?)\s*['"]es['"]|(?<![=!])=\s*['"]es['"]\s*\}|DateTimeFormat\(\s*['"]es['"]"""
                             r"""|IDIOMA_DE_RESPALDO\s*=\s*['"]|\b(lang|idioma)\s*=\s*['"]es['"]\s*[,)]""")


def test_frontend_sin_idioma_de_respaldo_literal():
    malos = []
    for p in sorted(list(_FRONT.rglob("*.ts")) + list(_FRONT.rglob("*.tsx"))):
        rel = p.relative_to(RAIZ).as_posix()
        if "__tests__" in rel or ".test." in rel or rel.endswith("i18n/cadenaDeIdioma.ts"):
            continue
        for i, linea in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if _RESPALDO_FRONT.search(linea):
                malos.append(f"{rel}:{i}")
    assert not malos, "Idioma de respaldo en duro; usa cadenaDeIdioma (IDIOMA_DE_RESPALDO / resolverIdioma):\n" + "\n".join(malos)


# ── 4. Correos electronicos ───────────────────────────────────────────────────
_CORREO = re.compile(r"[\w.+-]+@[\w-]+\.[a-z]{2,}")
_CORREO_PERMITIDO = {
    "app/core/config.py": "default de NOTIFICATION_EMAIL_FROM",
    "app/core/config_groups/proceso_config.py": "default del sujeto VAPID (mailto:) en la configuracion",
    "app/services/service_desk/workflow_designer_service.py": "plantilla de ejemplo con example.com (RFC 2606)",
    "app/services/importacion/clientes.py": "fila de ejemplo de la plantilla de importación con dominio .example (RFC 2606)",
    "app/services/importacion/cmdb.py": "fila de ejemplo de la plantilla de importación con dominio .example (RFC 2606)",
    "app/services/importacion/personas.py": "fila de ejemplo de la plantilla de importación con dominio .example (RFC 2606)",
    "app/services/importacion/proyectos.py": "fila de ejemplo de la plantilla de importación con dominio .example (RFC 2606)",
}
_NO_ES_CORREO = {"teamsApp@odata.bind"}  # anotacion OData de Microsoft Graph


def test_sin_correo_literal():
    malos = [f"{rel}:{ln} {v!r}" for rel, src in _ficheros() if rel not in _CORREO_PERMITIDO
             for ln, v in _cadenas(src) if _CORREO.search(v) and v not in _NO_ES_CORREO]
    assert not malos, "Correo en duro; va a Settings o a un ajuste:\n" + "\n".join(malos)


# ── 5. Tope de pagina ─────────────────────────────────────────────────────────
# PENDIENTE 115 (22-12-2026): cualquier tope numérico de un parámetro de página (`limit`, `limite`, `page_size`,
# `per_page`, `top`, `top_n`, `max_results`), no solo `le=200`. Los topes con nombre están en app/core/constantes.py.
_TOPE = re.compile(r"(Query|Field)\([^)]*\ble=200\b"
                   r"|\b(limit|limite|page_size|per_page|top|top_n|max_results)\s*:[^=\n]*=\s*Query\([^)\n]*\ble=\d+\b")
_TOPE_PERMITIDO: dict[str, str] = {}


def test_tope_de_pagina_centralizado():
    malos = [f"{rel}:{i}" for rel, src in _ficheros() if rel not in _TOPE_PERMITIDO
             for i, linea in enumerate(src.splitlines(), 1) if _TOPE.search(linea)]
    assert not malos, "Tope de pagina en duro; usa app.core.constantes.MAX_TAMANO_DE_PAGINA:\n" + "\n".join(malos)


# ── 6. Roles comparados como texto ────────────────────────────────────────────
from app.models.user import UserRole  # noqa: E402

_ROLES = "|".join(r.value for r in UserRole)
# `for role in [...]` es iterar, no comparar: queda fuera (lookbehind de `for `).
_ROL = re.compile(rf"""(?<!for )\b(?:role|user_role)\s*(?:==|!=|not\s+in|in)\s*[\(\[{{]?[^\n]*?["']({_ROLES})["']""")


def test_roles_por_enum():
    malos = [f"{rel}:{i}" for rel, src in _ficheros()
             for i, linea in enumerate(src.splitlines(), 1) if _ROL.search(linea)]
    assert not malos, "Rol comparado como texto; usa UserRole.<rol>:\n" + "\n".join(malos)


# ── 7. Marca en la salida que ve una persona ──────────────────────────────────
# En estos generadores (PDF, correo, SMS, emisor TOTP...) el nombre del producto
# sale de app.core.constantes. Identificadores tecnicos aparte.
_SALIDA = [
    "app/services/invoice_pdf.py", "app/services/report_pdf.py", "app/services/report_pdf_service.py",
    "app/services/signature_pdf.py", "app/api/v1/routers/auth_mfa.py",
    "app/api/v1/endpoints/bi_export.py", "app/services/auth_service/tokens_y_cookies.py",
    "app/services/collaboration/_email_digest.py", "app/services/cab_service/correo.py",
    "app/services/service_desk/sms_service.py", "app/services/service_desk/multichannel_service.py",
    "app/services/service_desk/change_management_service.py", "app/services/m365_bi_embed_service.py",
    "app/services/settings_service/generales.py", "app/models/white_label.py",
    # Prompts de IA y textos de Slack/Teams (barrido 2026-11, cierre)
    "app/api/v1/endpoints/ai_chat.py", "app/api/v1/endpoints/ai_modules.py",
    "app/api/v1/endpoints/ai_providers.py", "app/services/ai_modules/client_portal.py",
    "app/services/ai_modules/voice.py", "app/api/v1/endpoints/integrations_hub.py",
    "app/services/integrations.py",
]
_MARCA_TECNICA = re.compile(r"^(contecflow[.:_/-]|contecflowassist$|X-Contecflow-|Contecflow-Test/)", re.I)
# `/contecflow` es el nombre del comando de barra de Slack/Teams: un identificador
# que se registra en la app de Slack, no texto de marca.
_COMANDO_DE_BARRA = re.compile(r"/contecflow\b")


@pytest.mark.parametrize("rel", _SALIDA)
def test_marca_desde_constante(rel):
    src = (RAIZ / rel).read_text(encoding="utf-8")
    malos = [f"{rel}:{ln} {v[:60]!r}" for ln, v in _cadenas(src)
             if re.search("contecflow", _COMANDO_DE_BARRA.sub("", v), re.I) and not _MARCA_TECNICA.match(v)
             and not v.lstrip().startswith("#!/")]
    assert not malos, "Nombre del producto en duro; usa NOMBRE_DEL_PRODUCTO:\n" + "\n".join(malos)


def test_nombre_del_producto_sale_de_settings():
    from app.core.config import settings
    from app.core.constantes import NOMBRE_DEL_PRODUCTO
    assert NOMBRE_DEL_PRODUCTO == settings.PROJECT_NAME


# ── 8. Estados de ticket y de tarea ───────────────────────────────────────────
# Grupos de estados: `ESTADOS_DE_TICKET_*` (models/service_desk/_enums.py) y
# `ESTADOS_DE_TAREA_TERMINADOS` (models/task.py).
_ESTADOS_LITERALES = [
    (re.compile(r"""[\[\(\{]\s*["'](resolved|closed|cancelled)["']\s*,\s*["'](resolved|closed|cancelled)["']"""),
     "ESTADOS_DE_TICKET_RESUELTOS/_CERRADOS"),
    (re.compile(r"""["']new["']\s*,\s*["']assigned["']\s*,\s*["']in_progress["']"""), "ESTADOS_DE_TICKET_EN_CURSO/_ABIERTOS"),
    (re.compile(r"""[\[\(\{]\s*["']pending_client["']\s*,\s*["']pending_third["']\s*[\]\)\}]"""), "ESTADOS_DE_TICKET_EN_ESPERA"),
    (re.compile(r"""[\[\(\{]\s*["']done["']\s*,\s*["'](closed\s*["']\s*,\s*["'])?cancelled["']\s*[\]\)\}]"""), "ESTADOS_DE_TAREA_TERMINADOS"),
    (re.compile(r"""\[\s*["']p1_critical["']\s*,\s*["']p2_high["']\s*,\s*["']p3_medium["']\s*,\s*["']p4_low["']\s*\]"""), "PRIORIDADES_DE_TICKET"),
]
_ESTADOS_PERMITIDOS = {
    "app/services/ai_copilot_service.py": "estados de PROYECTO (closed/cancelled/archived), no de ticket",
    "app/models/service_desk/_enums.py": "es la definicion",
    "app/models/task.py": "es la definicion",
}


def test_estados_por_constante():
    malos = [f"{rel}:{i} -> {nombre}" for rel, src in _ficheros()
             if rel.startswith(("app/services/", "app/api/")) and rel not in _ESTADOS_PERMITIDOS
             for i, linea in enumerate(src.splitlines(), 1) if not linea.lstrip().startswith("#")
             for rx, nombre in _ESTADOS_LITERALES if rx.search(linea)]
    assert not malos, "Tupla de estados en duro; usa la constante del enum:\n" + "\n".join(malos)


def test_grupos_de_estados_coherentes_con_los_enums():
    from app.models.service_desk import TicketPriority, TicketStatus
    from app.models.service_desk._enums import (
        ESTADOS_DE_TICKET_ABIERTOS,
        ESTADOS_DE_TICKET_CERRADOS,
        ESTADOS_DE_TICKET_EN_CURSO,
        ESTADOS_DE_TICKET_EN_ESPERA,
        PRIORIDADES_DE_TICKET,
    )
    from app.models.task import ESTADOS_DE_TAREA_TERMINADOS, TaskStatus
    assert set(ESTADOS_DE_TICKET_ABIERTOS) | set(ESTADOS_DE_TICKET_CERRADOS) == {s.value for s in TicketStatus}
    assert not set(ESTADOS_DE_TICKET_ABIERTOS) & set(ESTADOS_DE_TICKET_CERRADOS)
    assert set(ESTADOS_DE_TICKET_EN_CURSO) | set(ESTADOS_DE_TICKET_EN_ESPERA) == set(ESTADOS_DE_TICKET_ABIERTOS)
    assert PRIORIDADES_DE_TICKET == tuple(p.value for p in TicketPriority)
    assert set(ESTADOS_DE_TAREA_TERMINADOS) <= {s.value for s in TaskStatus}


# ── 9. Valores que pasaron a Settings (cierre del barrido 2026-11) ────────────
# (fichero, patron que ya no debe aparecer, ajuste que lo sustituye)
_A_SETTINGS = [
    ("app/services/billing_reports_service/sla.py", r"timedelta\(hours=[24]\)", "SLA_AT_RISK_WINDOW_HOURS"),
    ("app/services/bookings_service/pipeline_e_informes.py", r"timedelta\(hours=2\)", "SLA_AT_RISK_WINDOW_HOURS"),
    ("app/services/service_desk/ai_auto_resolution_service.py",
     r"^(AUTO_CLOSE_HOURS_AFTER_RESOLUTION|VALIDATION_WINDOW_HOURS)\s*=\s*\d", "SD_AUTO_CLOSE_/SD_VALIDATION_WINDOW_HOURS"),
    ("app/services/service_desk/known_error_service.py", r"^KEDB_DEFAULT_REVIEW_DAYS\s*=\s*\d", "KEDB_DEFAULT_REVIEW_DAYS"),
    ("app/api/v1/endpoints/service_desk/problem_management.py", r"_days:\s*int\s*=\s*Field\(\d", "KEDB_DEFAULT_REVIEW_DAYS"),
    ("app/api/v1/endpoints/organizations.py", r"max_(users|projects):\s*int\s*=\s*\d", "ORG_DEFAULT_MAX_USERS/_PROJECTS"),
    ("app/core/constantes.py", r"1700|0\.32|=\s*[\"']Contecflow", "DEFAULT_PRODUCTIVE_HOURS_YEAR/DEFAULT_EMPLOYER_COST_PCT/PROJECT_NAME"),
]


@pytest.mark.parametrize("rel,patron,ajuste", _A_SETTINGS)
def test_valor_movido_a_settings(rel, patron, ajuste):
    src = (RAIZ / rel).read_text(encoding="utf-8")
    assert not re.search(patron, src, re.M), f"{rel}: valor en duro; usa {ajuste}"


def test_ajustes_nuevos_con_su_valor_de_siempre():
    from app.core.config import settings
    esperados = {
        "SLA_AT_RISK_WINDOW_HOURS": 2.0, "SD_AUTO_CLOSE_HOURS_AFTER_RESOLUTION": 72,
        "SD_VALIDATION_WINDOW_HOURS": 48, "KEDB_DEFAULT_REVIEW_DAYS": 90,
        "ORG_DEFAULT_MAX_USERS": 25, "ORG_DEFAULT_MAX_PROJECTS": 100,
        "DEFAULT_PRODUCTIVE_HOURS_YEAR": 1700.0, "DEFAULT_EMPLOYER_COST_PCT": 0.32,
    }
    campos = type(settings).model_fields
    assert {k: campos[k].default for k in esperados} == esperados


# ── 10. Paletas de los PDF ───────────────────────────────────────────────────
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


@pytest.mark.parametrize("rel", ["app/services/report_pdf_service.py", "app/services/signature_pdf.py"])
def test_pdf_sin_colores_propios(rel):
    malos = [f"{rel}:{ln} {v}" for ln, v in _cadenas((RAIZ / rel).read_text(encoding="utf-8")) if _HEX.match(v)]
    assert not malos, "Color en duro en un PDF; va a app/services/_pdf_marca.py:\n" + "\n".join(malos)


# ── 11. Frontend ─────────────────────────────────────────────────────────────
FRONT = RAIZ / "frontend" / "src"


def _fuentes_frontend():
    for p in sorted(list(FRONT.rglob("*.ts")) + list(FRONT.rglob("*.tsx"))):
        rel = p.relative_to(RAIZ).as_posix()
        if "/__tests__/" in rel or ".test." in rel or "/i18n/" in rel:
            continue
        yield rel, p.read_text(encoding="utf-8")


def test_frontend_sin_zona_horaria_por_defecto_en_duro():
    """La zona sale de la empresa (`useOrgSettings`) o del navegador; la lista, de constants/timezones.ts."""
    malos = [f"{rel}:{i}" for rel, src in _fuentes_frontend() if rel != "frontend/src/constants/timezones.ts"
             for i, linea in enumerate(src.splitlines(), 1) if "Europe/Madrid" in linea]
    assert not malos, "Zona horaria en duro en el frontend:\n" + "\n".join(malos)


def test_bpmn_mismo_target_namespace_en_frontend_y_backend():
    from app.services.bpmn_process_service import BPMN_TARGET_NAMESPACE
    front = (FRONT / "constants" / "bpmn.ts").read_text(encoding="utf-8")
    assert f"'{BPMN_TARGET_NAMESPACE}'" in front
    malos = [rel for rel, src in _fuentes_frontend() if "targetNamespace=\"http" in src]
    assert not malos, f"targetNamespace en duro: {malos}"


def test_las_excepciones_siguen_existiendo():
    """Una excepcion cuyo fichero ya no existe sobra: se quita de la lista."""
    for tabla in (_ZONA_PERMITIDA, _LOCALE_PERMITIDO, _CORREO_PERMITIDO, _TOPE_PERMITIDO, _ESTADOS_PERMITIDOS):
        for rel in tabla:
            assert (RAIZ / rel).exists(), f"excepcion obsoleta: {rel}"


# ── PENDIENTE 112 (22-12-2026): el texto crudo de una excepción no sale ───────
# `{"error": str(exc)}` llevaba a la API, la pantalla, la IA o un historial el texto interno de la excepción (en
# inglés, con URLs o cuerpos de terceros). Se usa `app.core.resumen_de_error.resumen_de_error(exc)`. `str(x.detail)`
# de un error con código sí vale: es el texto del catálogo.
_ERROR_CRUDO = re.compile(r"[\"']error[\"']\s*:\s*(str\((e|ex|exc|err|error|_e|_exc)\)|f[\"'][^\"']*\{(e|ex|exc|err)\})")


def test_sin_error_con_texto_de_excepcion():
    malos = [f"{rel}:{i}" for rel, src in _ficheros()
             for i, linea in enumerate(src.splitlines(), 1) if _ERROR_CRUDO.search(linea)]
    assert not malos, "Texto crudo de excepción en un resultado; usa resumen_de_error(exc):\n" + "\n".join(malos)


# ── PENDIENTE 114 (22-12-2026): moneda y «ahora» sin valores del servidor ─────
_EUR = re.compile(r"""\bor\s+["']EUR["']""")
#: Último respaldo cuando `DEFAULT_CURRENCY` del entorno está vacío (su valor por defecto en config.py es el mismo).
_EUR_PERMITIDO = {
    "app/services/formato_regional.py": "respaldo tras settings.DEFAULT_CURRENCY si el .env lo deja vacío",
    "app/services/settings_service/por_empresa.py": "respaldo tras el ajuste de la empresa y settings.DEFAULT_CURRENCY",
}


def test_sin_moneda_eur_de_respaldo():
    """La moneda que falta es la de la empresa (`moneda_de_empresa`), nunca «EUR» escrito en el código."""
    malos = [f"{rel}:{i}" for rel, src in _ficheros() if rel not in _EUR_PERMITIDO
             for i, linea in enumerate(src.splitlines(), 1) if _EUR.search(linea)]
    assert not malos, "Moneda en duro; usa moneda_de_empresa(db, registro=...):\n" + "\n".join(malos)
    for rel in _EUR_PERMITIDO:
        assert _EUR.search((RAIZ / rel).read_text(encoding="utf-8")), f"excepción que sobra: {rel}"


_RECEPTOR_DE_DATETIME = re.compile(r"(^|\.)(datetime|_?dt|dt_mod|_datetime)$")


def test_sin_datetime_now_sin_zona():
    """`datetime.now` sin zona (llamada sin argumentos) es la hora del servidor: `timeutil.today()`/`now_local()`/`utcnow_aware()`."""
    malos = []
    for rel, src in _ficheros():
        for n in ast.walk(ast.parse(src)):
            if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "now"
                    and not n.args and not n.keywords
                    and _RECEPTOR_DE_DATETIME.search(ast.get_source_segment(src, n.func.value) or "")):
                malos.append(f"{rel}:{n.lineno}")
    assert not malos, "`datetime.now` sin zona; usa app/core/timeutil:\n" + "\n".join(malos)


#: Cuota de `timedelta(<unidad>=<número>)` con literal en `app/services` y `app/api` (PENDIENTE 122, 22-12-2026).
#: Medido con este mismo recuento (AST) el 22-12-2026: 192; antes de pasar a ajustes 37 plazos de negocio (caducidades,
#: ventanas de detección, recordatorios, márgenes de refresco) había 234. Lo que queda es aritmética de calendario
#: (mañana, una semana, fin de mes, extremos de un informe, backoff). Un plazo de negocio nuevo va a un ajuste de
#: `app/core/config_groups/plazos_de_negocio_config.py`; la cuota solo baja: si se quita uno, bájala.
#: 23-12-2026: 193. La salud del FDE (`fde/salud._cuentas_vigentes`) busca las asignaciones con un día de margen a cada
#: lado del día UTC y luego decide con el día de cada empresa: calendario (husos), no un plazo de negocio.
# 25-12-2026 (PENDIENTE 173): +1, el último día de un mes en `metrics/costs.py` (calendario, no plazo de negocio).
CUOTA_TIMEDELTA_LITERAL = 194


def _timedelta_con_literal():
    encontrados = []
    for rel, src in _ficheros():
        if not rel.startswith(("app/services/", "app/api/")):
            continue
        for n in ast.walk(ast.parse(src)):
            if not isinstance(n, ast.Call):
                continue
            nombre = n.func.id if isinstance(n.func, ast.Name) else getattr(n.func, "attr", "")
            if nombre == "timedelta" and any(
                    isinstance(k.value, ast.Constant) and isinstance(k.value.value, (int, float))
                    and not isinstance(k.value.value, bool) for k in n.keywords):
                encontrados.append(f"{rel}:{n.lineno}")
    return encontrados


def test_sin_timedelta_de_negocio_literal():
    """Los plazos de negocio son ajustes; el número de `timedelta` con literal no puede crecer."""
    n = len(_timedelta_con_literal())
    assert n <= CUOTA_TIMEDELTA_LITERAL, (
        f"{n} timedelta con literal (cuota {CUOTA_TIMEDELTA_LITERAL}): si es un plazo de negocio, ajuste en "
        "app/core/config_groups/plazos_de_negocio_config.py; si es calendario, sube la cuota con motivo")
    assert n >= CUOTA_TIMEDELTA_LITERAL - 10, f"la cuota ({CUOTA_TIMEDELTA_LITERAL}) sobra: bájala a {n}"


def test_sin_limit_grande_literal():
    """Un `.limit(N)` con N > 500 usa `app/core/constantes.py` (MAX_LISTA_COMPLETA, MAX_LISTA_SIN_PAGINAR…)."""
    malos = []
    for rel, src in _ficheros():
        for n in ast.walk(ast.parse(src)):
            if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "limit"
                    and len(n.args) == 1 and isinstance(n.args[0], ast.Constant)
                    and isinstance(n.args[0].value, int) and n.args[0].value > 500):
                malos.append(f"{rel}:{n.lineno}")
    assert not malos, "`.limit(N>500)` literal; usa una constante de app/core/constantes.py:\n" + "\n".join(malos)


def test_sin_limite_de_peticiones_literal():
    """`@limiter.limit("N/minute")` no se escribe a mano: `settings.RATE_LIMIT_<TIPO>` (config_groups/limites_de_peticiones_config.py)."""
    malos = []
    for rel, src in _ficheros():
        for n in ast.walk(ast.parse(src)):
            if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "limit"
                    and isinstance(n.func.value, ast.Name) and n.func.value.id == "limiter"
                    and n.args and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str)):
                malos.append(f"{rel}:{n.lineno}")
    assert not malos, "límite de peticiones en duro; usa un ajuste RATE_LIMIT_*:\n" + "\n".join(malos)
