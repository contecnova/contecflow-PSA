"""Relleno genérico: ninguna tabla de la demo con menos de `MINIMO` filas (siempre el último, ORDEN 999).

Tras los módulos de dominio, recorre `Base.metadata` en orden de dependencias y, en cada tabla
con menos filas de las exigidas, crea las que faltan con valores verosímiles por tipo y nombre de
columna: fechas dentro de los 10 años, importes, enums válidos, códigos legibles, textos en
castellano; claves ajenas con filas existentes de la empresa demo; JSON copiado de filas
existentes (forma válida) o vacío con la forma que indica el nombre.

- Inserta con el ORM cuando la tabla tiene clase (respeta `default=`, `@validates`, herencia y
  escuchadores — p. ej. el encadenado de `audit_logs`); si no, INSERT core.
- Cada fila va en su SAVEPOINT con hasta `INTENTOS` intentos: una tabla que falla no tumba la
  siembra; el motivo queda en `ctx.relleno_fallos` y se imprime.
- `EXENTAS`: tablas que no deben tener datos de demo, cada una con su motivo (el vigilante
  `tests/test_siembra_historia_postgres.py` exige motivo y que la tabla siga existiendo).
- `SIEMPRE = True`: idempotente por sí mismo (solo crea lo que falta hasta el mínimo).
"""
from __future__ import annotations

import logging

import re
import time as _time
import uuid
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy import func, select
from sqlalchemy.types import TypeDecorator
import app.models  # noqa: F401 (registra todos los modelos)
import warnings
from app.db.base import Base
from app.db.contexto_de_tenant import con_empresa
from app.db.seed_parts.historia._flujos_bpm import completar_flujos_en_bpm
from app.db.seed_parts.historia.p985_ficheros import dar_ficheros
from app.models.user import UserStatus
from contextlib import nullcontext

logger = logging.getLogger(__name__)

ORDEN = 999
SIEMPRE = True
#: Filas mínimas por tabla.
MINIMO = 10
#: Mínimos mayores para tablas concretas («o más si se indica»).
#: Las de trabajo diario, en miles (10 años de uso). Las llenan los módulos de dominio con datos
#: coherentes; si alguno no llega, el relleno completa (y el medidor lo dice).
MINIMO_POR_TABLA: dict[str, int] = {
    "imputations": 100_000, "timesheets": 10_000, "tasks": 5_000, "absences": 3_000, "expenses": 3_000,
    "approval_requests": 3_000, "approval_request_steps": 3_000, "approval_decisions": 3_000,
    "invoices": 1_500, "invoice_lines": 3_000, "notifications": 3_000, "documents": 1_000,
    "document_versions": 1_000, "sd_tickets": 3_000, "sd_ticket_comments": 5_000, "sd_ticket_events": 5_000,
    "sd_ticket_time_logs": 3_000, "calendar_events": 2_000, "timer_sessions": 2_000, "threaded_comments": 3_000,
    "collaboration_messages": 5_000, "email_logs": 3_000, "resource_bookings": 1_000, "task_state_snapshots": 3_000,
    "opportunity_activities": 2_000, "change_requests": 500, "risks": 500, "epics": 500, "sprints": 500,
    "project_milestones": 500, "deliverables": 500, "client_contacts": 300, "contracts": 200,
    "opportunities": 300, "wiki_pages": 300, "sd_kb_articles": 300, "uat_test_cases": 1_000,
}
#: A partir de cuántas filas que falten se inserta por lotes (INSERT core) en vez de fila a fila (ORM).
DESDE_MASIVO = 200
LOTE_MASIVO = 1_000
#: Tablas que van siempre fila a fila (el ORM hace algo que el INSERT core se saltaría).
SOLO_FILA_A_FILA = frozenset({"audit_logs", "users"})
#: Intentos por fila contra la base (cada uno con valores nuevos) antes de rendirse con la tabla.
INTENTOS = 6
#: Intentos en memoria para dar con una combinación que no choque con la unicidad conocida.
INTENTOS_EN_MEMORIA = 60
#: Filas de muestra que se leen de cada tabla para copiar valores (JSON, estados…).
MUESTRA = 40

#: Tablas que no llevan datos de demo, con su motivo. Las mira también el medidor.
EXENTAS: dict[str, str] = {
    "claves_de_cifrado": "llavero de cifrado de la empresa: una versión inventada pasaría a cifrar con material falso "
                         "y lo cifrado no se podría leer",
    "audit_chain_checkpoints": "puntos de control de la cadena HMAC: uno inventado hace fallar la verificación de la "
                               "auditoría (los crea la verificación nocturna)",
    "audit_log_purge_permits": "permiso puntual para purgar la cadena de auditoría: sembrarlo abriría la purga",
    "almacenes_de_empresa": "dónde guarda la empresa sus ficheros (una por empresa): un modo o cifrado inventado deja "
                            "a la empresa sin documentos; la demo usa el almacén por defecto",
    "almacen_migraciones": "cola técnica de traslados entre almacenes de ficheros: el trabajador ejecutaría las "
                           "inventadas",
    "flujos_motor_viejo": "una fila por motor de flujos antiguo (M4, M5) en retirada; no admite otros motores",
    "workflow_queue": "cola de trabajos de flujos: el trabajador ejecutaría los inventados",
    "translation_cache": "caché de traducciones automáticas; se llena sola al traducir",
    "sem_embedding_cache": "caché de vectores del motor semántico; se llena sola al calcular",
    "conocimiento_fragmentos": "fragmentos del índice de conocimiento con su vector: los crea el indexador; uno inventado lleva texto en `embedding` y rompía la preparación de pgvector al arrancar (15-12-2026)",
    "resumen_imputaciones_estado": "hasta qué mes está resumida cada empresa: uno inventado hacía que el resumen se "
                                   "construyera solo desde ahí y el panel daba costes de menos (15-12-2026)",
    "resumen_imputaciones_mes": "resumen derivado de las imputaciones; lo construye `resumen_de_imputaciones`",
    "resumen_imputaciones_total": "acumulado del resumen de imputaciones; lo construye `resumen_de_imputaciones`",
    "fts_index": "índice de búsqueda de texto derivado de las demás tablas; lo mantiene el indexador",
    "resumenes_precalculados": "respuestas ya calculadas de presupuestos, rentabilidad y cumplimiento (PENDIENTE "
                               "147): una inventada se serviría como cifra real; las crea la pantalla o la tarea",
    "webauthn_credentials": "llaves de acceso (passkeys): una inventada obligaría a esa persona a entrar con una llave "
                            "que no existe",
}

