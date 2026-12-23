"""Historia · Contecflow como proyecto de ejemplo (PENDIENTE 77, docs/propuestas/PROYECTO_EJEMPLO_CONTECFLOW.md §B).

ORDEN 80 (tras los dominios p10-p70; antes de los `SIEMPRE`, que solo completan lo que falte). Siembra en la empresa
demo el propio desarrollo de contecflow como un proyecto encargado por un cliente ficticio, con el historial REAL del
repositorio (`app/data/demo/proyecto_contecflow.json`, generado por `scripts/extraer_proyecto_contecflow.py`: commits,
versiones, migraciones, filas de PENDIENTE y decisiones, sin correos ni nombres reales) y todo lo demás ficticio:

- cliente con contactos, usuario del portal, oportunidad ganada y contrato; proyecto ágil con fases, hitos (fases,
  versiones mensuales y migraciones clave), equipo inventado por perfiles con tarifa y coste en EUR;
- épicas por área, tareas agrupadas de los commits (semana × área) y de las filas de PENDIENTE con su estado real,
  sprints semanales con retro, dependencias, enlaces a commits, entregables y registro de versiones;
- imputaciones por día y persona según los commits de cada perfil;
- presupuesto aprobado (`presupuestos_preparar.nueva_partida`) con personal, IA (asiento de Claude Team en USD y
  consumo por uso) y herramientas; el real: `ai_usage_logs` por agente y tarea, licencias de ALM y gastos de nube;
- de incidencia a código: tickets reales (commits de corrección) → problema → «del ticket al PR» → cambio con CAB →
  PR → despliegue; peticiones de cambio del proyecto con votos del comité; UAT por módulo con casos, incidencias y
  firmas; PIR, lecciones, wiki (arquitectura, decisiones, manuales, runbooks), riesgos, RACI, documentos (ficheros
  pequeños subidos por `s3_service`), actas, aprobaciones y FDE (asignación, despliegues y valor).

Idempotente: la marca `SEED_HISTORIA` del módulo y, además, el código del proyecto (`CODIGO`).
"""
from __future__ import annotations

import logging

import hashlib
import json
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select, text

from app.db.seed_parts.historia._util_b import Lote, M, Recuento, fin_de_mes, js, meses, plantilla, usuario_admin, utc
from app.db.seed_parts.historia.p50_aprobaciones_bpm import _Bandeja
from app.db.seed_parts.historia.p60_flujos_tardios import _cargar_flujos
from app.db.seed_parts.historia.p62_proyectos_completos import TIPOS_DOC
from app.models.mfa import Budget

logger = logging.getLogger(__name__)

ORDEN = 80

RUTA_DATOS = Path(__file__).resolve().parents[3] / "data" / "demo" / "proyecto_contecflow.json"
CODIGO = "PRJ-CFLOW"
NOMBRE = "Contecflow · plataforma PSA a medida"
CLIENTE = "Atalaya Servicios Profesionales S.L."
REPO = "atalaya-sp/contecflow"
TARIFA_VENTA = 75.0
#: Lo que queda tras hoy hasta el fin previsto (las filas abiertas de PENDIENTE y el traspaso).
SEMANAS_RESTANTES = 11

#: perfil → (puesto, rol, departamento, coste/hora en EUR). Dos personas de backend (repartidas por commit).
EQUIPO = (
    ("pm", "Jefa de proyecto", "pm", "PMO", 52.0),
    ("arquitecto", "Arquitecto de soluciones", "team_lead", "Backend", 62.0),
    ("backend", "Desarrolladora backend sénior", "employee", "Backend", 48.0),
    ("backend", "Desarrollador backend", "employee", "Backend", 42.0),
    ("frontend", "Desarrollador frontend", "employee", "Frontend", 44.0),
    ("ux", "Diseñadora UX", "employee", "Diseno UX", 40.0),
    ("qa", "Ingeniera de QA", "employee", "Calidad y QA", 36.0),
    ("devops", "Ingeniero DevOps", "employee", "Infraestructura", 50.0),
    ("seguridad", "Responsable de seguridad y GRC", "employee", "Ciberseguridad", 55.0),
    ("fde", "Forward Deployed Engineer", "employee", "Backend", 50.0),
)
#: Fases del proyecto real (fin; la última acaba en el fin previsto).
FASES = (("Arranque y plataforma base", date(2026, 5, 31)), ("Módulos de negocio", date(2026, 8, 31)),
         ("Integraciones, IA y portal", date(2026, 10, 31)), ("Auditoría, calidad y certificación", date(2026, 12, 12)),
         ("UAT final, traspaso y cierre", None))
#: Área de una fila de PENDIENTE por su texto (la primera que encaja; si ninguna, «gestion»).
TEXTO_AREA = (
    ("ia_agentes", ("ticket al pr", " ia ", "agente", "nexus", "modelo")), ("fde", ("fde",)),
    ("cuaderno", ("cuaderno",)), ("service_desk", ("service desk", "sla", "ticket", "incidencia")),
    ("portal", ("portal",)), ("auditorias", ("auditoría", "certific")),
    ("finanzas", ("presupuest", "divisa", "importe", "moneda", "factura", "dinero")),
    ("bi", ("analítica", " bi ", "métrica", "informe")), ("documentos", ("document", "wiki")),
    ("seguridad", ("seguridad", "rgpd", "sod", "privilegio", "secreto", "cifrado", "zap", "intrusión")),
    ("calidad", ("test", "prueba", "suite", "e2e", "cobertura")),
    ("plataforma", ("docker", "setup", "rendimiento", "migraci", "dependencia")),
    ("experiencia", ("formulario", "diseño", "kit", "rejilla", "pantalla", "idioma")),
)
#: Herramientas y suscripciones: (nombre, proveedor, partida, moneda, precio mensual por unidad, unidades reales,
#: unidades presupuestadas, titular de la asignación). Precio y moneda se editan luego en la partida.
HERRAMIENTAS = (
    ("Claude Team (asiento premium)", "Anthropic", "ia", "USD", 105.0, 1, 1, "user"),
    ("GitHub Team", "GitHub", "herramientas", "USD", 4.0, 8, 10, "project"),
    ("Docker Business", "Docker", "herramientas", "USD", 24.0, 6, 8, "project"),
    ("Nube: cómputo reservado y almacenamiento", "Proveedor de nube", "herramientas", "EUR", 150.0, 1, 2, "project"),
)
#: Agentes de IA que dejan consumo (módulo de `ai_usage_logs`).
AGENTES = ("claude_code", "revision_de_codigo", "nexusagent", "ticket_a_pr")
PALABRAS_DE_ARREGLO = ("arregla", "corrige", "fix", "error", "fallo", "sin 500", "404")
MAX_TICKETS = 12
RIESGOS = (
    ("Límite de uso de la IA (ventana de 5 h) que corta el trabajo de los agentes", "recursos", "high", "major"),
    ("Agentes trabajando a la vez sobre el mismo árbol y pisándose cambios", "técnico", "medium", "major"),
    ("Migraciones o siembras lanzadas por error contra la base real", "técnico", "low", "critical"),
    ("Secretos en el historial del repositorio", "legal", "low", "critical"),
    ("Rendimiento con volumen real (consultas en bucle)", "técnico", "medium", "moderate"),
    ("Dependencia de un único proveedor de modelos de IA", "proveedor", "medium", "moderate"),
)
INDICADORES = (("Tiempo medio de resolución de incidencias", "h", 30, 8, 45_000),
               ("Horas de conciliación manual al mes", "h", 120, 30, 60_000),
               ("Proyectos con presupuesto seguido mes a mes", "%", 20, 90, 35_000))
RUNBOOKS = (("Instalación y puesta en marcha", ["Ejecutar setup (setup.bat o setup.sh).", "Comprobar la salud de la API.",
                                                 "Entrar con el usuario administrador y cambiar la clave."]),
            ("Migraciones de base de datos", ["Copia de seguridad antes de migrar.", "alembic upgrade head contra la base del entorno.",
                                              "Verificar una sola cabeza y probar la vuelta atrás."]),
            ("Despliegue en producción del cliente", ["Ventana aprobada por el CAB.", "Desplegar la imagen etiquetada.",
                                                      "Pruebas de humo y aviso al cliente."]),
            ("Recuperación ante desastres", ["Restaurar la última copia verificada.", "Reaplicar migraciones pendientes.",
                                             "Verificar la cadena de auditoría y avisar."]))


# ══════════════════════════════════════════════════════════════════════════════
# Entrada
# ══════════════════════════════════════════════════════════════════════════════

def sembrar(db, ctx) -> dict[str, int]:
    if db.execute(select(M("projects").id).where(M("projects").organization_id == ctx.org_id,
                                                 M("projects").code == CODIGO)).first():
        print(f"  historia.p80: el proyecto {CODIGO} ya existe; nada que sembrar")
        return {}
    if not RUTA_DATOS.exists():
        print(f"  historia.p80: falta {RUTA_DATOS.name} (scripts/extraer_proyecto_contecflow.py)")
        return {}
    s = _Siembra(db, ctx, json.loads(RUTA_DATOS.read_text(encoding="utf-8")))
    for paso in (s.equipo, s.cliente, s.proyecto, s.trabajo, s.imputaciones, s.ia_y_herramientas, s.presupuesto,
                 s.incidencias_a_codigo, s.cambios, s.uat, s.gobierno, s.wiki, s.documentos, s.fde, s.aprobaciones):
        paso()
        s.volcar()
    ctx.registrar("proyecto_contecflow", [s.pid])
    ctx.registrar("proyectos", [s.pid])
    ctx.registrar("clientes", [s.cid])
    ctx.registrar("usuarios", [p["id"] for p in s.equipo_])
    ctx.registrar("sprints", [x["id"] for x in s.sprints_])
    for aviso in s.avisos:
        print(f"  historia.p80: {aviso}")
    return s.r.filas


# ══════════════════════════════════════════════════════════════════════════════
# Utilidades
# ══════════════════════════════════════════════════════════════════════════════

def _lunes(d: date) -> date:
    return d - timedelta(days=d.weekday())