#: Tablas con efectos fuera (SSO, integraciones, webhooks, IA) o que restringen o purgan (políticas,
#: retención, SoD): se siembran, pero apagadas, para que la demo no se bloquee ni llame a nadie.
APAGADAS = frozenset({
    "abac_policies", "ai_guardrail_policies", "ai_providers", "api_keys", "automation_rules", "alert_configs",
    "cmdb_discovery_providers", "collaboration_bot_apps", "collaboration_integrations",
    "collaboration_push_subscriptions", "collaboration_retention_policies", "grc_sod_rules", "integration_configs",
    "integration_connectors", "integration_instances", "oauth_apps", "politica_reglas", "politicas",
    "retention_policies", "scheduled_reports", "sd_autonomous_playbooks", "sd_change_blackouts", "sd_jira_configs",
    "sd_routing_rules", "sd_escalation_rules", "sd_sla_policies", "slack_configs", "sso_configs", "sw_config",
    "sem_config", "tenant_policy_packs", "webhooks", "webhooks_entrantes", "legal_holds", "collaboration_legal_holds",
    "portal_conversation_policies", "alm_uso_conexiones",
})
BANDERAS_DE_ENCENDIDO = re.compile(r"^(is_)?(active|activa|activo|enabled|default)$|_enabled$|^auto_|^notify_"
                                   r"|^requires_|^sync_|^usar_para")
#: Tablas cuyas fechas van siempre al pasado (una elevación o ventana viva cambiaría la demo de hoy).
EN_EL_PASADO = frozenset({"pam_elevaciones", "maintenance_windows", "sd_change_blackouts", "oauth_tokens",
                          "user_sessions", "client_sessions", "mfa_challenges", "codigos_de_verificacion"})


def _apagar(gen, fila: dict) -> None:
    for nombre, valor in fila.items():
        if isinstance(valor, bool) and BANDERAS_DE_ENCENDIDO.search(nombre):
            fila[nombre] = False


def _al_pasado(gen, fila: dict) -> None:
    tope = gen.ctx.hoy - timedelta(days=2)
    for nombre, valor in fila.items():
        if isinstance(valor, datetime) and valor.date() > tope:
            fila[nombre] = valor - timedelta(days=(valor.date() - tope).days + gen.ctx.rng.randint(0, 60))
        elif isinstance(valor, date) and not isinstance(valor, datetime) and valor > tope:
            fila[nombre] = tope - timedelta(days=gen.ctx.rng.randint(0, 60))


def _ajuste_pam(gen, fila: dict) -> None:
    fila["estado"] = gen.ctx.elegir(("caducada", "caducada", "rechazada", "cancelada", "revocada"))


def _de_catalogo(gen, fila: dict, campo: str, catalogo: str) -> None:
    """El valor tiene que existir en el catálogo configurable de la empresa (`value`)."""
    valores = gen.valores_de_catalogo(catalogo, fila.get("organization_id"))
    if valores:
        fila[campo] = gen.ctx.elegir(valores)


def _ajuste_cronometro_terminado(gen, fila: dict) -> None:
    """Un cronómetro en marcha por persona (índice parcial): los de la historia, todos parados."""
    inicio = fila.get("started_at") or gen.ctx.instante()
    fila["started_at"] = inicio
    fila["ended_at"] = inicio + timedelta(minutes=gen.ctx.rng.randint(15, 240))


def _ajuste_persona_de_relleno(gen, fila: dict) -> None:
    """Las personas que crea el relleno (para cubrir claves únicas) son bajas antiguas: no entran ni
    cuentan como plantilla activa (la plantilla con historia la siembran los módulos de personas)."""
    fila.update(is_active=False, status=UserStatus.inactive, is_superadmin=False)
    fila.pop("hashed_password", None)


def _ajuste_periodo_cerrado(gen, fila: dict) -> None:
    """Solo meses ya pasados (cerrar el mes en curso bloquearía imputar hoy)."""
    meses = (gen.ctx.hoy.year - gen.ctx.inicio.year) * 12 + gen.ctx.hoy.month - 2
    atras = gen.ctx.rng.randint(1, max(meses, 1))
    total = gen.ctx.hoy.year * 12 + gen.ctx.hoy.month - 1 - atras
    fila["anio"], fila["mes"] = total // 12, total % 12 + 1


def _ajuste_votos_de_comite(gen, fila: dict) -> None:
    """ck_votos_de_comite_un_cambio: comité «proyecto» con petición de cambio o «itil» con cambio de SD."""
    if fila.get("change_request_id"):
        fila.update(comite="proyecto", sd_change_id=None)
    else:
        fila.update(comite="itil")


def _ajuste_fuente_de_uso(campo: str):
    """PENDIENTE 165: la fuente de uso de software es una del registro (antes, el nombre de una empresa inventada, y la
    sincronización del worker fallaba). Una lectura lleva la fuente de su conexión y está terminada."""
    def ajuste(gen, fila: dict) -> None:
        # import tardío: los conectores solo hacen falta al sembrar estas tablas
        from app.services.alm_uso.proveedores import proveedores
        fila[campo] = gen.ctx.elegir([p.clave for p in proveedores()])
        if fila.get("conexion_id") and campo == "proveedor":
            conexiones = Base.metadata.tables["alm_uso_conexiones"]
            fila[campo] = gen.db.execute(select(conexiones.c.proveedor).where(
                conexiones.c.id == fila["conexion_id"])).scalar() or fila[campo]
            fila["estado"] = "ok"
    return ajuste


#: Ajustes por tabla tras generar la fila (restricciones CHECK entre columnas que no se deducen).
AJUSTES: dict = {
    "votos_de_comite": _ajuste_votos_de_comite,
    # PENDIENTE 166: sin imágenes inventadas; la aplicación y el portal enseñaban un logotipo roto.
    "org_brandings": lambda g, f: f.update(logo_clave=None, logo_url=None, favicon_url=None),
    "alm_uso_conexiones": _ajuste_fuente_de_uso("proveedor"),
    "alm_uso_sincronizaciones": _ajuste_fuente_de_uso("proveedor"),
    "alm_uso_evidencias": _ajuste_fuente_de_uso("fuente"),
    "alm_uso_mapeos": _ajuste_fuente_de_uso("fuente"),
    "alm_uso_derechos": _ajuste_fuente_de_uso("fuente"),
    "pam_elevaciones": _ajuste_pam,
    "periodos_cerrados": _ajuste_periodo_cerrado,
    "oauth_tokens": lambda g, f: f.update(revoked=True),
    "users": _ajuste_persona_de_relleno,
    "timer_sessions": _ajuste_cronometro_terminado,
    # 15-12-2026: sin idioma propio inventado (al admin le tocaba «zh» al azar y el servidor le escribía en chino
    # con la pantalla en castellano): sigue la cadena navegador → empresa → instalación.
    "user_preferences": lambda g, f: f.update(language=None),
    "supplier_services": lambda g, f: _de_catalogo(g, f, "service_type", "custom_supplier_service_types"),
    "supplier_pricing_lines": lambda g, f: _de_catalogo(g, f, "unit", "custom_supplier_billing_units"),
    # 13-12-2026: la base de un nivel propio es uno de los cuatro de D6 (antes un texto inventado que tiraba la
    # ficha de los tickets) y el nombre no va vacío.
    "niveles_de_clasificacion": lambda g, f: f.update(
        base=g.ctx.elegir(("publico", "interno", "confidencial", "restringido")),
        nombre=f.get("nombre") or g.ctx.elegir(TITULOS)),
}

FRASES = (
    "Revisión acordada con el cliente en la reunión de seguimiento mensual.",
    "Pendiente de validar por el responsable del área antes del cierre del trimestre.",
    "Se detectó durante la auditoría interna y se planificó su corrección.",
    "Incluye la migración de datos históricos y la formación a los usuarios clave.",
    "Mejora solicitada por el comité de dirección para reducir tiempos de entrega.",
    "Documentado en la wiki del proyecto con el procedimiento paso a paso.",
    "Requiere aprobación del presupuesto adicional por parte de finanzas.",
    "Se coordina con el proveedor para la ventana de mantenimiento del fin de semana.",
    "Afecta al portal de clientes y a la integración con el ERP.",
    "Cierre conforme tras la verificación en el entorno de pruebas de aceptación.",
    "Seguimiento semanal con el equipo de soporte de segundo nivel.",
    "Se aplicó la política de retención y se archivaron los documentos obsoletos.",
    "Plan de acción aprobado con hitos mensuales y responsable asignado.",
    "Riesgo mitigado con una copia de seguridad previa y plan de vuelta atrás.",
    "Entregado dentro de plazo; el cliente valoró positivamente la calidad.",
    "Se renegoció el alcance para ajustarlo a la capacidad del equipo.",
)
TITULOS = (
    "Migración del ERP a la nube", "Portal del empleado", "Auditoría ISO 27001", "Renovación de licencias",
    "Cuadro de mando comercial", "Integración con la pasarela de pagos", "Plan de continuidad de negocio",
    "Implantación del CRM", "Automatización de facturas", "Mantenimiento evolutivo de la app móvil",
    "Consultoría de ciberseguridad", "Formación en metodologías ágiles", "Rediseño de la web corporativa",
    "Modelo de previsión de demanda", "Soporte de infraestructura", "Gestión documental del área legal",
    "Optimización de la cadena de suministro", "Cumplimiento RGPD", "Despliegue de puestos de trabajo",
    "Análisis de rentabilidad por cliente", "Onboarding de nuevos empleados", "Revisión de contratos marco",
    "Monitorización de servidores", "Encuesta de satisfacción anual", "Plan de vacaciones del equipo",
)
CIUDADES = ("Madrid", "Barcelona", "Valencia", "Sevilla", "Bilbao", "Zaragoza", "Málaga", "Valladolid",
            "A Coruña", "Murcia", "Palma", "Alicante", "Granada", "Oviedo", "Santander", "Pamplona")
CALLES = ("Calle Mayor", "Avenida de la Constitución", "Paseo de la Castellana", "Calle Alcalá",
          "Gran Vía", "Calle del Carmen", "Avenida Diagonal", "Calle Real", "Plaza de España")


#: Columnas de texto que guardan JSON (se copian de una fila existente o van vacías).
TEXTO_JSON = (r"(json|payload|metadata|config|settings|params|parameters|data|values|schema|options|filters|vars"
              r"|conditions|actions|aliases|recipients|scopes|steps_log|context|snapshot|events|servicios|elementos|fields"
              r"|definition|permissions|votes|variables|semana|ciclo|role_mapping|member_ids|affected_cis)_?$")


#: Las que guardan una lista (el resto, un objeto).
PLURALES = re.compile(r"(s|list|lista|items|ids|tags|etiquetas|history|historial|semana|ciclo)$")


class _Falta(Exception):
    """No hay con qué rellenar una columna obligatoria (p. ej. su tabla ajena está vacía)."""


def _prefijo(tabla: str) -> str:
    letras = "".join(p[0] for p in tabla.split("_") if p)[:4].upper()
    return letras if len(letras) >= 2 else tabla[:3].upper()


def _tipo_base(tipo):
    """El tipo SQLAlchemy de verdad (desenvuelve TypeDecorator)."""
    while isinstance(tipo, TypeDecorator):
        impl = tipo.impl
        tipo = impl() if isinstance(impl, type) else impl
    return tipo


# ── Reglas por nombre de columna (tablas, no cascadas de if) ──────────────────
# Cada regla: (patrón sobre el nombre, función(gen, col, fila) -> valor).
def _r_persona(g, c, f):
    return g.ctx.nombre_persona()


def _r_empresa(g, c, f):
    return g.ctx.nombre_empresa()


def _r_email(g, c, f):
    return g.ctx.email_de(g.ctx.nombre_persona())


def _r_usuario(g, c, f):
    return f"{g.ctx.usuario_de(g.ctx.nombre_persona())}{g.ctx.siguiente('usuario')}"


def _r_titulo(g, c, f):
    return f"{g.ctx.elegir(TITULOS)} {g.ctx.rng.randint(2016, g.ctx.hoy.year)}"


def _r_frase(g, c, f):
    return " ".join(g.ctx.elegir(FRASES, k=g.ctx.rng.randint(1, 3)))


def _r_codigo(g, c, f):
    return g.ctx.codigo(_prefijo(c.table.name), 4)


def _r_url(g, c, f):
    return f"https://intranet.example.com/{c.table.name.replace('_', '-')}/{g.ctx.siguiente('url')}"


def _r_telefono(g, c, f):
    return f"+34 6{g.ctx.rng.randint(10, 99)} {g.ctx.rng.randint(100, 999)} {g.ctx.rng.randint(100, 999)}"


def _r_hex(g, c, f):
    return "%064x" % g.ctx.rng.getrandbits(256)


def _r_fichero(g, c, f):
    return f"{c.table.name}_{g.ctx.rng.randint(2016, g.ctx.hoy.year)}_{g.ctx.siguiente('fichero')}.pdf"


def _r_ruta(g, c, f):
    return f"demo/{c.table.name}/{uuid.UUID(int=g.ctx.rng.getrandbits(128))}.pdf"