def _mes(d: date) -> str:
    return f"{d.year}-{d.month:02d}"


def _horas_de_commit(c: dict) -> float:
    return max(1.0, min(8.0, round(1 + (c["lineas_mas"] + c["lineas_menos"]) / 300, 1)))


def _puntos(horas: float) -> int:
    return next(p for tope, p in ((2, 1), (4, 2), (8, 3), (16, 5), (32, 8)) if horas <= tope) if horas <= 32 else 13


def _area_de_texto(texto: str) -> str:
    t = f" {texto.lower()} "
    return next((a for a, palabras in TEXTO_AREA if any(p in t for p in palabras)), "gestion")


def _es_arreglo(c: dict) -> bool:
    asunto = c["asunto"].lower()
    return asunto.startswith(PALABRAS_DE_ARREGLO) or "404/429" in asunto


def _bloques(secciones: list[tuple[str, object]]) -> list[dict]:
    salida = []
    for n, (titulo, cuerpo) in enumerate(secciones):
        salida.append({"id": f"h{n}", "type": "heading2", "content": titulo})
        lista = cuerpo if isinstance(cuerpo, (list, tuple)) else [cuerpo]
        tipo = "bullet" if isinstance(cuerpo, (list, tuple)) else "paragraph"
        salida += [{"id": f"b{n}-{k}", "type": tipo, "content": str(x)} for k, x in enumerate(lista)]
    return salida


def _markdown(titulo: str, secciones: list[tuple[str, object]]) -> str:
    partes = [f"# {titulo}", ""]
    for nombre, cuerpo in secciones:
        partes += [f"## {nombre}", ""]
        partes += [f"- {x}" for x in cuerpo] if isinstance(cuerpo, (list, tuple)) else [str(cuerpo)]
        partes.append("")
    return "\n".join(partes)


# ══════════════════════════════════════════════════════════════════════════════
# La siembra
# ══════════════════════════════════════════════════════════════════════════════