def _r_id_suelto(g, c, f):
    ids = g.ctx.obtener("proyectos") or g.ctx.obtener("usuarios")
    return g.ctx.elegir(ids) if ids else str(uuid.UUID(int=g.ctx.rng.getrandbits(128)))


def _fijo(*valores):
    return lambda g, c, f: g.ctx.elegir(valores)


REGLAS_TEXTO: tuple = (
    (r"(^|_)(e?mail|correo)($|_)", _r_email),
    (r"username|login$|^usuario$", _r_usuario),
    (r"(full_?name|contact_name|author|owner_name|person|nombre_completo|employee_name|user_name|assignee_name"
     r"|requester_name|signer|firmante|responsable)", _r_persona),
    (r"(company|empresa|vendor|supplier|proveedor|client_name|customer_name|razon_social|legal_name)", _r_empresa),
    (r"(^|_)(code|codigo|reference|referencia|ref|number|numero|sku|slug|key|clave)$", _r_codigo),
    (r"(url|link|href|endpoint|webhook|website|web)$", _r_url),
    (r"(phone|telefono|mobile|movil)", _r_telefono),
    (r"(hash|token|secret|signature|firma|fingerprint|huella|sha256|p256dh|^auth$|checksum|nonce|salt|password)", _r_hex),
    (r"(file_?name|filename|fichero|original_name)", _r_fichero),
    (r"(path|storage_key|ruta|object_key|blob)", _r_ruta),
    (r"(currency|moneda)", _fijo("EUR", "EUR", "EUR", "USD", "GBP")),
    (r"(language|locale|idioma|lang)$", _fijo("es", "es", "en", "zh")),
    (r"(country|pais)", _fijo("ES", "ES", "ES", "PT", "FR", "GB", "DE", "IT", "NL", "BE", "IE", "MX", "AR", "CL", "CO",
                              "US", "CN")),
    (r"^(mes|month|periodo|period|yyyymm)$",
     lambda g, c, f: f"{g.ctx.rng.randint(g.ctx.inicio.year, g.ctx.hoy.year)}-{g.ctx.rng.randint(1, 12):02d}"),
    (r"(timezone|zona_horaria|tz)$", _fijo("Europe/Madrid")),
    (r"(city|ciudad|town|province|provincia|region)", lambda g, c, f: g.ctx.elegir(CIUDADES)),
    (r"(address|direccion|street|calle)", lambda g, c, f: f"{g.ctx.elegir(CALLES)} {g.ctx.rng.randint(1, 120)}"),
    (r"(postal|zip|cp)$", lambda g, c, f: f"{g.ctx.rng.randint(1, 52):02d}{g.ctx.rng.randint(0, 999):03d}"),
    (r"(tax_id|nif|cif|vat)", lambda g, c, f: f"B{g.ctx.rng.randint(10_000_000, 99_999_999)}"),
    (r"iban", lambda g, c, f: f"ES{g.ctx.rng.randint(10, 99)}2100{g.ctx.rng.randint(10**15, 10**16 - 1)}"),
    (r"(color|colour)", _fijo("#1f77b4", "#2ca02c", "#d62728", "#9467bd", "#ff7f0e")),
    (r"(^|_)ip(_address)?$", lambda g, c, f: f"10.{g.ctx.rng.randint(0, 255)}.{g.ctx.rng.randint(0, 255)}.{g.ctx.rng.randint(1, 254)}"),
    (r"(mime|content_type|media_type)", _fijo("application/pdf", "image/png", "text/plain")),
    (r"(user_agent)", _fijo("Mozilla/5.0 (Windows NT 10.0; Win64; x64)")),
    (r"(icon|icono)$", _fijo("folder", "star", "chart", "calendar", "user")),
    (r"(status|estado|state)$", _fijo("active", "active", "pending", "completed")),
    (r"(priority|prioridad|severity|severidad)$", _fijo("low", "medium", "medium", "high")),
    (r"(_id|_uuid)$", _r_id_suelto),
    (r"(description|descripcion|notes|notas|comment|comentario|body|cuerpo|content|contenido|summary|resumen"
     r"|message|mensaje|reason|motivo|detail|detalle|observ|text|texto|answer|respuesta|justific)", _r_frase),
    (r"(name|nombre|title|titulo|subject|asunto|label|etiqueta|topic|tema)", _r_titulo),
    (r"(entity|entidad)(_type)?$", _fijo("project", "task", "expense", "ticket", "document")),
    (r"(event|evento|trigger_type|action)$", _fijo("created", "updated", "approved", "closed")),
    (r"(^|_)(field|campo)$", _fijo("status", "priority", "title", "due_date")),
    (r"(^|_)(role|rol)$", _fijo("pm", "employee", "team_lead", "admin")),
    (r"(^|_)(module|modulo|dominio)$", _fijo("projects", "finance", "support", "people")),
    (r"^(value|valor)$", lambda g, c, f: g.ctx.elegir(TITULOS)),
)
REGLAS_TEXTO = tuple((re.compile(p), f) for p, f in REGLAS_TEXTO)

#: Rango (mínimo, máximo) de los números por nombre de columna; el primero que encaja.
RANGOS_NUMERO: tuple = tuple((re.compile(p), r) for p, r in (
    (r"(year|anio|ejercicio)", "anio"),
    (r"month|mes$", (1, 12)), (r"(^|_)(day|dia)$", (1, 28)), (r"week|semana", (1, 52)),
    (r"(percent|pct|porcentaje|ratio|progress|progreso|completion)", (0, 100)),
    (r"(probability|probabilidad|confidence|confianza|weight|peso)$", (0, 1)),
    (r"(lat|latitude|latitud)$", (36.0, 43.5)), (r"(lon|lng|longitude|longitud)$", (-9.0, 3.0)),
    (r"(hours|horas|hrs)", (0.5, 8)), (r"(minutes|minutos|mins)", (15, 480)), (r"(seconds|segundos|ms)$", (1, 3600)),
    (r"(rate|tarifa|hourly)", (35, 140)),
    (r"(amount|importe|total|cost|coste|price|precio|budget|presupuesto|salary|salario|revenue|ingreso|fee"
     r"|value|valor|balance|saldo|margin|margen|debit|credit|tax|iva|subtotal)", (50, 60_000)),
    (r"(quantity|cantidad|qty|units|unidades)", (1, 40)),
    (r"(priority|prioridad|level|nivel|severity|rating|puntuacion|stars)", (1, 5)),
    (r"(score|nps)", (0, 100)),
    (r"(order|orden|position|posicion|sort|index|indice|seq|step|paso)", "indice"),
    (r"(version)$", (1, 5)),
    (r"(count|num|numero|total|cantidad|attempts|intentos|retries)", (0, 50)),
))

#: Columnas de fecha: desplazamiento en días respecto a la fecha base de la fila.
DESPLAZAMIENTOS: tuple = tuple((re.compile(p), r) for p, r in (
    (r"(birth|nacimiento)", "nacimiento"),
    (r"(updated|modified|modificado|actualizado|last_)", (0, 30)),
    (r"(end|fin|until|hasta|due|vence|vencimiento|expir|deadline|closed|cerrad|resolved|resuel|completed|finish"
     r"|paid|pagad|approved|aprobad|returned|devuelt)", (1, 120)),
    (r"(created|creado|registered|submitted|enviado|requested|solicitad)", (-10, 0)),
))


#: Tablas cuyo `name` es el de una empresa.
TABLAS_DE_EMPRESAS = re.compile(r"^(organizations|clients|suppliers|vendors|proveedores|terceros|companies|empresas"
                                r"|partners|competitors|competidores|subcontrat)")
#: Columnas de texto categóricas: se copian de filas existentes si las hay.
CATEGORICAS = re.compile(r"(status|estado|state|type|tipo|kind|category|categoria|clase|source|origen|channel|canal"
                         r"|mode|modo|role|rol|scope|ambito|module|modulo|motor|nivel|level)")
UNICAS_CON_FORMA = re.compile(r"(e?mail|code|codigo|key|clave|slug|number|numero|hash|token|username|login|^mes$|month|periodo|period"
                              r"|country|pais|currency|moneda|lang|locale|idioma|canal|channel)")
COLUMNAS_DE_EMPRESA = ("organization_id", "org_id")
#: Tablas con `organization_id` a cuyas filas puede apuntar una fila de cualquier empresa.
GLOBALES_PARA_FK = frozenset({"users"})


def _clave_de_valor(valor) -> str:
    return str(getattr(valor, "value", valor))


class _Generador:
    def __init__(self, db, ctx):
        self.db, self.ctx = db, ctx
        self._fk: dict[tuple, list] = {}
        self._muestras: dict[str, list] = {}
        self._largos: dict[str, dict] = {}
        self._maximos: dict[tuple, int] = {}
        self.recuento: dict[str, int] = {}

    # ── Lecturas (la sesión de siembra es de sistema: lee todas las empresas) ──
    def contar(self, tabla) -> int:
        return self.db.execute(select(func.count()).select_from(tabla)).scalar() or 0

    def muestras(self, tabla) -> list:
        if tabla.name not in self._muestras:
            self._muestras[tabla.name] = [dict(f._mapping) for f in self.db.execute(select(tabla).limit(MUESTRA)).all()]
        return self._muestras[tabla.name]

    def combinaciones(self, tabla, conjunto: tuple) -> set:
        filas = self.db.execute(select(*[tabla.c[n] for n in conjunto])).all()
        return {tuple(_clave_de_valor(v) for v in f) for f in filas if None not in f}

    def candidatos_fk(self, ajena, org) -> list:
        # Las personas son de varias empresas (pertenencias): se apunta a cualquiera.
        con_empresa = "organization_id" in ajena.table.c and ajena.table.name not in GLOBALES_PARA_FK
        clave = (ajena.table.name, ajena.name, org if con_empresa else None)
        if clave not in self._fk:
            consulta = select(ajena).where(ajena.isnot(None)).limit(500)
            if con_empresa and org:
                consulta = consulta.where(ajena.table.c.organization_id == org)
            self._fk[clave] = [f[0] for f in self.db.execute(consulta).all()]
        return self._fk[clave]

    def largo(self, col):
        """Longitud del texto: la del modelo o, si no la declara, la de la base."""
        propio = getattr(_tipo_base(col.type), "length", None)
        if propio:
            return propio
        if col.table.name not in self._largos:
            try:
                columnas = sa.inspect(self.db.connection()).get_columns(col.table.name)
            except Exception:  # sin reflexión, sin límite
                logger.debug("siembra zz_relleno: excepción tolerada", exc_info=True)
                columnas = []
            self._largos[col.table.name] = {c["name"]: getattr(c["type"], "length", None) for c in columnas}
        return self._largos[col.table.name].get(col.name)

    def siguiente_entero(self, col) -> int:
        clave = (col.table.name, col.name)
        if clave not in self._maximos:
            self._maximos[clave] = int(self.db.execute(select(func.max(col))).scalar() or 0)
        self._maximos[clave] += 1
        return self._maximos[clave]

    def valores_de_catalogo(self, catalogo: str, org) -> list:
        clave = ("catalogo", catalogo, org)
        if clave not in self._fk:
            # Los del catálogo de la empresa y los comunes (sin empresa), activos: lo que admite `exigir_clave`.
            tabla = sa.table(catalogo, sa.column("value"), sa.column("organization_id"), sa.column("is_active"))
            consulta = select(tabla.c.value).where(sa.or_(tabla.c.organization_id == org,
                                                          tabla.c.organization_id.is_(None)),
                                                   tabla.c.is_active.is_(True))
            self._fk[clave] = list(self.db.execute(consulta).scalars().all())
        return self._fk[clave]

    def olvidar(self, tabla) -> None:
        self._muestras.pop(tabla.name, None)
        for clave in [k for k in self._fk if k[0] == tabla.name]:
            del self._fk[clave]
        if tabla.name == "organizations":
            self.ctx.orgs = [f[0] for f in self.db.execute(select(tabla.c.id).order_by(tabla.c.id)).all()]

    # ── Valores ───────────────────────────────────────────────────────────────
    def valor_fk(self, col, org):
        fk = next(iter(col.foreign_keys))
        try:
            ajena = fk.column
        except sa.exc.NoReferencedTableError as exc:
            raise _Falta(f"clave ajena sin tabla: {exc}") from exc
        opciones = self.candidatos_fk(ajena, org)
        if opciones:
            return self.ctx.elegir(opciones)
        if col.nullable:
            return None
        raise _Falta(f"{col.name}: no hay filas en {ajena.table.name}")

    def valor_muestra(self, col):
        valores = [f.get(col.name) for f in self.muestras(col.table) if f.get(col.name) is not None]
        return self.ctx.elegir(valores) if valores else None

    def _texto_nuevo(self, col, nombre: str) -> str:
        if nombre in ("name", "nombre", "legal_name", "razon_social") and TABLAS_DE_EMPRESAS.match(col.table.name):
            return self.ctx.nombre_empresa()
        regla = next((f for p, f in REGLAS_TEXTO if p.search(nombre)), _r_titulo)
        return regla(self, col, None)

    def _sin_regla(self, nombre: str) -> bool:
        return not CATEGORICAS.search(nombre) and not any(p.search(nombre) for p, _ in REGLAS_TEXTO)

    def texto(self, col, unico: bool) -> str | None:
        """PENDIENTE 88: antes, una columna sin regla recibía «Nombre de tabla 123», que se leía en pantalla y rompía las
        que guardan JSON. Ahora copia el valor de otra fila y, si no hay ninguno y puede ir vacía, va vacía."""
        nombre = col.name.lower()
        if not unico and (self._sin_regla(nombre) or CATEGORICAS.search(nombre)):
            valor = self.valor_muestra(col)
            if valor is not None or col.nullable:
                return valor
        if isinstance(_tipo_base(col.type), sa.Text) and re.search(TEXTO_JSON, nombre):
            return self.valor_muestra(col) or ("[]" if PLURALES.search(nombre) else "{}")
        valor = self.valor_muestra(col) if not unico and CATEGORICAS.search(nombre) else None
        valor = str(valor if valor is not None else self._texto_nuevo(col, nombre))
        if unico and "@" in valor:
            local, dominio = valor.split("@", 1)
            valor = f"{local}.{self.ctx.siguiente('email-unico')}@{dominio}"
        elif unico and not UNICAS_CON_FORMA.search(nombre):
            valor = f"{valor} {self.ctx.siguiente('unico:' + col.table.name)}"
        largo = self.largo(col)
        if largo and len(valor) > largo:
            # Recortar por la izquierda conserva el sufijo que lo hace único.
            valor = valor[-largo:] if unico else valor[:largo]
        return valor

    def numero(self, col, tipo, indice: int, unico: bool = False):
        if unico and isinstance(tipo, sa.Integer):
            return self.siguiente_entero(col)
        rango = next((r for p, r in RANGOS_NUMERO if p.search(col.name.lower())), (1, 100))
        if rango == "anio":
            return self.ctx.rng.randint(self.ctx.inicio.year, self.ctx.hoy.year)
        if rango == "indice":
            return indice + 1
        minimo, maximo = rango
        if isinstance(tipo, sa.Integer):
            return self.ctx.rng.randint(int(minimo), max(int(maximo), int(minimo)))
        valor = round(self.ctx.rng.uniform(minimo, maximo), 2)
        precision, escala = getattr(tipo, "precision", None), getattr(tipo, "scale", None)
        if precision and escala is not None:
            valor = min(valor, 10 ** (precision - escala) - 1)
        return Decimal(str(valor)) if isinstance(tipo, sa.Numeric) and not isinstance(tipo, sa.Float) else valor

    def fecha(self, col, base: date):
        regla = next((r for p, r in DESPLAZAMIENTOS if p.search(col.name.lower())), (0, 0))
        if regla == "nacimiento":
            return date(self.ctx.rng.randint(1960, 2000), self.ctx.rng.randint(1, 12), self.ctx.rng.randint(1, 28))
        return base + timedelta(days=self.ctx.rng.randint(*regla))

    def enum(self, tipo):
        clase = getattr(tipo, "enum_class", None)
        if clase is not None:
            return self.ctx.elegir(list(clase))
        return self.ctx.elegir(list(tipo.enums)) if tipo.enums else None

    def json(self, col):
        valor = self.valor_muestra(col)
        if valor is not None:
            return valor
        return [] if PLURALES.search(col.name.lower()) else {}

    def booleano(self, col) -> bool:
        nombre = col.name.lower()
        if re.search(r"(delet|borrad|archiv|locked|bloque|blocked|revoked|revocad|suspend|failed|error)", nombre):
            return self.ctx.rng.random() < 0.08
        if re.search(r"(active|activo|enabled|habilitad|visible|published|publicad|valid)", nombre):
            return self.ctx.rng.random() < 0.9
        return self.ctx.rng.random() < 0.5