class _Siembra:
    def __init__(self, db, ctx, datos: dict):
        self.db, self.ctx, self.rng = db, ctx, ctx.rng
        self.r, self.lote = Recuento(db, ctx), Lote()
        self.add = self.lote.add
        self.hoy = ctx.hoy
        cols = datos["columnas_commits"]
        self.commits = [dict(zip(cols, f, strict=True)) for f in datos["commits"]]
        for c in self.commits:
            c["dia"] = date.fromisoformat(c["fecha"])
        self.commits = [c for c in self.commits if c["dia"] <= self.hoy]
        self.datos = datos
        self.areas: dict[str, str] = datos["areas"]
        self.inicio = min((c["dia"] for c in self.commits), default=date(2026, 4, 14))
        self.fin = fin_de_mes(self.hoy + timedelta(weeks=SEMANAS_RESTANTES))
        self.avisos: list[str] = []
        self.admin = usuario_admin(db, ctx)
        self.uat_por_area: dict[str, list] = defaultdict(list)

    def volcar(self) -> None:
        orden = ["users", "user_cost_profiles", "clients", "client_contacts", "projects", "client_users",
                 "client_user_projects", "opportunities", "opportunity_activities", "contracts", "project_phases",
                 "project_milestones", "project_members", "epics", "tasks", "epic_tasks", "epic_dependencies",
                 "task_dependencies", "sprints", "sprint_tasks", "sprint_retro_notes", "deliverables",
                 "sd_problems", "sd_tickets", "sd_incident_to_problem", "ticket_pr_repos", "sd_change_requests",
                 "git_pull_requests", "ticket_pr_runs", "git_deployments", "change_requests", "uat_sessions",
                 "pir_revisiones", "wiki_spaces", "documents", "ai_meetings"]
        self.lote.volcar(self.r, orden)
        self.db.flush()

    # ── equipo ───────────────────────────────────────────────────────────────
    def equipo(self) -> None:
        ctx = self.ctx
        usados = {u for (u,) in self.db.execute(select(M("users").username))}
        self.equipo_ = []
        for perfil, puesto, rol, dep, coste in EQUIPO:
            nombre = ctx.nombre_persona()
            usuario = f"{ctx.usuario_de(nombre)}.cflow"
            while usuario in usados:
                usuario = f"{usuario}{ctx.siguiente('p80_usuario')}"
            usados.add(usuario)
            pid = self.add("users", username=usuario, email=ctx.email_de(nombre, "equipo-contecflow.example.com"),
                           hashed_password=None, full_name=nombre, first_name=nombre.split(" ", 1)[0],
                           last_name=nombre.split(" ", 1)[1], department=dep, job_title=puesto, grade=perfil,
                           hire_date=self.inicio - timedelta(days=20), role=rol, status="active",
                           employment_type="full_time", weekly_capacity_hours=40.0, hourly_rate=coste, currency="EUR",
                           is_active=True, is_superadmin=False, timezone="Europe/Madrid",
                           created_at=utc(self.inicio - timedelta(days=20)))
            self.equipo_.append({"id": pid, "nombre": nombre, "perfil": perfil, "puesto": puesto, "coste": coste})
            total = round(coste * 1720, 2)
            self.add("user_cost_profiles", user_id=pid, country_code="ES", currency="EUR",
                     gross_annual_salary=round(total / 1.3, -1), employer_cost_pct=0.3, extra_annual_costs=0.0,
                     productive_hours_year=1720.0, total_annual_cost=total, cost_per_hour=coste,
                     valid_from=self.inicio - timedelta(days=20), valid_to=None, is_active=True,
                     notes=f"Perfil {puesto} del proyecto de ejemplo", created_at=utc(self.inicio - timedelta(days=20)))
        self.por_perfil: dict[str, list[dict]] = defaultdict(list)
        for p in self.equipo_:
            self.por_perfil[p["perfil"]].append(p)
        self.pm = self.por_perfil["pm"][0]
        self.arq = self.por_perfil["arquitecto"][0]

    def persona(self, perfil: str, semilla: str) -> dict:
        lista = self.por_perfil.get(perfil) or self.por_perfil["backend"]
        return lista[int(hashlib.sha256(semilla.encode()).hexdigest(), 16) % len(lista)]

    # ── cliente, oportunidad y contrato ──────────────────────────────────────
    def cliente(self) -> None:
        ctx = self.ctx
        self.cid = self.add("clients", name=CLIENTE, short_name="Atalaya", tax_id="ESB00000000", industry="Consultoría",
                            status="active", email="info@atalaya-sp.example.com", phone="+34 900 000 000",
                            website="https://www.atalaya-sp.example.com", city="Madrid", country="ES",
                            account_manager_id=self.pm["id"], payment_terms="30 días", credit_limit=250000.0,
                            currency="EUR", kind="externo", is_active=True, timezone="Europe/Madrid",
                            created_at=utc(self.inicio - timedelta(days=60)))
        self.contactos = []
        for k, (cargo, rol) in enumerate((("Directora de operaciones (patrocinadora)", "executive"),
                                          ("Responsable de sistemas", "technical"), ("Responsable de compras", "billing"))):
            nombre = ctx.nombre_persona()
            self.contactos.append((self.add("client_contacts", client_id=self.cid, full_name=nombre,
                                            email=ctx.email_de(nombre, "atalaya-sp.example.com"), phone="+34 600 000 000",
                                            job_title=cargo, role=rol, is_primary=k == 0, is_active=True,
                                            created_at=utc(self.inicio - timedelta(days=60))), nombre))
        firmante = ctx.nombre_persona()
        self.portal = self.add("client_users", client_org_id=self.cid, full_name=firmante,
                               email=ctx.email_de(firmante, "atalaya-sp.example.com"), job_title="Usuaria clave",
                               company=CLIENTE, is_active=True, can_approve_deliverables=True, can_request_changes=True,
                               can_view_budget=True, can_view_team=True, language="es",
                               avatar_initials="".join(x[0] for x in firmante.split()[:2]), created_at=utc(self.inicio))
        self.firmante = firmante

    # ── proyecto, fases, hitos y equipo ──────────────────────────────────────
    def proyecto(self) -> None:
        horas = round(sum(_horas_de_commit(c) for c in self.commits) * 1.6, -1)
        self.horas_plan = horas
        self.pid = self.add(
            "projects", code=CODIGO, name=NOMBRE, project_type="development", status="active", risk_level="medium",
            description=("Plataforma de servicios profesionales (PSA) a medida para Atalaya: proyectos, service desk, "
                         "finanzas, BI, portal de clientes, IA y FDE. Proyecto de ejemplo con el historial real del producto."),
            client_name=CLIENTE, client_id=self.cid, department="PMO", is_billable=True, billing_rate=TARIFA_VENTA,
            contract_amount=round(horas * TARIFA_VENTA, 2), billing_type="time_material", budget_hours=horas,
            budget_amount=round(horas * TARIFA_VENTA, 2), currency="EUR", start_date=self.inicio,
            end_date_planned=self.fin, pm_id=self.pm["id"], is_active=True, tags="ágil,ia,ejemplo,cliente estratégico",
            created_at=utc(self.inicio - timedelta(days=7)), updated_at=utc(self.hoy), created_by=self.pm["id"], version=1)
        self.add("client_user_projects", client_user_id=self.portal, project_id=self.pid)
        self._oportunidad(horas)
        self._fases()
        self._miembros()
        self._hitos()

    def _oportunidad(self, horas: float) -> None:
        creada, cierre = self.inicio - timedelta(days=45), self.inicio - timedelta(days=7)
        oid = self.add("opportunities", code="OPP-CFLOW-01", name=f"Plataforma PSA a medida para {CLIENTE}",
                       client_name=CLIENTE, client_id=self.cid, contact_name=self.contactos[0][1], stage="won",
                       probability=100.0, expected_revenue=round(horas * TARIFA_VENTA, 2), expected_margin_pct=28.0,
                       expected_hours=horas, expected_close_date=cierre, expected_start_date=self.inicio,
                       expected_duration_weeks=((self.fin - self.inicio).days // 7), owner_id=self.pm["id"],
                       hourly_rate=TARIFA_VENTA, contract_type="time_material", project_id=self.pid, is_active=True,
                       proposal_generated_at=utc(creada + timedelta(days=10)), proposal_sent_at=utc(creada + timedelta(days=12)),
                       created_at=utc(creada), updated_at=utc(cierre))
        for dias, tipo, texto in ((2, "meeting", "Reunión de descubrimiento con la patrocinadora"),
                                  (12, "email", "Envío de la propuesta: equipo por perfiles, IA y herramientas"),
                                  (25, "call", "Ajuste del alcance: módulos por fases y UAT por módulo"),
                                  (38, "stage_change", "Etapa: won")):
            self.add("opportunity_activities", opportunity_id=oid, user_id=self.pm["id"], type=tipo, content=texto,
                     created_at=utc(creada + timedelta(days=dias), 11))
        self.add("contracts", code="CNT-CFLOW", name=f"Contrato {NOMBRE}", project_id=self.pid, client_name=CLIENTE,
                 client_id=self.cid, client_contact=self.contactos[0][1], contract_type="time_material", status="active",
                 is_active=True, total_amount=round(horas * TARIFA_VENTA, 2), hourly_rate=TARIFA_VENTA, currency="EUR",
                 start_date=self.inicio, end_date=self.fin, signed_date=cierre, payment_terms="30 días fecha factura",
                 created_by=self.pm["id"], created_at=utc(cierre - timedelta(days=1)))

    def _fases(self) -> None:
        self.fases_ = []
        ini = self.inicio
        for orden, (nombre, fin) in enumerate(FASES):
            fin = fin or self.fin
            estado = "completed" if fin < self.hoy else ("active" if ini <= self.hoy else "planning")
            fid = self.add("project_phases", project_id=self.pid, name=nombre, order=orden, is_active=True,
                           budget_hours=round(self.horas_plan / len(FASES), 1), start_date=ini, end_date=fin,
                           status=estado, created_at=utc(self.inicio))
            self.fases_.append({"id": fid, "nombre": nombre, "ini": ini, "fin": fin, "estado": estado})
            ini = fin + timedelta(days=1)

    def fase_de(self, d: date) -> dict:
        return next((f for f in self.fases_ if f["ini"] <= d <= f["fin"]), self.fases_[-1])

    def _miembros(self) -> None:
        roles = {"pm": "lead", "qa": "qa", "ux": "designer", "devops": "devops", "arquitecto": "analyst"}
        for p in self.equipo_:
            self.add("project_members", project_id=self.pid, user_id=p["id"], is_active=True,
                     role=roles.get(p["perfil"], "developer"), allocation_pct=50 if p["perfil"] in ("fde", "seguridad") else 100,
                     start_date=self.inicio, created_at=utc(self.inicio))

    def _hito(self, nombre: str, d: date, descripcion: str, go_live: bool = False, orden: int = 0) -> str:
        hecho = d <= self.hoy
        return self.add("project_milestones", project_id=self.pid, name=nombre[:255], description=descripcion,
                        is_active=True, due_date=d, sort_order=orden, is_go_live=go_live, is_completed=hecho,
                        completed_date=d if hecho else None, completed_by=self.pm["id"] if hecho else None,
                        approved_at=utc(d + timedelta(days=1)) if hecho else None,
                        approved_by=self.pm["id"] if hecho else None, created_at=utc(self.inicio))

    def _hitos(self) -> None:
        for n, f in enumerate(self.fases_):
            f["hito"] = self._hito(f"Fin de {f['nombre'].lower()}", f["fin"], "Hito de fase aceptado por el cliente",
                                   go_live=n == 2, orden=n)
        por_mes: dict[str, list] = defaultdict(list)
        for c in self.commits:
            por_mes[_mes(c["dia"])].append(c)
        for n, (mes, lista) in enumerate(sorted(por_mes.items())):
            self._hito(f"Versión {mes.replace('-', '.')}", lista[-1]["dia"],
                       f"{len(lista)} cambios entregados en el mes", orden=10 + n)
        clave = [m for m in self.datos["migraciones"] if int(m[0]) % 50 == 0] + self.datos["migraciones"][-1:]
        for n, (num, nombre, fecha) in enumerate(clave):
            self._hito(f"Migración {num}: {nombre}", date.fromisoformat(fecha), "Migración clave del esquema", orden=30 + n)

    # ── épicas, tareas, sprints ──────────────────────────────────────────────
    def trabajo(self) -> None:
        self._epicas()
        self.tareas_: list[dict] = []
        self._tareas_de_commits()
        self._tareas_de_pendiente()
        self._sprints()
        self._entregables()
        self._registro_de_versiones()

    def _epicas(self) -> None:
        cuenta = Counter(c["area"] for c in self.commits)
        self.epicas = {}
        for n, (area, _veces) in enumerate(cuenta.most_common()):
            dias = [c["dia"] for c in self.commits if c["area"] == area]
            self.epicas[area] = self.add(
                "epics", project_id=self.pid, title=self.areas.get(area, area), is_active=True, status="in_progress",
                description=f"Épica del módulo: {self.areas.get(area, area)} ({_veces} cambios en el historial)",
                color=("#2563eb", "#16a34a", "#f59e0b", "#db2777", "#7c3aed", "#0891b2")[n % 6], priority="high" if n < 5 else "medium",
                start_date=min(dias).isoformat(), end_date=self.fin.isoformat(), sort_order=n, created_by=self.pm["id"],
                created_at=utc(self.inicio))
        if "gestion" not in self.epicas:  # setdefault evaluaba el add y dejaba una épica vacía duplicada
            self.epicas["gestion"] = self.add("epics", project_id=self.pid, title=self.areas.get("gestion", "Gestión"),
                                              is_active=True, status="in_progress", sort_order=99,
                                              created_by=self.pm["id"], created_at=utc(self.inicio))
        orden = ["plataforma", "seguridad", "service_desk", "ia_agentes", "portal", "fde"]
        for a, b in zip(orden, orden[1:], strict=False):
            if a in self.epicas and b in self.epicas:
                self.add("epic_dependencies", epic_id=self.epicas[b], depends_on_id=self.epicas[a], is_active=True)

    def _tarea(self, codigo: str, titulo: str, area: str, estado: str, ini: date, fin: date, horas: float,
               persona: dict, descripcion: str, tipo: str = "story") -> dict:
        hecho = estado == "done"
        tid = self.add("tasks", code=codigo, project_id=self.pid, phase_id=self.fase_de(fin)["id"], title=titulo[:250],
                       description=descripcion, acceptance_criteria="Revisado, con sus tests en verde y documentado",
                       assignee_id=persona["id"], reporter_id=self.pm["id"], status=estado,
                       priority="high" if tipo == "bug" else "medium", estimated_hours=horas, story_points=_puntos(horas),
                       issue_type=tipo, start_date=ini, due_date=fin,
                       started_at=utc(ini, 9) if estado not in ("todo", "backlog") else None,
                       completed_at=utc(fin, 18) if hecho else None,
                       progress_pct=100.0 if hecho else (50.0 if estado == "in_progress" else 0.0), is_active=True,
                       created_at=utc(ini, 8), updated_at=utc(min(fin, self.hoy), 18), created_by=self.pm["id"], version=1)
        self.add("epic_tasks", epic_id=self.epicas.get(area, self.epicas["gestion"]), task_id=tid, is_active=True)
        t = {"id": tid, "area": area, "ini": ini, "fin": fin, "estado": estado, "puntos": _puntos(horas), "codigo": codigo}
        self.tareas_.append(t)
        return t

    def _tareas_de_commits(self) -> None:
        grupos: dict[tuple, list] = defaultdict(list)
        for c in self.commits:
            grupos[(_lunes(c["dia"]), c["area"])].append(c)
        for n, ((_semana, area), lista) in enumerate(sorted(grupos.items()), start=1):
            horas = round(sum(_horas_de_commit(c) for c in lista), 1)
            perfil = Counter(c["perfil"] for c in lista).most_common(1)[0][0]
            tipo = "bug" if sum(_es_arreglo(c) for c in lista) * 2 > len(lista) else "story"
            detalle = "\n".join(f"- {c['hash']} · {c['asunto']}" for c in lista[:8])
            t = self._tarea(f"TSK-CFLOW-{n:04d}", f"{self.areas.get(area, area)}: {lista[0]['asunto']}", area, "done",
                            lista[0]["dia"], lista[-1]["dia"], horas, self.persona(perfil, lista[0]["hash"]),
                            f"{len(lista)} commits de la semana:\n{detalle}", tipo)
            for c in lista:
                c["tarea"] = t
                self.add("commit_links", task_id=t["id"], link_type="commit", external_id=c["hash"], title=c["asunto"],
                         url=f"https://github.example.com/{REPO}/commit/{c['hash']}",
                         author=self.persona(c["perfil"], c["hash"])["nombre"], state="merged",
                         created_at_ext=utc(c["dia"], c["hora"]), synced_at=utc(c["dia"], c["hora"]))

    def _tareas_de_pendiente(self) -> None:
        estados = {"hecho": "done", "en_curso": "in_progress", "pendiente": "todo"}
        abiertas = [f for f in self.datos["pendiente"] if f["estado"] != "hecho"]
        hueco = max(1, (self.fin - self.hoy).days // max(1, len(abiertas)))
        anterior, self.tareas_pendiente = None, {}
        for f in self.datos["pendiente"]:
            area = _area_de_texto(f["titulo"])
            if f["estado"] == "hecho":
                fin = date.fromisoformat(f["fecha"]) if f["fecha"] else self.hoy
                ini = fin - timedelta(days=3)
            else:
                k = abiertas.index(f)
                ini, fin = self.hoy - timedelta(days=2 if f["estado"] == "en_curso" else 0), self.hoy + timedelta(days=hueco * (k + 1))
            t = self._tarea(f"TSK-CFLOW-P{f['n']}", f["titulo"], area, estados[f["estado"]], min(ini, fin), fin,
                            8.0, self.persona(self._perfil_de_area(area), f["n"]), f"{f['fase']}. {f['detalle']}",
                            "task")
            self.tareas_pendiente[f["n"]] = t
            if f["estado"] != "hecho" and anterior:
                self._dependencia(anterior, t)
            anterior = t if f["estado"] != "hecho" else anterior
        if "55" in self.tareas_pendiente and "62" in self.tareas_pendiente:
            self._dependencia(self.tareas_pendiente["55"], self.tareas_pendiente["62"])

    @staticmethod
    def _perfil_de_area(area: str) -> str:
        return {"experiencia": "ux", "calidad": "qa", "plataforma": "devops", "seguridad": "seguridad", "fde": "fde",
                "gestion": "pm", "ia_agentes": "arquitecto"}.get(area, "backend")

    def _dependencia(self, a: dict, b: dict) -> None:
        self.add("task_dependencies", predecessor_id=a["id"], successor_id=b["id"], dependency_type="finish_to_start",
                 is_active=True, lag_days=0, link_type="blocks", created_by=self.pm["id"], created_at=utc(self.inicio))

    def _sprints(self) -> None:
        self.sprints_ = []
        ini, n = _lunes(self.inicio), 0
        while ini <= self.fin:
            n += 1
            fin = ini + timedelta(days=6)
            tareas = [t for t in self.tareas_ if ini <= t["fin"] <= fin]
            self._sprint(n, ini, fin, tareas)
            ini = fin + timedelta(days=1)

    def _sprint(self, n: int, ini: date, fin: date, tareas: list[dict]) -> None:
        estado = "completed" if fin < self.hoy else ("active" if ini <= self.hoy else "planning")
        plan = float(sum(t["puntos"] for t in tareas))
        hecho = float(sum(t["puntos"] for t in tareas if t["estado"] == "done"))
        areas = Counter(t["area"] for t in tareas).most_common(2)
        objetivo = " y ".join(self.areas.get(a, a) for a, _ in areas) or "Refinamiento y traspaso"
        sid = self.add("sprints", project_id=self.pid, number=n, name=f"Sprint {n} · semana del {ini:%d/%m}",
                       goal=f"Avanzar en {objetivo}", status=estado, start_date=ini, end_date=fin, planned_points=plan,
                       completed_points=hecho if estado == "completed" else 0.0,
                       velocity=hecho if estado == "completed" else None,
                       went_well="Entregas pequeñas y vigilantes en verde" if estado == "completed" else None,
                       to_improve="Medir antes de dar algo por hecho" if estado == "completed" else None,
                       created_by=self.pm["id"], created_at=utc(ini - timedelta(days=1)),
                       closed_at=utc(fin, 18) if estado == "completed" else None)
        self.sprints_.append({"id": sid, "ini": ini, "fin": fin, "estado": estado})
        for orden, t in enumerate(tareas):
            self.add("sprint_tasks", sprint_id=sid, task_id=t["id"], is_active=True, backlog_order=orden, added_at=utc(ini, 9))
        if estado == "completed" and tareas:
            arreglos = sum(1 for c in self.commits if ini <= c["dia"] <= fin and _es_arreglo(c))
            self.add("sprint_retro_notes", sprint_id=sid, project_id=self.pid, velocity_completed=hecho,
                     velocity_planned=plan, completion_rate_pct=round(100 * hecho / plan, 1) if plan else 0.0,
                     blocked_count=0, added_mid_sprint=arreglos, carryover_count=0,
                     went_well_items=js([f"Avance en {objetivo}", "Demo semanal aceptada por el cliente"]),
                     improve_items=js([f"{arreglos} correcciones en la semana: reforzar las pruebas"] if arreglos else
                                      ["Refinar antes las historias grandes"]),
                     action_items=js(["Revisar la tabla de PENDIENTE al cerrar cada punto"]), is_active=True,
                     facilitated_by_id=self.pm["id"], created_at=utc(fin, 17))

    def _entregables(self) -> None:
        self.entregables = {}
        for i, f in enumerate(self.fases_):
            estado = "accepted" if f["estado"] == "completed" else ("in_progress" if f["estado"] == "active" else "planned")
            self.entregables[f["id"]] = self.add(
                "deliverables", code=f"DEL-CFLOW-{i + 1}", project_id=self.pid, phase_id=f["id"],
                name=f"Entregable · {f['nombre']}", format="Software", status=estado, planned_date=f["fin"],
                delivered_date=f["fin"] if estado == "accepted" else None,
                accepted_date=f["fin"] + timedelta(days=3) if estado == "accepted" else None, owner_id=self.pm["id"],
                delivered_by=self.pm["id"] if estado == "accepted" else None, client_contact=self.firmante,
                milestone_id=f["hito"], billing_pct=20.0, sort_order=i, is_active=True,
                acceptance_criteria="UAT por módulo firmada por la usuaria clave", created_at=utc(self.inicio))

    def _registro_de_versiones(self) -> None:
        for fecha, titulo in self.datos["versiones"]:
            d = date.fromisoformat(fecha)
            if d > self.hoy:
                continue
            tipo = "bugfix" if titulo.lower().startswith(PALABRAS_DE_ARREGLO) else "feature"
            self.add("project_changelog_entries", project_id=self.pid, version_tag=f"{d:%Y.%m.%d}", entry_date=d,
                     entry_type=tipo, title=titulo[:255], description="Nota de versión del CHANGELOG del producto",
                     is_auto_generated=False, author_id=self.pm["id"], created_at=utc(d, 19), updated_at=utc(d, 19),
                     is_active=True)

    # ── imputaciones ─────────────────────────────────────────────────────────
    def imputaciones(self) -> None:
        horas: dict[tuple, float] = defaultdict(float)
        for c in self.commits:
            p = self.persona(c["perfil"], c["hash"])
            horas[(p["id"], c["dia"], c["tarea"]["id"])] += _horas_de_commit(c)
        for d in sorted({c["dia"] for c in self.commits}):
            if d.weekday() < 5:
                horas[(self.pm["id"], d, None)] += 1.5
        dia_persona: dict[tuple, float] = defaultdict(float)
        for (uid, d, _t), h in horas.items():
            dia_persona[(uid, d)] += h
        coste = {p["id"]: p["coste"] for p in self.equipo_}
        self.horas_por_persona: dict[str, float] = defaultdict(float)
        for (uid, d, tid), h in sorted(horas.items(), key=lambda x: (x[0][1], x[0][0], x[0][2] or "")):
            h = round(h * min(1.0, 8.0 / dia_persona[(uid, d)]), 1)
            if h <= 0:
                continue
            self.horas_por_persona[uid] += h
            aprobada = d < self.hoy - timedelta(days=7)
            self.add("imputations", user_id=uid, task_id=tid, project_id=self.pid, date=d, hours=h,
                     hourly_rate_snapshot=TARIFA_VENTA, cost_amount=round(coste[uid] * h, 2),
                     description="Seguimiento y coordinación" if tid is None else "Desarrollo según los commits del día",
                     is_approved=aprobada, approved_by=self.pm["id"] if aprobada else None,
                     approved_at=utc(d + timedelta(days=7)) if aprobada else None, is_billable=True,
                     work_type="billable", is_invoiced=False, is_active=True, created_at=utc(d, 19), updated_at=utc(d, 19))

    # ── IA y herramientas (el real) ──────────────────────────────────────────
    def ia_y_herramientas(self) -> None:
        catalogo = json.loads((Path(__file__).resolve().parents[3] / "core" / "ai_models.json").read_text(encoding="utf-8"))
        self.modelos = [m for m in catalogo.get("anthropic", []) if m.get("cost_in")][:3]
        self.uso_usd: dict[str, float] = defaultdict(float)
        filas = []
        for n, c in enumerate(self.commits):
            for agente in self._agentes_de(n, c):
                filas.append(self._uso(agente, c))
        self.r.insertar(M("ai_usage_logs"), filas)
        self._licencias()
        self._gastos_de_nube()

    @staticmethod
    def _agentes_de(n: int, c: dict) -> list[str]:
        tam = c["lineas_mas"] + c["lineas_menos"]
        agentes = [AGENTES[0]] * (1 + (tam > 400) + (tam > 2000))
        if c["perfil"] == "qa" or "revis" in c["asunto"].lower():
            agentes.append(AGENTES[1])
        if n % 9 == 0:
            agentes.append(AGENTES[2])
        return agentes

    def _uso(self, agente: str, c: dict, tarea: str | None = None, cuando: datetime | None = None) -> dict:
        rng = self.rng
        modelo = rng.choices(self.modelos, weights=[2, 6, 2][:len(self.modelos)])[0]
        t_in, t_out = rng.randint(20_000, 220_000), rng.randint(2_000, 30_000)
        coste = round(t_in / 1e6 * modelo["cost_in"] + t_out / 1e6 * modelo["cost_out"], 4)
        cuando = cuando or datetime(c["dia"].year, c["dia"].month, c["dia"].day, c["hora"], rng.randint(0, 59), tzinfo=timezone.utc)
        self.uso_usd[_mes(cuando.date())] += coste
        return {"user_id": self.persona(c["perfil"], c["hash"])["id"], "module": agente, "model": modelo["id"],
                "tokens_in": t_in, "tokens_out": t_out, "cost_usd": coste, "latency_ms": rng.randint(900, 45_000),
                "success": True, "created_at": cuando, "project_id": self.pid,
                "task_id": tarea or c.get("tarea", {}).get("id")}

    def _licencias(self) -> None:
        inicio = self.inicio
        for nombre, proveedor, partida, moneda, precio, reales, _plan, titular in HERRAMIENTAS:
            anual = round(precio * reales * 12, 2)
            contrato = self.add("alm_contracts", title=f"Suscripción {nombre}", reference=f"SUS-{proveedor[:3].upper()}-CFLOW",
                                type="subscription", status="active", is_active=True, start_date=inicio,
                                renewal_date=inicio + timedelta(days=365), auto_renew=True, annual_value=anual,
                                billing_cycle="monthly", currency=moneda, owner_id=self.arq["id"], project_id=self.pid,
                                notes=f"{proveedor}: {reales} × {precio} {moneda}/mes", created_at=utc(inicio))
            lic = self.add("alm_licenses", contract_id=contrato, name=nombre, product_name=nombre, edition=nombre.split()[-1],
                           type="subscription", platform="web", status="active", is_active=True, total_seats=reales,
                           metric="named_user" if titular == "user" else "volume", partida_presupuesto=partida,
                           purchase_date=inicio, annual_cost=anual, project_id=self.pid, environment="all",
                           notes=f"Partida de presupuesto: {partida}", created_at=utc(inicio))
            quien = {"holder_user_id": self.arq["id"]} if titular == "user" else {"holder_project_id": self.pid}
            self.add("alm_license_assignments", resource_type="license", license_id=lic, holder_type=titular, mode="assignment",
                     quantity=reales, status="active", valid_from=inicio, charge_project_id=self.pid,
                     reason="Herramienta del proyecto", source="manual", assigned_by=self.pm["id"], assigned_at=utc(inicio),
                     **quien)
        self.lote.volcar(self.r, ["alm_contracts", "alm_licenses", "alm_license_assignments"])

    def _gastos_de_nube(self) -> None:
        devops = self.por_perfil["devops"][0]
        for n, mes in enumerate(meses(self.inicio, self.hoy), start=1):
            d = mes.replace(day=28)
            if d > self.hoy:
                break
            self.add("expenses", code=f"EXP-CFLOW-{n:02d}", user_id=devops["id"], project_id=self.pid, category="software",
                     description=f"Nube: consumo variable de {mes:%m/%Y} (cómputo y transferencia)",
                     amount=round(self.rng.uniform(80, 140), 2), currency="EUR", expense_date=d, country="ES",
                     is_billable=False, status="approved", submitted_at=utc(d, 10), reviewed_by=self.pm["id"],
                     reviewed_at=utc(d + timedelta(days=1), 10), created_at=utc(d, 10))

    # ── presupuesto (el plan) ────────────────────────────────────────────────
    def presupuesto(self) -> None:
        from app.services import presupuestos_preparar as prep
        b = Budget(organization_id=self.ctx.org_id, name=f"Presupuesto {NOMBRE}", year=self.inicio.year,
                   project_id=self.pid, total_amount=0, currency="EUR", ambito="proyecto", cliente_id=self.cid,
                   tipo_proyecto="development", periodo_desde=self.inicio.replace(day=1),
                   periodo_hasta=self.fin.replace(day=1), version=1, estado="aprobado", is_approved=True,
                   approved_by=self.admin.id if self.admin else None, approved_at=utc(self.inicio - timedelta(days=5)),
                   created_by=self.pm["id"], responsable_id=self.pm["id"], escenario="base",
                   created_at=utc(self.inicio - timedelta(days=10)))
        self.db.add(b)
        self.db.flush()
        for datos in self._partidas():
            extra = {k: datos.pop(k) for k in ("mes_desde", "moneda") if k in datos}
            linea = prep.nueva_partida(self.db, b, datos)
            for k, v in extra.items():
                setattr(linea, k, v)
            prep.calcular(self.db, b, linea)
        horas = round(sum(float(x.horas or 0) for x in b.lines if x.tipo == "personal"), 1)
        self.db.execute(text("UPDATE projects SET budget_hours = :h, budget_amount = :a, contract_amount = :a WHERE id = :p"),
                        {"h": horas, "a": round(horas * TARIFA_VENTA, 2), "p": self.pid})
        self.db.execute(text("UPDATE contracts SET total_amount = :a WHERE project_id = :p"),
                        {"a": round(horas * TARIFA_VENTA, 2), "p": self.pid})
        b.total_amount = round(sum(float(x.importe or 0) for x in b.lines), 2)
        b.techo = round(float(b.total_amount) * 1.1, -2)
        self.db.flush()
        self.presupuesto_ = b
        self.r.sumar("budgets", 1)
        self.r.sumar("budget_lines", len(b.lines))

    def _partidas(self) -> list[dict]:
        meses_total = len(list(meses(self.inicio, self.fin)))
        meses_con_uso = max(1, len(self.uso_usd))
        # Personal: lo imputado hasta hoy al mismo ritmo hasta el fin previsto (unos meses quedan por encima del plan).
        factor = meses_total / max(1, len(list(meses(self.inicio, self.hoy))))
        partidas = [{"tipo": "personal", "descripcion": f"Dedicación · {p['puesto']}", "user_id": p["id"],
                     "perfil": p["puesto"], "horas": round(self.horas_por_persona.get(p["id"], 40.0) * factor, 1),
                     "coste_hora": p["coste"]} for p in self.equipo_]
        for nombre, _prov, partida, moneda, precio, _reales, plan, _t in HERRAMIENTAS:
            partidas.append({"tipo": partida, "descripcion": "Claude Team — asiento premium" if partida == "ia" else nombre,
                             "unidades": plan, "precio_unitario": precio, "recurrencia": "mensual",
                             "mes_desde": _mes(self.inicio), "moneda": moneda})
        consumo = round(sum(self.uso_usd.values()) / meses_con_uso * meses_total * 0.85, -1)
        # En dólares, como el uso: unidades × precio mensual para que cada mes se convierta a su tipo.
        partidas.append({"tipo": "ia", "descripcion": "Consumo por uso de modelos", "unidades": 1,
                         "precio_unitario": round(consumo / meses_total, 2), "recurrencia": "mensual",
                         "mes_desde": _mes(self.inicio), "moneda": "USD",
                         "justificacion": "Tokens de los agentes (código, revisión, asistente y del ticket al PR)"})
        return partidas

    # ── de la incidencia al código ───────────────────────────────────────────
    def incidencias_a_codigo(self) -> None:
        arreglos = [c for c in self.commits if _es_arreglo(c)]
        cuaderno = [c for c in arreglos if "404/429" in c["asunto"]]
        paso = max(1, len(arreglos) // MAX_TICKETS)
        elegidos = list({c["hash"]: c for c in cuaderno + arreglos[::paso]}.values())[:MAX_TICKETS]
        self.repo = self.add("ticket_pr_repos", project_id=self.pid, provider="github", repo_full_name=REPO,
                             default_branch="main", test_command="pytest -q", download_mode="full", is_active=True,
                             created_by=self.arq["id"], created_at=utc(self.inicio))
        self.problemas: dict[str, str] = {}
        usos = []
        for n, c in enumerate(elegidos, start=1):
            usos.append(self._del_ticket_al_despliegue(n, c))
        self.lote.volcar(self.r, ["sd_problems", "sd_tickets", "sd_incident_to_problem", "ticket_pr_repos",
                                  "sd_change_requests", "votos_de_comite", "git_pull_requests", "ticket_pr_runs",
                                  "git_deployments"])
        self.r.insertar(M("ai_usage_logs"), usos)

    def _problema(self, c: dict) -> str:
        area = c["area"]
        if area not in self.problemas:
            nombre = self.areas.get(area, area)
            self.problemas[area] = self.add(
                "sd_problems", number=self.ctx.codigo("CFP", 4), title=f"Fallos recurrentes en {nombre}",
                description=f"Varias incidencias del cliente en {nombre} con la misma causa de fondo.",
                status="resolved", priority="p2_high", root_cause="Falta de prueba de regresión en el flujo afectado",
                workaround="Recargar la pantalla y repetir la operación",
                fix_description="Corrección en el código y test de regresión añadido", rca_type="5_whys",
                project_id=self.pid, owner_user_id=self.arq["id"], investigation_started_at=utc(c["dia"] - timedelta(days=1)),
                resolved_at=utc(c["dia"], 20), created_at=utc(c["dia"] - timedelta(days=2)))
        return self.problemas[area]

    def _del_ticket_al_despliegue(self, n: int, c: dict) -> dict:
        p = self.persona(c["perfil"], c["hash"])
        abierto = datetime(c["dia"].year, c["dia"].month, c["dia"].day, 8, 30, tzinfo=timezone.utc) - timedelta(days=1)
        resuelto = utc(c["dia"], c["hora"]) + timedelta(hours=1)
        problema = self._problema(c)
        tk = self.add("sd_tickets", number=self.ctx.codigo("CFT", 4), ticket_type="incident",
                      title=f"Incidencia del cliente: {c['asunto']}"[:250],
                      description=f"La usuaria clave informa del fallo desde el portal. Se resuelve con el cambio {c['hash']}.",
                      status="closed", priority="p2_high" if n % 3 == 0 else "p3_medium", urgency="high", impact="department",
                      support_level="l3", requester_client_id=self.portal, requester_name=self.firmante,
                      assigned_to_user_id=p["id"], project_id=self.pid, client_id=self.cid, problem_id=problema,
                      first_response_at=abierto + timedelta(minutes=40), resolved_at=resuelto,
                      closed_at=resuelto + timedelta(days=1), resolution=f"Corregido en el commit {c['hash']} y desplegado.",
                      resolution_code="fixed", source="portal", created_at=abierto, updated_at=resuelto,
                      created_by_user_id=self.pm["id"])
        self.add("sd_incident_to_problem", problem_id=problema, ticket_id=tk, is_causal=True, linked_by=self.arq["id"],
                 linked_at=abierto + timedelta(hours=2))
        cambio = self._cambio_itil(c, tk, problema, resuelto)
        pr = self.add("git_pull_requests", task_id=c["tarea"]["id"], project_id=self.pid, provider="github",
                      repo_full_name=REPO, pr_number=100 + n, pr_title=c["asunto"][:250],
                      pr_url=f"https://github.example.com/{REPO}/pull/{100 + n}", author_login=f"agente-{p['perfil']}",
                      source_branch=f"ticket/cft-{n:03d}", target_branch="main", status="merged", merged_at=resuelto,
                      created_at=abierto + timedelta(hours=3), updated_at=resuelto)
        uso = self._uso(AGENTES[3], c, cuando=abierto + timedelta(hours=2))
        self.add("ticket_pr_runs", source_type="ticket", ticket_id=tk, task_id=c["tarea"]["id"], project_id=self.pid,
                 repo_id=self.repo, provider="github", repo_full_name=REPO, base_branch="main", base_sha=c["hash"],
                 branch_name=f"ticket/cft-{n:03d}", engine="opencode", model=uso["model"],
                 instruction=f"Corregir: {c['asunto']}", plan_text="1. Reproducir con un test.\n2. Corregir.\n3. Pasar los tests.",
                 status="merged", launched_by=p["id"], plan_decided_by=self.arq["id"],
                 plan_decided_at=abierto + timedelta(hours=2, minutes=30), diff_summary=f"{c['ficheros']} ficheros, "
                 f"+{c['lineas_mas']} −{c['lineas_menos']}", tests_ran=True, tests_passed=True, pr_number=100 + n,
                 pr_url=f"https://github.example.com/{REPO}/pull/{100 + n}", head_sha=c["hash"], pr_status_state="success",
                 ci_state="success", change_id=cambio, tokens_in=uso["tokens_in"], tokens_out=uso["tokens_out"],
                 cost_usd=uso["cost_usd"], agent_seconds=self.rng.randint(300, 2400), started_at=abierto + timedelta(hours=2),
                 finished_at=abierto + timedelta(hours=3), created_at=abierto + timedelta(hours=2), updated_at=resuelto)
        self.add("git_deployments", task_id=c["tarea"]["id"], project_id=self.pid, pr_id=pr, provider="github",
                 repo_full_name=REPO, environment="production", deploy_url="https://pro.atalaya-sp.example.com",
                 status="success", sha=c["hash"], deployed_at=resuelto + timedelta(hours=2),
                 created_at=resuelto + timedelta(hours=2), updated_at=resuelto + timedelta(hours=2))
        self.uat_por_area[c["area"]].append(c)
        return uso

    def _cambio_itil(self, c: dict, ticket: str, problema: str, resuelto: datetime) -> str:
        votantes = [self.arq, self.por_perfil["seguridad"][0], self.pm]
        cid = self.add("sd_change_requests", number=self.ctx.codigo("CFC", 4), title=f"Corrección en producción: {c['asunto']}"[:250],
                       description="Cambio normal que lleva la corrección del ticket a producción.", change_type="normal",
                       status="implemented", risk="low", priority="p3_medium", planned_start=resuelto,
                       planned_end=resuelto + timedelta(hours=3), actual_start=resuelto + timedelta(hours=1),
                       actual_end=resuelto + timedelta(hours=2), implementation_plan="Desplegar la imagen con el PR fusionado",
                       rollback_plan="Volver a la imagen anterior", test_plan="Pruebas de humo y del caso del ticket",
                       business_justification="Incidencia del cliente en producción", requester_id=self.pm["id"],
                       owner_id=self.arq["id"], approver_id=self.pm["id"], approved_at=resuelto,
                       approved_by=self.pm["id"], related_ticket_id=ticket, related_problem_id=problema, cab_quorum=2,
                       cab_meeting_at=resuelto - timedelta(hours=1), implementer_id=self.por_perfil["devops"][0]["id"],
                       created_at=resuelto - timedelta(hours=4), updated_at=resuelto + timedelta(hours=2))
        for v in votantes:
            self.add("votos_de_comite", comite="itil", sd_change_id=cid, votante_id=v["id"], decision="approved",
                     nota="Riesgo bajo y vuelta atrás probada", decidido_en=resuelto - timedelta(minutes=30),
                     creado_en=resuelto - timedelta(hours=3))
        return cid

    # ── peticiones de cambio del proyecto ────────────────────────────────────
    def cambios(self) -> None:
        estados = {"hecho": "implemented", "en_curso": "approved", "pendiente": "submitted"}
        self.cambios_ = []
        encargos = [f for f in self.datos["pendiente"] if "encargo del usuario" in f["detalle"].lower()
                    or "encargo del usuario" in f["titulo"].lower()]
        for k, f in enumerate(encargos or self.datos["pendiente"][-4:], start=1):
            pedido = self.tareas_pendiente[f["n"]]["ini"] - timedelta(days=2)
            estado = estados[f["estado"]]
            aprobado = estado in ("approved", "implemented")
            cid = self.add("change_requests", code=f"CR-CFLOW-{k}", project_id=self.pid, title=f"Ampliación: {f['titulo']}"[:250],
                           description=f["detalle"], justification="Encargo de la patrocinadora en el comité de seguimiento",
                           impact="medium", cost_impact=float(self.rng.choice((4000, 9000, 15000))),
                           schedule_impact_days=self.rng.randint(3, 15), status=estado, is_active=True,
                           requested_by=self.pm["id"], reviewed_by=self.arq["id"], approved_by=self.pm["id"] if aprobado else None,
                           submitted_at=pedido, reviewed_at=pedido + timedelta(days=1),
                           approved_at=pedido + timedelta(days=2) if aprobado else None,
                           implemented_at=self.tareas_pendiente[f["n"]]["fin"] if estado == "implemented" else None,
                           created_at=utc(pedido))
            self.cambios_.append((cid, f, estado, pedido))
            for v in (self.arq, self.pm, self.por_perfil["seguridad"][0]):
                self.add("votos_de_comite", comite="proyecto", change_request_id=cid, votante_id=v["id"],
                         decision="approved" if aprobado else "pending", decidido_en=utc(pedido + timedelta(days=2)) if aprobado else None,
                         nota="Conforme con el impacto" if aprobado else None, creado_en=utc(pedido, 10))
        self.lote.volcar(self.r, ["change_requests", "votos_de_comite"])

    # ── UAT por módulo ───────────────────────────────────────────────────────
    def uat(self) -> None:
        por_area: dict[str, list] = defaultdict(list)
        for c in self.commits:
            por_area[c["area"]].append(c)
        abiertas = {t["area"] for t in self.tareas_ if t["estado"] != "done"}
        for n, (area, lista) in enumerate(sorted(por_area.items()), start=1):
            self._sesion_uat(n, area, lista, area in abiertas)

    def _sesion_uat(self, n: int, area: str, lista: list[dict], abierta: bool) -> None:
        fin = lista[-1]["dia"]
        fase = self.fase_de(fin)
        estado = "in_progress" if abierta else ("conditional" if self.uat_por_area.get(area) else "passed")
        firmada = estado in ("passed", "conditional")
        sid = self.add("uat_sessions", code=f"UAT-CFLOW-{n:02d}", project_id=self.pid,
                       deliverable_id=self.entregables[fase["id"]], title=f"UAT · {self.areas.get(area, area)}",
                       description="Pruebas de aceptación del módulo con la usuaria clave", test_environment="Preproducción",
                       status=estado, available_from=fin - timedelta(days=5), deadline=fin + timedelta(days=5),
                       completed_at=utc(fin + timedelta(days=3), 16) if firmada else None,
                       client_result=estado if firmada else "in_progress",
                       client_notes="Aceptado con observaciones corregidas" if estado == "conditional" else None,
                       client_signed_by=self.portal if firmada else None,
                       client_signed_at=utc(fin + timedelta(days=3), 17) if firmada else None,
                       internal_signed_by=self.pm["id"] if firmada else None, created_at=utc(fin - timedelta(days=6)))
        paso = max(1, len(lista) // 6)
        for orden, c in enumerate(lista[::paso][:6]):
            ok = firmada or orden % 3 != 2
            self.add("uat_test_cases", session_id=sid, title=f"Comprobar: {c['asunto']}"[:250], order=orden,
                     steps="1. Entrar con la usuaria clave\n2. Repetir el flujo del cambio\n3. Comprobar el resultado",
                     expected_result="El flujo funciona como en la nota de versión", status="passed" if ok else "pending",
                     actual_result="Correcto" if ok else None, tested_at=utc(fin + timedelta(days=2)) if ok else None)
            # La pestaña UAT del proyecto lee uat_cases (casos internos); se siembra el mismo caso.
            self.add("uat_cases", project_id=self.pid, title=f"Comprobar: {c['asunto']}"[:300],
                     description="1. Entrar con la usuaria clave\n2. Repetir el flujo del cambio\n3. Comprobar el resultado",
                     expected_result="El flujo funciona como en la nota de versión", status="passed" if ok else "pending",
                     actual_result="Correcto" if ok else None, priority="medium", assigned_to_id=self.pm["id"],
                     executed_at=utc(fin + timedelta(days=2)) if ok else None, is_active=True,
                     created_at=utc(fin - timedelta(days=6)))
        for c in self.uat_por_area.get(area, [])[:2]:
            self.add("uat_issues", session_id=sid, title=f"Fallo: {c['asunto']}"[:250],
                     description="Detectado en la UAT; ver el ticket y el PR que lo corrigen", severity="medium",
                     status="fixed", reported_by=self.portal, steps_to_reproduce="Ver el caso de prueba",
                     fixed_at=utc(c["dia"], 20), created_at=utc(c["dia"] - timedelta(days=1)))

    # ── gobierno: PIR, lecciones, riesgos, RACI, actas ───────────────────────
    def gobierno(self) -> None:
        self._pir()
        self._lecciones()
        self._riesgos()
        self._raci()
        self._actas()

    def _pir(self) -> None:
        participantes = js([p["id"] for p in (self.pm, self.arq, self.por_perfil["qa"][0])])
        for n, f in enumerate([f for f in self.fases_ if f["estado"] == "completed"], start=1):
            cerrado = f["fin"] + timedelta(days=10) <= self.hoy
            pir = self.add("pir_revisiones", codigo=f"PIR-CFLOW-{n:02d}", titulo=f"Revisión tras la fase: {f['nombre']}",
                           origen_tipo="project", project_id=self.pid, milestone_id=f["hito"], motivo="manual",
                           tipo="development", estado="cerrado" if cerrado else "enviado", obligatorio=n == 1,
                           fecha_prevista=f["fin"] + timedelta(days=7), fecha_real=f["fin"] + timedelta(days=7),
                           responsable_id=self.pm["id"], participantes=participantes, objetivos_cumplidos="si" if n % 2 else "parcial",
                           resultado="exito" if n % 2 else "exito_parcial",
                           resumen=f"La fase «{f['nombre']}» se entregó con sus UAT firmadas; las desviaciones se explican en el informe.",
                           kpis=js([{"nombre": "Cambios entregados", "unidad": "commits",
                                     "despues": sum(1 for c in self.commits if f["ini"] <= c["dia"] <= f["fin"])}]),
                           hubo_marcha_atras=False, satisfaccion_media=4.4, enviado_por=self.pm["id"],
                           enviado_en=utc(f["fin"] + timedelta(days=7)), aprobado_por=self.arq["id"] if cerrado else None,
                           aprobado_en=utc(f["fin"] + timedelta(days=9)) if cerrado else None,
                           cerrado_por=self.pm["id"] if cerrado else None,
                           cerrado_en=utc(f["fin"] + timedelta(days=10)) if cerrado else None, reaperturas=0,
                           creado_por=self.pm["id"], created_at=utc(f["fin"]))
            for k, texto in enumerate(("Añadir test de regresión a cada corrección", "Medir RAM antes de lanzar pruebas")):
                self.add("pir_acciones", pir_id=pir, descripcion=texto, responsable_id=self.por_perfil["qa"][0]["id"] if k == 0 else self.arq["id"],
                         fecha_limite=f["fin"] + timedelta(days=30), estado="hecha" if cerrado else "abierta",
                         project_id=self.pid, creado_por=self.pm["id"], created_at=utc(f["fin"] + timedelta(days=7)))
        self.lote.volcar(self.r, ["pir_revisiones", "pir_acciones"])

    def _lecciones(self) -> None:
        for n, d in enumerate(self.datos["decisiones"], start=1):
            self.add("lecciones", codigo=f"LEC-CFLOW-{n:02d}", titulo=d["titulo"][:250], tipo="repetir" if n % 3 else "evitar",
                     categoria="equipo" if n == 1 else "tecnica", severidad="media",
                     que_paso=f"En el proyecto se decidió: {d['titulo']}.", causa="Lo aprendido durante el desarrollo",
                     impacto="Menos retrabajo y entregas medidas", recomendacion=d["resumen"] or d["titulo"],
                     estado="validada", origen_tipo="project", origen_id=self.pid, origen_ref=CODIGO, proyecto_id=self.pid,
                     cliente_id=self.cid, tipo_proyecto="development", etiquetas="contecflow,decisión", autor_id=self.pm["id"],
                     validada_por=self.arq["id"], validada_en=utc(self.hoy - timedelta(days=3)), created_at=utc(self.hoy - timedelta(days=5)))

    def _riesgos(self) -> None:
        puntos = {"low": 0.2, "medium": 0.5, "high": 0.7}
        impacto = {"moderate": 3, "major": 4, "critical": 5}
        for n, (titulo, cat, prob, imp) in enumerate(RIESGOS, start=1):
            ident = self.inicio + timedelta(days=20 * n)
            cerrado = n in (3, 4)
            self.add("risks", code=f"RSK-CFLOW-{n}", project_id=self.pid, title=titulo, category=cat, probability=prob,
                     impact=imp, risk_score=round(puntos[prob] * impacto[imp], 2),
                     status="closed" if cerrado else ("materialized" if n == 1 else "monitoring"), is_active=True,
                     mitigation_plan="Plan revisado en el comité semanal", contingency_plan="Repartir el trabajo y reprogramar",
                     response_type="mitigate", owner_id=self.arq["id"], identified_by=self.pm["id"], identified_date=ident,
                     review_date=ident + timedelta(days=30), closed_date=ident + timedelta(days=45) if cerrado else None,
                     cost_impact_min=500.0, cost_impact_max=8000.0, schedule_impact_days=5, created_at=utc(ident))

    def _raci(self) -> None:
        roles = (("responsible", None), ("accountable", self.pm), ("consulted", self.arq),
                 ("informed", self.por_perfil["fde"][0]))
        for area, eid in self.epicas.items():
            for rol, quien in roles:
                p = quien or self.persona(self._perfil_de_area(area), area)
                self.add("raci_entries", project_id=self.pid, item_type="epic", item_label=self.areas.get(area, area),
                         item_id=eid, user_id=p["id"], role=rol, is_active=True, created_at=utc(self.inicio))

    def _actas(self) -> None:
        self.actas = []
        decisiones = self.datos["decisiones"] or [{"titulo": "Seguir el plan"}]
        for n, mes in enumerate(meses(self.inicio, self.hoy)):
            d = min(fin_de_mes(mes) - timedelta(days=2), self.hoy)
            del_mes = [c for c in self.commits if _mes(c["dia"]) == _mes(mes)]
            areas = [self.areas.get(a, a) for a, _ in Counter(c["area"] for c in del_mes).most_common(3)]
            acuerdos = [decisiones[(n + k) % len(decisiones)]["titulo"] for k in range(2)]
            resumen = f"{len(del_mes)} cambios entregados en el mes; foco en {', '.join(areas) or 'planificación'}."
            mid = self.add("ai_meetings", project_id=self.pid, client_id=self.cid, title=f"Comité de seguimiento {mes:%m/%Y}",
                           meeting_date=utc(d, 10), platform="teams", duration_min=60,
                           participants=js([self.pm["nombre"], self.arq["nombre"], self.contactos[0][1]]),
                           summary=resumen, decisions=js(acuerdos), risks_mentioned=js([RIESGOS[n % len(RIESGOS)][0]]),
                           status="lista", origin="upload", original_language="es", created_by=self.pm["id"],
                           created_at=utc(d, 12))
            self.actas.append({"id": mid, "dia": d, "resumen": resumen, "acuerdos": acuerdos, "areas": areas})
            for k, texto in enumerate(("Revisar la tabla de PENDIENTE con el cliente", "Preparar la UAT del siguiente módulo")):
                self.add("ai_meeting_actions", meeting_id=mid, description=texto, assignee_name=self.pm["nombre"] if k == 0 else self.arq["nombre"],
                         assignee_id=self.pm["id"] if k == 0 else self.arq["id"], due_date=utc(d + timedelta(days=14)),
                         is_created=False, created_at=utc(d, 12))

    # ── wiki ─────────────────────────────────────────────────────────────────
    def wiki(self) -> None:
        self.espacio = self.add("wiki_spaces", project_id=self.pid, name=f"{CODIGO} · {NOMBRE}", slug="proy-prj-cflow",
                                is_active=True, description=f"Documentación del proyecto {NOMBRE} para {CLIENTE}.",
                                is_public=False, created_by=self.arq["id"], created_at=utc(self.inicio))
        cuenta = Counter(c["area"] for c in self.commits)
        arquitectura = self._pagina("Arquitectura", [
            ("Visión", "Monolito modular FastAPI + React, multitenant con RLS, auditoría HMAC y IA agnóstica."),
            ("Módulos", [f"{self.areas.get(a, a)}: {n} cambios" for a, n in cuenta.most_common()]),
            ("Esquema", f"{len(self.datos['migraciones'])} migraciones numeradas; una sola cabeza de Alembic.")], 0)
        raiz_dec = self._pagina("Decisiones", [("Índice", "Decisiones del cliente y especificaciones aprobadas.")], 1)
        for n, d in enumerate(self.datos["decisiones"]):
            self._pagina(f"Decisión {d['n']}: {d['titulo']}", [("Resumen", d["resumen"] or d["titulo"])], n, raiz_dec)
        raiz_man = self._pagina("Manuales", [("Índice", "Manual de uso por módulo.")], 2)
        for n, (area, veces) in enumerate(cuenta.most_common(6)):
            ejemplos = [c["asunto"] for c in self.commits if c["area"] == area][-3:]
            self._pagina(f"Manual · {self.areas.get(area, area)}", [("Qué hace", f"{veces} cambios entregados."),
                                                                     ("Novedades recientes", ejemplos)], n, raiz_man)
        raiz_run = self._pagina("Runbooks", [("Índice", "Procedimientos de operación.")], 3)
        for n, (titulo, pasos) in enumerate(RUNBOOKS):
            self._pagina(f"Runbook · {titulo}", [("Procedimiento", pasos), ("Verificación", "Salud de la API en verde.")],
                         n, raiz_run)
        self.arquitectura = arquitectura
        self.lote.volcar(self.r, ["wiki_spaces", "wiki_pages", "wiki_versions"])

    def _pagina(self, titulo: str, secciones: list, orden: int, padre: str | None = None) -> str:
        bloques = _bloques(secciones)
        contenido = json.dumps(bloques, ensure_ascii=False)
        texto = " ".join(b["content"] for b in bloques)
        slug = "".join(ch if ch.isalnum() else "-" for ch in titulo.lower())[:180] + f"-{orden}"
        pid = self.add("wiki_pages", space_id=self.espacio, parent_id=padre, title=titulo[:250], slug=slug, is_active=True,
                       content=contenido, content_text=texto, visibility="team", is_published=True, sort_order=orden,
                       created_by=self.arq["id"], updated_by=self.arq["id"], created_at=utc(self.inicio + timedelta(days=orden)),
                       updated_at=utc(self.hoy))
        self.add("wiki_versions", page_id=pid, version_num=1, title=titulo[:250], content=contenido, content_text=texto,
                 change_note="Versión inicial", created_by=self.arq["id"], created_at=utc(self.inicio + timedelta(days=orden)))
        return pid

    # ── documentos (ficheros pequeños en el almacén) ─────────────────────────
    def documentos(self) -> None:
        # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
        from app.services.documentos.carpetas import carpeta_de_ficha
        self.tipos = self._tipos_doc(TIPOS_DOC)
        self.carpeta = carpeta_de_ficha(self.db, self.ctx.org_id, "project", self.pid).id
        self.subidos, self.sin_fichero = 0, 0
        self.docs_aprobar: list[tuple] = []
        self._doc("proyecto_acta_constitucion", f"Acta de constitución {CODIGO}", self.inicio, [
            ("Objetivo", f"Construir {NOMBRE} para {CLIENTE}."), ("Equipo", [f"{p['puesto']}: {p['nombre']}" for p in self.equipo_]),
            ("Fin previsto", f"{self.fin:%d/%m/%Y}")])
        self._doc("proyecto_plan", f"Plan de proyecto {CODIGO}", self.inicio + timedelta(days=3),
                  [("Fases", [f"{f['nombre']}: {f['ini']:%d/%m/%Y} – {f['fin']:%d/%m/%Y}" for f in self.fases_]),
                   ("Metodología", "Sprints semanales con demo y retrospectiva; UAT por módulo.")])
        self._informes()
        minutas = []
        for a in self.actas:
            doc = self._doc("proyecto_acta_reunion", f"Acta del comité de seguimiento {a['dia']:%d-%m-%Y}", a["dia"],
                            [("Resumen", a["resumen"]), ("Acuerdos", a["acuerdos"])])
            minutas.append({"d": doc, "m": a["id"]})
        for f in self.fases_:
            if f["estado"] == "completed":
                self._doc("proyecto_acta_aceptacion", f"Acta de aceptación · {f['nombre']}", f["fin"] + timedelta(days=3),
                          [("Entregable", f"Entregable · {f['nombre']}"), ("Firma", f"Usuaria clave: {self.firmante}")],
                          aprobar="approved")
        self.lote.volcar(self.r, ["documents", "document_versions", "documentos_enlaces"])
        if minutas:
            self.db.execute(text("UPDATE ai_meetings SET minutes_document_id = :d WHERE id = :m"), minutas)
        if not self.subidos:
            self.avisos.append(f"almacén de ficheros no disponible: {self.sin_fichero} documentos solo con metadatos")

    def _tipos_doc(self, tipos: dict) -> dict:
        ya = dict(self.db.execute(text("SELECT clave, id FROM documentos_tipos WHERE organization_id = :o"),
                                  {"o": self.ctx.org_id}).all())
        for orden, (clave, (es, en, zh, aprobar)) in enumerate(tipos.items()):
            if clave not in ya:
                ya[clave] = self.add("documentos_tipos", clave=clave, nombres={"es": es, "en": en, "zh": zh},
                                     clasificacion_minima="interno", requiere_aprobacion=aprobar, activo=True,
                                     orden=100 + orden, modulo="proyectos", created_at=utc(self.inicio))
        self.lote.volcar(self.r, ["documentos_tipos"])
        return ya

    def _informes(self) -> None:
        for mes in meses(self.inicio, self.hoy):
            d = min(fin_de_mes(mes), self.hoy)
            del_mes = [c for c in self.commits if _mes(c["dia"]) == _mes(mes)]
            cuenta = Counter(c["area"] for c in del_mes)
            self._doc("proyecto_informe_estado", f"Informe de estado {CODIGO} {mes:%Y-%m}", d, [
                ("Avance", f"{len(del_mes)} cambios y {sum(1 for c in del_mes if _es_arreglo(c))} correcciones."),
                ("Por módulo", [f"{self.areas.get(a, a)}: {n}" for a, n in cuenta.most_common(8)]),
                ("Coste de IA del mes", f"{self.uso_usd.get(_mes(mes), 0):.2f} USD en consumo por uso")])

    def _doc(self, clave: str, titulo: str, cuando: date, secciones: list, aprobar: str | None = None) -> str:
        cuando = min(cuando, self.hoy)
        autor = self.pm["id"]
        did = self.add("documents", title=titulo, description=f"{titulo} · {NOMBRE}", requires_approval=bool(aprobar),
                       approval_status=aprobar or "approved", approved_by=self.arq["id"] if aprobar else None,
                       approved_at=utc(cuando + timedelta(days=1)) if aprobar else None, is_archived=False,
                       created_by=autor, updated_by=autor, created_at=utc(cuando, 10), updated_at=utc(cuando, 10),
                       carpeta_id=self.carpeta, tipo_id=self.tipos[clave], metadatos={"proyecto": CODIGO},
                       clasificacion="interno", modulo="proyectos")
        contenido = _markdown(titulo, secciones).encode("utf-8")
        nombre = "".join(ch if ch.isalnum() else "_" for ch in titulo)[:120] + ".md"
        clave_fichero, tam = self._subir(contenido, nombre, did)
        self.add("document_versions", document_id=did, version_num=1, file_key=clave_fichero, file_name=nombre,
                 file_size=tam, file_mime_type="text/markdown", almacen="documentos", change_note="Versión inicial",
                 created_by=autor, created_at=utc(cuando, 10), estado="vigente", vigente_desde=utc(cuando, 10),
                 huella=hashlib.sha256(contenido).hexdigest())
        self.add("documentos_enlaces", documento_id=did, entidad="project", entidad_id=self.pid, created_by=autor,
                 created_at=utc(cuando, 10))
        if aprobar:
            self.docs_aprobar.append((did, titulo, cuando))
        return did

    def _subir(self, contenido: bytes, nombre: str, did: str) -> tuple[str, int]:
        # import tardío: los tests sustituyen `file_storage`
        from app.services.s3_service import clave_de_documento, file_storage
        try:
            if file_storage.is_available():
                clave, tam = file_storage.upload_file(contenido, nombre, did, 1, "text/markdown",
                                                      organization_id=self.ctx.org_id)
                self.subidos += 1
                return clave, tam
        except Exception as exc:  # el almacén puede no estar: queda el documento con sus metadatos
            logger.debug("siembra p80_proyecto_contecflow: excepción tolerada", exc_info=True)
            self.avisos.append(f"subida de {nombre} falló ({type(exc).__name__})")
        self.sin_fichero += 1
        return clave_de_documento(nombre, did, 1, self.ctx.org_id), len(contenido)

    # ── FDE: asignación, despliegues y valor ─────────────────────────────────
    def fde(self) -> None:
        fde, devops = self.por_perfil["fde"][0], self.por_perfil["devops"][0]
        desde = max(self.inicio, date(2026, 9, 1))
        self.add("fde_asignaciones", user_id=fde["id"], client_id=self.cid, papel="lider", desde=desde)
        self.add("fde_asignaciones", user_id=devops["id"], client_id=self.cid, papel="apoyo", desde=self.inicio)
        semanas: dict[date, dict] = {}
        for c in self.commits:
            semanas[_lunes(c["dia"])] = c
        version = None
        for entorno, git_env, cada in (("dev", "development", 1), ("pre", "staging", 1), ("pro", "production", 4)):
            for n, c in enumerate(semanas[k] for k in sorted(semanas)):
                if n % cada:
                    continue
                version = f"{c['dia']:%y.%m}.{n + 1}"
                fallo = entorno == "pro" and n in (8, 24)
                self.add("git_deployments", project_id=self.pid, task_id=c["tarea"]["id"], provider="github",
                         repo_full_name=REPO, environment=git_env, deploy_url=f"https://{entorno}.atalaya-sp.example.com",
                         status="failure" if fallo else "success", sha=c["hash"], deployed_at=utc(c["dia"], 21),
                         created_at=utc(c["dia"], 21), updated_at=utc(c["dia"], 21))
            self.add("cliente_despliegues", client_id=self.cid, codigo=f"DSP-CFLOW-{entorno.upper()}",
                     nombre=f"{CLIENTE} · {entorno.upper()}", entorno=entorno, alojamiento="nube_cliente",
                     region="eu-south-2", version=version, url=f"https://{entorno}.atalaya-sp.example.com", estado="activo",
                     responsable_user_id=fde["id"] if entorno == "pro" else devops["id"],
                     configuracion={"zona_horaria": "Europe/Madrid", "replicas": 3 if entorno == "pro" else 1},
                     credenciales_ref=f"pam://cofre-clientes/atalaya/{entorno}", repositorio=REPO, entorno_git=git_env,
                     runbook="# Runbook\n\n1. Comprobar salud.\n2. Desplegar la imagen etiquetada.\n3. Pruebas de humo.",
                     is_active=True, created_at=utc(self.inicio))
        self._valor(fde)
        self.lote.volcar(self.r, ["fde_asignaciones", "git_deployments", "cliente_despliegues", "valor_resultados",
                                  "valor_mediciones"])

    def _valor(self, fde: dict) -> None:
        inicio = max(self.inicio, date(2026, 6, 1))
        lista = list(meses(inicio, self.hoy))
        for n, (indicador, unidad, partida, objetivo, ahorro) in enumerate(INDICADORES, start=1):
            rid = self.add("valor_resultados", codigo=f"VAL-CFLOW-{n}", client_id=self.cid, project_id=self.pid,
                           indicador=indicador, unidad=unidad, valor_partida=partida, objetivo=objetivo,
                           fecha_comprometida=self.fin, estado="en_curso", responsable_contacto_id=self.contactos[0][0],
                           ahorro_anual=float(ahorro), publicado_en_portal=True, created_by_user_id=fde["id"],
                           created_at=utc(inicio))
            for k, mes in enumerate(lista):
                avance = (k + 1) / (len(lista) + 2)
                self.add("valor_mediciones", resultado_id=rid, fecha=min(fin_de_mes(mes), self.hoy),
                         valor=round(partida + (objetivo - partida) * avance, 2), fuente="bi",
                         registrada_por_user_id=fde["id"], created_at=utc(min(fin_de_mes(mes), self.hoy), 18))

    # ── aprobaciones (flujos de p50) ─────────────────────────────────────────
    def aprobaciones(self) -> None:
        b = _Bandeja(self.db, self.ctx, self.lote, plantilla(self.db, self.ctx))
        if not _cargar_flujos(self.db, self.ctx, b):
            self.avisos.append("sin flujos de aprobación (p50 no sembrado): presupuesto, cambios y actas sin solicitud")
            return
        pm = self.pm["id"]
        if "budget" in b.flujo:
            b.solicitud("budget", self.presupuesto_.id, f"Presupuesto {CODIGO} · {float(self.presupuesto_.total_amount):,.0f} €",
                        pm, self.inicio - timedelta(days=10), "approved", {"proyecto": CODIGO}, pm=pm)
        estados = {"implemented": "approved", "approved": "approved", "submitted": "pending"}
        for cid, f, estado, pedido in self.cambios_ if "change_request" in b.flujo else []:
            b.solicitud("change_request", cid, f"Cambio {CODIGO} · {f['titulo'][:80]}", pm, pedido, estados[estado],
                        {"proyecto": CODIGO}, pm=pm)
        for did, titulo, cuando in self.docs_aprobar if "document" in b.flujo else []:
            b.solicitud("document", did, f"Revisión de documento · {titulo}", pm, cuando, "approved", {"proyecto": CODIGO}, pm=pm)
        self.lote.volcar(self.r, ["approval_requests", "approval_request_steps", "approval_decisions"])