def _fecha_hora(gen, col, tipo, base, indice, unico):
    dia = gen.fecha(col, base)
    hora = time(gen.ctx.rng.randint(7, 19), gen.ctx.rng.randint(0, 59), gen.ctx.rng.randint(0, 59))
    return datetime.combine(dia, hora, tzinfo=timezone.utc if tipo.timezone else None)


#: Tipo base → generador. El orden importa (Enum es String; DateTime antes que Date).
POR_TIPO: tuple = (
    (sa.Enum, lambda g, c, t, b, i, u: g.enum(t)),
    (sa.Boolean, lambda g, c, t, b, i, u: g.booleano(c)),
    (sa.DateTime, _fecha_hora),
    (sa.Date, lambda g, c, t, b, i, u: g.fecha(c, b)),
    (sa.Time, lambda g, c, t, b, i, u: time(g.ctx.rng.randint(8, 18), g.ctx.elegir((0, 15, 30, 45)))),
    ((sa.Integer, sa.Numeric, sa.Float), lambda g, c, t, b, i, u: g.numero(c, t, i, u)),
    (sa.JSON, lambda g, c, t, b, i, u: g.json(c)),
    (sa.LargeBinary, lambda g, c, t, b, i, u: b"%PDF-1.4 documento de demostracion"),
    (sa.ARRAY, lambda g, c, t, b, i, u: []),
    ((sa.String, sa.Text), lambda g, c, t, b, i, u: g.texto(c, u)),
)


def _por_tipo(gen: _Generador, col, tipo, base: date, indice: int, unico: bool):
    """Valor de una columna sin clave ajena según su tipo base."""
    generador = next((f for clase, f in POR_TIPO if isinstance(tipo, clase)), None)
    if generador is None:
        return _vector(tipo)
    return generador(gen, col, tipo, base, indice, unico)


def _vector(tipo):
    dimension = getattr(tipo, "dim", None)
    if dimension:
        return [0.0] * dimension
    raise _Falta(f"tipo no soportado: {type(tipo).__name__}")


def _se_omite(col) -> bool:
    """Columnas que pone la base o el ORM: clave autonumérica, calculadas, con valor por defecto
    salvo fechas/enums/booleanos (que se reparten para que la demo no sea plana)."""
    if col.computed is not None or col.identity is not None:
        return True
    tipo = _tipo_base(col.type)
    if col.primary_key and isinstance(tipo, sa.Integer) and not col.foreign_keys:
        return True
    tiene_defecto = col.default is not None or col.server_default is not None
    repartir = isinstance(tipo, (sa.Date, sa.DateTime, sa.Enum, sa.Boolean))
    return tiene_defecto and not repartir and not col.foreign_keys and not col.primary_key


def _conjuntos_unicos(tabla) -> list[tuple]:
    """Conjuntos de columnas únicas (restricciones, índices únicos, `unique=True`, clave primaria)."""
    conjuntos = {(c.name,) for c in tabla.columns if c.unique}
    conjuntos |= {tuple(c.name for c in r.columns) for r in tabla.constraints if isinstance(r, sa.UniqueConstraint)}
    # Los índices únicos parciales (`WHERE …`, p. ej. un cronómetro activo por persona) no limitan el total.
    conjuntos |= {tuple(c.name for c in i.columns) for i in tabla.indexes
                  if i.unique and i.columns and i.dialect_options["postgresql"].get("where") is None
                  and i.dialect_options["sqlite"].get("where") is None}
    conjuntos.add(tuple(c.name for c in tabla.primary_key.columns))
    return [c for c in conjuntos if c]


class _Plan:
    """Lo que no cambia entre filas de una tabla: columnas a generar, clase ORM y unicidad."""

    def __init__(self, gen: _Generador, tabla):
        self.tabla = tabla
        self.mapper = _clase_de(tabla)
        self.columnas = _columnas(tabla, self.mapper)   # [(clave, columna)]
        self.conjuntos = _conjuntos_unicos(tabla)
        self.unicas = {c[0] for c in self.conjuntos if len(c) == 1}
        # Texto que forma parte de cualquier clave única: con sufijo correlativo para no chocar.
        self.texto_unico = {n for c in self.conjuntos for n in c}
        self.col_org = next((n for n in COLUMNAS_DE_EMPRESA if n in tabla.c), None)
        self.org_en_unica = bool(self.col_org) and any(self.col_org in c for c in self.conjuntos)
        self.vistas = {c: gen.combinaciones(tabla, c) for c in self.conjuntos}
        self.ajustes = [f for f, si in ((AJUSTES.get(tabla.name), True), (_apagar, tabla.name in APAGADAS),
                                        (_al_pasado, tabla.name in EN_EL_PASADO)) if f and si]

    def es_nueva(self, fila: dict) -> bool:
        for conjunto, vistas in self.vistas.items():
            clave = tuple(fila.get(n) for n in conjunto)
            if None not in clave and tuple(_clave_de_valor(v) for v in clave) in vistas:
                return False
        return True

    def anotar(self, fila: dict) -> None:
        for conjunto, vistas in self.vistas.items():
            clave = tuple(fila.get(n) for n in conjunto)
            if None not in clave:
                vistas.add(tuple(_clave_de_valor(v) for v in clave))


def _org_de_la_fila(gen: _Generador, plan: _Plan, intento: int):
    """La empresa demo; otra solo si la demo ya no admite más (p. ej. una fila por empresa), y entonces
    primero las que aún no tienen fila."""
    if not plan.col_org:
        return None
    if plan.org_en_unica and gen.ctx.orgs and intento >= INTENTOS_EN_MEMORIA // 3:
        usadas = {k[0] for k in plan.vistas.get((plan.col_org,), set())}
        libres = [o for o in gen.ctx.orgs if str(o) not in usadas]
        return gen.ctx.elegir(libres or gen.ctx.orgs)
    return gen.ctx.org_id


def _valor(gen: _Generador, plan: _Plan, col, org, base: date, indice: int):
    if col.name == plan.col_org:
        return org
    if col.foreign_keys:
        return gen.valor_fk(col, org)
    if col.primary_key and isinstance(_tipo_base(col.type), sa.String) and (gen.largo(col) or 36) >= 32:
        return str(uuid.UUID(int=gen.ctx.rng.getrandbits(128)))
    if col.nullable and col.name not in plan.unicas and gen.ctx.rng.random() < 0.15:
        return None
    tipo = _tipo_base(col.type)
    unico = col.name in plan.unicas or (isinstance(tipo, (sa.String, sa.Text)) and col.name in plan.texto_unico)
    return _por_tipo(gen, col, tipo, base, indice, unico)


def _generar(gen: _Generador, plan: _Plan, org, indice: int) -> dict:
    base, fila = gen.ctx.fecha(), {}
    for col in plan.columnas.values():
        # Lo que forma parte de una clave única se genera aunque tenga valor por defecto (si no, todas
        # las filas llevarían el mismo y chocarían).
        if _se_omite(col) and not (col.name in plan.texto_unico and not col.primary_key):
            continue
        valor = _valor(gen, plan, col, org, base, indice)
        if valor is None and not col.nullable and col.default is None and col.server_default is None:
            raise _Falta(f"{col.name}: obligatoria y sin valor posible")
        fila[col.name] = valor
    return fila


def _fila(gen: _Generador, plan: _Plan, indice: int) -> dict:
    """Una fila nueva {nombre de columna: valor} que no choca con la unicidad conocida."""
    for intento in range(INTENTOS_EN_MEMORIA):
        org = _org_de_la_fila(gen, plan, intento)
        try:
            fila = _generar(gen, plan, org, indice)
        except _Falta:
            if org == gen.ctx.org_id:
                raise
            continue   # otra empresa sin filas a las que apuntar: se prueba con otra
        for ajuste in plan.ajustes:
            ajuste(gen, fila)
        if plan.es_nueva(fila):
            return fila
    raise _Falta("sin combinaciones libres para las restricciones de unicidad")


def _clase_de(tabla):
    for mapper in Base.registry.mappers:
        if mapper.local_table is tabla and (mapper.inherits is None or mapper.inherits.local_table is not tabla):
            return mapper
    return None


def _columnas(tabla, mapper) -> dict:
    """{nombre de columna: columna} a generar. Con herencia por tablas, las del padre también (el ORM
    escribe las dos filas); de la clave compartida, la del padre (la del hijo la pone el ORM)."""
    if mapper is None:
        return {c.name: c for c in tabla.columns}
    columnas = {}
    for prop in mapper.column_attrs:
        cols = [c for c in prop.columns if isinstance(c, sa.Column)]
        if cols:
            col = next((c for c in cols if not c.foreign_keys), cols[0])
            columnas.setdefault(col.name, col)
    return columnas


def _insertar(gen: _Generador, plan: _Plan, fila: dict) -> None:

    db, mapper = gen.db, plan.mapper
    org = fila.get(plan.col_org) if plan.col_org else None
    with (con_empresa(db, org) if org else nullcontext()):
        if mapper is None:
            db.execute(sa.insert(plan.tabla).values(fila))
            return
        objeto = mapper.class_()
        for nombre, valor in fila.items():
            col = plan.columnas[nombre]
            if col is mapper.polymorphic_on:
                continue
            setattr(objeto, mapper.get_property_by_column(col).key, valor)
        db.add(objeto)
        db.flush()
        db.expunge(objeto)


def _asegurar_padres(gen: _Generador, plan: _Plan, faltan: int, profundidad: int) -> None:
    """Una clave ajena única (una fila por proyecto, por ticket…) necesita padres libres: si no
    hay bastantes, se crean antes en la tabla padre."""
    for nombre in plan.unicas:
        col = plan.tabla.c.get(nombre)
        if col is None or not col.foreign_keys or nombre == plan.col_org:
            continue
        ajena = next(iter(col.foreign_keys)).column
        if ajena.table is plan.tabla or ajena.table.name in EXENTAS:
            continue
        libres = {_clave_de_valor(v) for v in gen.candidatos_fk(ajena, gen.ctx.org_id)} - {
            k[0] for k in plan.vistas.get((nombre,), set())}
        if len(libres) < faltan:
            _rellenar_tabla(gen, ajena.table, faltan - len(libres), profundidad + 1)
            gen.olvidar(ajena.table)


def _una_fila(gen: _Generador, plan: _Plan, indice: int) -> tuple[dict | None, str]:
    """Inserta una fila con su SAVEPOINT y hasta `INTENTOS` intentos. (fila, motivo del último fallo)."""
    motivo = ""
    for _ in range(INTENTOS):
        fila = _fila(gen, plan, indice)          # `_Falta` sube: no hay con qué
        try:
            with gen.db.begin_nested():
                _insertar(gen, plan, fila)
        except Exception as exc:  # cualquier rechazo de la base: otro intento
            logger.debug("siembra zz_relleno: excepción tolerada", exc_info=True)
            motivo = f"{type(exc).__name__}: {str(exc).splitlines()[0][:240]}"
            continue
        plan.anotar(fila)
        return fila, ""
    return None, motivo


def _lote(gen: _Generador, plan: _Plan, desde: int, cuantas: int) -> int:
    """Volumen (miles de filas): INSERT core por lotes, agrupado por empresa. Si el lote falla, 0 y
    lo hará `_una_fila`. Solo tablas sin herencia (el ORM escribiría dos tablas)."""
    filas = [_fila(gen, plan, desde + i) for i in range(cuantas)]
    por_org: dict = {}
    for fila in filas:
        por_org.setdefault((fila.get(plan.col_org) if plan.col_org else None, frozenset(fila)), []).append(fila)
    try:
        with gen.db.begin_nested():
            for (org, _), grupo in por_org.items():
                with (con_empresa(gen.db, org) if org else nullcontext()):
                    gen.db.execute(sa.insert(plan.tabla), grupo)
    except Exception:  # el lote entero se deshace; se sigue fila a fila
        logger.debug("siembra zz_relleno: excepción tolerada", exc_info=True)
        return 0
    for fila in filas:
        plan.anotar(fila)
    return len(filas)


def _masivo_posible(plan: _Plan, faltan: int) -> bool:
    mapper = plan.mapper
    # Herencia por tablas (el hijo escribe dos tablas): fila a fila. Una sola tabla (avisos) sí va por
    # lotes: el discriminador sale de las filas existentes como cualquier columna categórica.
    herencia = mapper is not None and mapper.inherits is not None
    return faltan >= DESDE_MASIVO and not herencia and plan.tabla.name not in SOLO_FILA_A_FILA


def _rellenar_tabla(gen: _Generador, tabla, faltan: int, profundidad: int = 0) -> tuple[int, str]:
    plan = _Plan(gen, tabla)
    if profundidad < 3:
        _asegurar_padres(gen, plan, faltan, profundidad)
    creadas, motivo = 0, ""
    try:
        while creadas < faltan and _masivo_posible(plan, faltan - creadas):
            hechas = _lote(gen, plan, creadas, min(LOTE_MASIVO, faltan - creadas))
            if not hechas:
                break
            creadas += hechas
        while creadas < faltan:
            fila, motivo = _una_fila(gen, plan, creadas)
            if fila is None:
                break
            creadas += 1
    except _Falta as exc:
        motivo = str(exc)
    gen.recuento[tabla.name] = gen.recuento.get(tabla.name, 0) + creadas
    return creadas, "" if creadas >= faltan else motivo


def _tablas():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", sa.exc.SAWarning)   # ciclos de claves ajenas: orden aproximado
        return list(Base.metadata.sorted_tables)


def minimo_de(tabla: str) -> int:
    return MINIMO_POR_TABLA.get(tabla, MINIMO)


def sembrar(db, ctx) -> dict[str, int]:
    gen = _Generador(db, ctx)
    gen.olvidar(sa.table("organizations", sa.column("id")))   # empresas creadas por los módulos anteriores
    fallos: dict[str, str] = {}
    for tabla in _tablas():
        if tabla.name in EXENTAS:
            continue
        try:
            with db.begin_nested():
                faltan = minimo_de(tabla.name) - gen.contar(tabla)
        except Exception as exc:  # la tabla no existe en la base, p. ej.
            logger.debug("siembra zz_relleno: excepción tolerada", exc_info=True)
            fallos[tabla.name] = f"no se pudo contar: {str(exc).splitlines()[0][:200]}"
            continue
        if faltan <= 0:
            continue
        t0 = _time.monotonic()
        creadas, motivo = _rellenar_tabla(gen, tabla, faltan)
        gen.olvidar(tabla)
        if creadas >= DESDE_MASIVO:
            print(f"    relleno: {creadas} filas en {tabla.name} ({_time.monotonic() - t0:.1f} s)")
        if creadas < faltan:
            fallos[tabla.name] = f"{creadas}/{faltan} filas; {motivo}"
    ctx.relleno_fallos = fallos
    for nombre, motivo in sorted(fallos.items()):
        print(f"    relleno incompleto en {nombre}: {motivo}")
    # 13-12-2026 (PENDIENTE 74), lo único que el relleno hace después de rellenar, por ser el último:
    # - si creó documentos o versiones, que tengan su fichero real (los de los dominios los da `p985_ficheros`);
    # - los flujos de los editores, en el BPM y con instancias (`_flujos_bpm`): antes aparecían al arrancar la API
    #   sin ninguna instancia, también los que crea este relleno.
    if gen.recuento.get("documents") or gen.recuento.get("document_versions"):
        gen.recuento.update(dar_ficheros(db, ctx))
    for tabla, n in completar_flujos_en_bpm(db, ctx).items():
        gen.recuento[tabla] = gen.recuento.get(tabla, 0) + n
    return gen.recuento
