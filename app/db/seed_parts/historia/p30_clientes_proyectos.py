"""Historia · clientes y proyectos: 10 años de cartera comercial y ejecución.

Clientes externos (que se captan, crecen y algunos se pierden) e internos (departamentos,
unidades de negocio y las empresas del grupo con intercompañía), contactos y usuarios del
portal, oportunidades con su actividad (ganadas, perdidas, canceladas y las abiertas de
hoy), y ~170 proyectos que nacen de las ganadas o son internos: fases, hitos, equipo,
tareas con dependencias, épicas, sprints bisemanales con retrospectiva y backlog,
entregables, UAT (sesiones, casos, incidencias y firmas), riesgos, cambios, contratos,
lecciones aprendidas y plantillas. Estados coherentes con las fechas: lo pasado está
cerrado o cancelado, lo de hoy en curso (o parado) y lo futuro en planificación.

ORDEN 20: va antes que `p20_personas` (ORDEN 30), que imputa horas a estos proyectos.
"""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select

from app.db.seed_parts.historia._util_b import Lote, M, Recuento, ipc, js, plantilla, utc

ORDEN = 20

#: Tipo → (semanas mín., semanas máx., facturación, ágil, departamentos que aportan gente).
TIPOS = {
    "development": (12, 52, "fixed_price", True, ["Backend", "Frontend", "Calidad y QA", "Diseno UX", "Infraestructura"]),
    "consulting": (6, 30, "time_material", False, ["Consultoría de Procesos", "Gestion", "IA / Data"]),
    "maintenance": (52, 156, "recurring_retainer", True, ["Backend", "Frontend", "Soporte y Service Desk"]),
    "rd": (20, 60, "time_material", True, ["IA / Data", "Backend", "Ciberseguridad"]),
    "internal": (8, 40, "time_material", False, ["Infraestructura", "Ciberseguridad", "PMO", "RRHH", "Finanzas"]),
}
PESOS_TIPO = {"development": 34, "consulting": 26, "maintenance": 16, "rd": 8, "internal": 16}
FASES = {
    "development": ["Análisis y diseño", "Construcción", "Pruebas y UAT", "Puesta en producción"],
    "consulting": ["Diagnóstico", "Diseño de la solución", "Acompañamiento", "Cierre y traspaso"],
    "maintenance": ["Arranque del servicio", "Servicio recurrente", "Mejora continua"],
    "rd": ["Estado del arte", "Prototipo", "Piloto", "Conclusiones"],
    "internal": ["Planificación", "Ejecución", "Despliegue interno"],
}
TAREAS = ["Toma de requisitos", "Diseño técnico", "Modelo de datos", "API de {x}", "Pantalla de {x}",
          "Integración con {x}", "Migración de {x}", "Pruebas de {x}", "Automatización de {x}",
          "Documentación de {x}", "Formación de {x}", "Revisión de seguridad de {x}", "Informe de {x}",
          "Corrección de incidencias de {x}", "Optimización de {x}", "Despliegue de {x}"]
OBJETOS = ["facturación", "clientes", "pedidos", "inventario", "nóminas", "portal web", "app móvil", "almacén",
           "CRM", "ERP", "reporting", "pagos", "autenticación", "notificaciones", "catálogo", "logística",
           "contabilidad", "cuadro de mando", "firma electrónica", "trazabilidad"]
INDUSTRIAS = ["Banca", "Seguros", "Retail", "Energía", "Salud", "Logística", "Industria", "Telecom",
              "Administración pública", "Educación", "Turismo", "Alimentación"]
MOTIVOS_PERDIDA = ["Precio por encima de la competencia", "El cliente pospuso la inversión",
                   "Elegido un proveedor con presencia local", "Alcance no encajaba con nuestra oferta",
                   "Sin presupuesto aprobado", "Decisión interna del cliente (in-house)"]
RIESGOS = [("Rotación de personas clave", "recursos"), ("Retraso en la entrega de datos del cliente", "cliente"),
           ("Dependencia de un proveedor externo", "proveedor"), ("Cambios de alcance no controlados", "alcance"),
           ("Rendimiento insuficiente en producción", "técnico"), ("Retraso en la aprobación de entregables", "cliente"),
           ("Integración con sistemas heredados", "técnico"), ("Desviación del presupuesto", "financiero"),
           ("Normativa nueva durante el proyecto", "legal"), ("Disponibilidad del entorno de pruebas", "técnico")]
#: (título, categoría, tipo): categorías de `LESSONS_CATEGORIES` y tipos de `lecciones.TIPOS` (lo que acepta el servicio).
LECCIONES = [("Validar los datos de origen antes de migrar", "calidad", "repetir"),
             ("Fijar por escrito el criterio de aceptación de cada entregable", "alcance", "repetir"),
             ("Reservar capacidad para incidencias tras la puesta en producción", "planificacion", "repetir"),
             ("Involucrar al usuario final desde el primer sprint", "cliente", "repetir"),
             ("Automatizar las pruebas de regresión antes de la UAT", "calidad", "repetir"),
             ("Desplegar sin ventana pactada con el cliente", "operacion", "evitar"),
             ("Dejar el plan de capacidad sin revisar con RRHH durante el trimestre", "equipo", "evitar")]


def sembrar(db, ctx) -> dict[str, int]:
    Project = M("projects")
    if db.execute(select(Project.id).where(Project.organization_id == ctx.org_id,
                                           Project.code.like("PRJ-____-%")).limit(1)).first():
        return {}
    r, lote = Recuento(db, ctx), Lote()
    personas = plantilla(db, ctx)
    g = _Generador(db, ctx, lote, personas)
    g.plantillas()
    g.clientes()
    g.oportunidades_y_proyectos()
    lote.volcar(r, ["project_templates", "template_phases", "template_tasks", "template_risks", "clients",
                    "client_contacts", "client_users", "projects", "client_user_projects", "opportunities",
                    "opportunity_activities", "contracts", "project_phases", "project_milestones",
                    "project_members", "tasks", "task_dependencies", "epics", "epic_tasks", "epic_dependencies",
                    "sprints", "sprint_tasks", "sprint_retro_notes", "deliverables", "uat_sessions",
                    "uat_test_cases", "uat_issues", "uat_cases", "risks", "change_requests", "lecciones"])
    ctx.registrar("proyectos", g.proyectos_ids)
    ctx.registrar("clientes", g.clientes_ids)
    ctx.registrar("sprints", g.sprints_ids)
    return r.filas


class _Generador:
    def __init__(self, db, ctx, lote: Lote, personas):
        self.db, self.ctx, self.lote, self.rng = db, ctx, lote, ctx.rng
        self.personas = personas
        self.ref = ctx.hoy
        self.proyectos_ids: list[str] = []
        self.clientes_ids: list[str] = []
        self.sprints_ids: list[str] = []
        self.clientes_ext: list[dict] = []
        self.clientes_int: list[dict] = []
        self.n_tarea = 0
        self.portal: dict[str, list[str]] = {}
        self.portal_proyectos: set = set()

    # ── utilidades ───────────────────────────────────────────────────────────
    def gente(self, d: date, deps=None, roles=None) -> list:
        return [p for p in self.personas if p.activa_en(d) and (not deps or p.departamento in deps)
                and (not roles or p.rol in roles)]

    def uno(self, d: date, deps=None, roles=None):
        candidatos = self.gente(d, deps, roles) or self.gente(d) or self.personas
        return self.ctx.elegir(candidatos)

    def entre(self, a: date, b: date) -> date:
        return self.ctx.fecha(a, max(a, b))

    # ── plantillas de proyecto ───────────────────────────────────────────────
    def plantillas(self) -> None:
        add, rng = self.lote.add, self.rng
        for tipo, fases in FASES.items():
            for variante in ("estándar", "acelerada"):
                semanas = (TIPOS[tipo][0] + TIPOS[tipo][1]) // (2 if variante == "estándar" else 3)
                t = add("project_templates", name=f"{_nombre_tipo(tipo)} · {variante}", project_type=tipo,
                        description=f"Plantilla {variante} para proyectos de {_nombre_tipo(tipo).lower()}",
                        estimated_weeks=semanas, estimated_hours=float(semanas * 60), is_active=True,
                        created_at=utc(self.ctx.inicio))
                for i, fase in enumerate(fases):
                    f = add("template_phases", template_id=t, name=fase, order=i, estimated_weeks=max(1, semanas // len(fases)),
                            estimated_hours=float(semanas * 60 // len(fases)))
                    for j in range(rng.randint(3, 6)):
                        add("template_tasks", phase_id=f, title=_tarea(rng), estimated_hours=float(rng.choice((8, 16, 24, 40))),
                            order=j, role_name=rng.choice(("Desarrollo", "Análisis", "QA", "Gestión")),
                            duration_days=rng.randint(2, 10))
                for titulo, cat in rng.sample(RIESGOS, 3):
                    add("template_risks", template_id=t, title=titulo, category=cat, probability="medium",
                        impact="moderate", mitigation_plan="Seguimiento semanal en el comité de proyecto")

    # ── clientes ─────────────────────────────────────────────────────────────
    def clientes(self) -> None:
        ctx = self.ctx
        usados = {n for (n,) in self.db.execute(select(M("clients").name).where(M("clients").organization_id == ctx.org_id))}
        for _ in range(125):
            nombre = ctx.nombre_empresa()
            if nombre in usados:
                continue
            usados.add(nombre)
            self._cliente_externo(nombre, ctx.fecha(ctx.inicio, ctx.hoy - timedelta(days=60)))
        self._clientes_internos()

    def _cliente_externo(self, nombre: str, alta: date) -> None:
        ctx, rng = self.ctx, self.rng
        gestor = self.uno(alta, ["Ventas"])
        pais = rng.choices(["ES", "PT", "MX", "GB", "FR"], weights=[70, 8, 10, 6, 6])[0]
        cid = self.lote.add(
            "clients", name=nombre, short_name=nombre.split()[0][:20], tax_id=f"{pais}B{rng.randint(10000000, 99999999)}",
            industry=rng.choice(INDUSTRIAS), status="prospect", email=f"info@{ctx.usuario_de(nombre)}.example.com",
            phone=f"+34 9{rng.randint(10000000, 99999999)}", website=f"https://www.{ctx.usuario_de(nombre)}.example.com",
            city=rng.choice(["Madrid", "Barcelona", "Valencia", "Sevilla", "Bilbao", "Zaragoza", "Lisboa", "Málaga"]),
            country=pais, account_manager_id=gestor.id, payment_terms=rng.choice(["30 días", "45 días", "60 días"]),
            credit_limit=float(rng.choice((20000, 50000, 100000, 250000))), currency="EUR", kind="externo",
            is_active=True, created_at=utc(alta), timezone="Europe/Madrid")
        info = {"id": cid, "nombre": nombre, "alta": alta, "fila": self.lote.tablas["clients"][-1], "proyectos": 0}
        self.clientes_ext.append(info)
        self.clientes_ids.append(cid)
        for k in range(rng.randint(2, 5)):
            persona = ctx.nombre_persona()
            self.lote.add("client_contacts", client_id=cid, full_name=persona,
                          email=f"{ctx.usuario_de(persona)}@{ctx.usuario_de(nombre)}.example.com",
                          phone=f"+34 6{rng.randint(10000000, 99999999)}",
                          job_title=rng.choice(["Director/a de sistemas", "Responsable de compras", "CFO",
                                                "Product owner", "Jefe/a de proyecto", "Responsable de calidad"]),
                          role=["primary", "billing", "technical", "executive", "support"][k % 5], is_primary=k == 0,
                          is_active=True, created_at=utc(alta))

    def _clientes_internos(self) -> None:
        ctx = self.ctx
        deps = {n: i for n, i in self.db.execute(select(M("departments").name, M("departments").id)
                                                 .where(M("departments").organization_id == ctx.org_id))}
        tarifa = (ctx.obtener("tablas_de_tarifas") or [None, None])[-1]
        internos = [("Dirección de RRHH", "departamento", "RRHH", "showback"),
                    ("Dirección Financiera", "departamento", "Finanzas", "chargeback"),
                    ("Unidad de negocio Cloud", "unidad_negocio", "Infraestructura", "chargeback"),
                    ("Unidad de negocio Datos e IA", "unidad_negocio", "IA / Data", "chargeback"),
                    ("Marketing corporativo", "centro_coste", "Marketing", "showback")]
        for nombre, tipo, dep, modo in internos:
            self._interno(nombre, tipo, deps.get(dep), modo, None, tarifa)
        for org in ctx.obtener("empresas_del_grupo"):
            nombre = self.db.execute(select(M("organizations").name).where(M("organizations").id == org)).scalar()
            self._interno(nombre, "filial", None, "intercompania", org, tarifa)

    def _interno(self, nombre, tipo, dep_id, modo, org, tarifa) -> None:
        cid = self.lote.add("clients", name=nombre, short_name=nombre[:20], status="active", kind="interno",
                            internal_type=tipo, department_id=dep_id, group_organization_id=org, finance_mode=modo,
                            cost_method="tarifa_interna", internal_rate_table_id=tarifa,
                            transfer_markup_pct=8.0 if modo == "intercompania" else 0.0, currency="EUR",
                            erp_account=f"4300{self.rng.randint(1000, 9999)}", is_active=True,
                            created_at=utc(self.ctx.inicio))
        self.clientes_int.append({"id": cid, "nombre": nombre, "alta": self.ctx.inicio, "proyectos": 0,
                                  "fila": self.lote.tablas["clients"][-1]})
        self.clientes_ids.append(cid)

    # ── oportunidades y proyectos ────────────────────────────────────────────
    def oportunidades_y_proyectos(self) -> None:
        ctx = self.ctx
        anios = range(ctx.inicio.year, ctx.hoy.year + 1)
        for anio in anios:
            plantilla_activa = len(self.gente(date(anio, 6, 30)))
            n = max(8, plantilla_activa // 6)
            for _ in range(n * 3):
                self._oportunidad(anio)
            for _ in range(max(1, n // 6)):
                self._proyecto_interno(anio)
        self._estado_de_clientes()

    def _oportunidad(self, anio: int) -> None:
        ctx, rng = self.ctx, self.rng
        desde = max(date(anio, 1, 1), ctx.inicio)
        hasta = min(date(anio, 12, 31), ctx.hoy - timedelta(days=5))
        if desde >= hasta:
            return
        creada = ctx.fecha(desde, hasta)
        candidatos = [c for c in self.clientes_ext if c["alta"] <= creada] or self.clientes_ext[:5]
        cliente = rng.choices(candidatos, weights=[1 + 3 * c["proyectos"] for c in candidatos])[0]
        tipo = rng.choices(list(PESOS_TIPO)[:4], weights=list(PESOS_TIPO.values())[:4])[0]
        cierre = creada + timedelta(days=rng.randint(20, 120))
        abierta = cierre > ctx.hoy
        etapa = rng.choice(["lead", "qualification", "proposal", "negotiation"]) if abierta else \
            rng.choices(["won", "lost", "cancelled"], weights=[45, 44, 11])[0]
        horas = float(rng.choice((200, 400, 600, 900, 1400, 2200, 3500)))
        tarifa = round(rng.uniform(52, 72) * ipc(creada.year, ctx.inicio.year), 2)
        dueno = self.uno(creada, ["Ventas"])
        codigo = f"OPP-{creada.year}-{ctx.siguiente('opp' + str(creada.year)):04d}"
        oid = self.lote.add(
            "opportunities", code=codigo, name=f"{_nombre_tipo(tipo)} de {rng.choice(OBJETOS)} para {cliente['nombre']}",
            client_name=cliente["nombre"], client_id=cliente["id"], stage=etapa,
            probability={"lead": 10, "qualification": 25, "proposal": 50, "negotiation": 75, "won": 100}.get(etapa, 0.0),
            expected_revenue=round(horas * tarifa, 2), expected_margin_pct=round(rng.uniform(15, 38), 1),
            expected_hours=horas, expected_close_date=cierre, expected_start_date=cierre + timedelta(days=14),
            expected_duration_weeks=rng.randint(TIPOS[tipo][0], TIPOS[tipo][1]), owner_id=dueno.id,
            hourly_rate=tarifa, contract_type=TIPOS[tipo][2] if tipo != "maintenance" else "retainer",
            lost_reason=rng.choice(MOTIVOS_PERDIDA) if etapa == "lost" else None, is_active=True,
            proposal_generated_at=utc(creada + timedelta(days=10)) if etapa != "lead" else None,
            proposal_sent_at=utc(creada + timedelta(days=12)) if etapa not in ("lead", "qualification") else None,
            created_at=utc(creada), updated_at=utc(min(cierre, ctx.hoy)))
        fila = self.lote.tablas["opportunities"][-1]
        self._actividades(oid, creada, min(cierre, ctx.hoy), dueno.id, etapa)
        if etapa == "won":
            fila["project_id"] = self._proyecto(tipo, cliente, cierre + timedelta(days=rng.randint(7, 30)), horas,
                                                tarifa, dueno)

    def _actividades(self, oid: str, desde: date, hasta: date, autor: str, etapa: str) -> None:
        rng = self.rng
        textos = {"call": "Llamada de seguimiento con el cliente", "meeting": "Reunión de presentación de la propuesta",
                  "email": "Envío de la propuesta revisada", "note": "Ajuste del alcance tras la reunión"}
        for _ in range(rng.randint(2, 7)):
            tipo = rng.choice(list(textos))
            self.lote.add("opportunity_activities", opportunity_id=oid, user_id=autor, type=tipo, content=textos[tipo],
                          created_at=utc(self.entre(desde, hasta), rng.randint(8, 18)))
        if etapa in ("won", "lost", "cancelled"):
            self.lote.add("opportunity_activities", opportunity_id=oid, user_id=autor, type="stage_change",
                          content=f"Etapa: {etapa}", created_at=utc(hasta, 17))

    def _proyecto_interno(self, anio: int) -> None:
        desde = max(date(anio, 1, 1), self.ctx.inicio)
        if desde > self.ctx.hoy + timedelta(days=60):
            return
        cliente = self.rng.choice(self.clientes_int)
        responsable = self.uno(desde, ["PMO", "Gestion", "Infraestructura"])
        self._proyecto("internal", cliente, self.entre(desde, min(date(anio, 12, 31), self.ctx.hoy + timedelta(days=45))),
                       float(self.rng.choice((300, 600, 900))), 0.0, responsable)

    def _proyecto(self, tipo: str, cliente: dict, inicio: date, horas: float, tarifa: float, comercial) -> str:
        ctx, rng = self.ctx, self.rng
        semanas = rng.randint(TIPOS[tipo][0], TIPOS[tipo][1])
        fin_plan = inicio + timedelta(weeks=semanas)
        estado, fin_real = _estado_proyecto(rng, inicio, fin_plan, ctx.hoy)
        pm = self.uno(inicio, None, ["pm"])
        codigo = f"PRJ-{inicio.year}-{ctx.siguiente('prj' + str(inicio.year)):03d}"
        facturacion = TIPOS[tipo][2]
        importe = round(horas * tarifa, 2) if tarifa else None
        pid = self.lote.add(
            "projects", code=codigo, name=f"{_nombre_tipo(tipo)} {rng.choice(OBJETOS)} · {cliente['nombre'][:60]}",
            description=f"Proyecto de {_nombre_tipo(tipo).lower()} para {cliente['nombre']}", project_type=tipo,
            status=estado, risk_level=rng.choices(["low", "medium", "high", "critical"], weights=[45, 35, 15, 5])[0],
            client_name=cliente["nombre"], client_id=cliente["id"], department=pm.departamento,
            is_billable=tipo != "internal", billing_rate=tarifa or None, contract_amount=importe,
            billing_type=facturacion, retainer_amount=round(importe / max(1, semanas / 4.3), 2)
            if facturacion == "recurring_retainer" and importe else None,
            retainer_day=1 if facturacion == "recurring_retainer" else None, budget_hours=horas,
            budget_amount=importe or round(horas * 45, 2), currency="EUR", start_date=inicio,
            end_date_planned=fin_plan, end_date_real=fin_real, pm_id=pm.id, is_active=True,
            tags=",".join(rng.sample(["estratégico", "renovación", "nuevo cliente", "fondos UE", "cloud", "datos"], 2)),
            created_at=utc(inicio - timedelta(days=7)), updated_at=utc(min(fin_real or ctx.hoy, ctx.hoy)),
            created_by=comercial.id, version=1)
        cliente["proyectos"] += 1
        self.proyectos_ids.append(pid)
        p = {"id": pid, "codigo": codigo, "tipo": tipo, "inicio": inicio, "fin": fin_real or fin_plan,
             "fin_plan": fin_plan, "estado": estado, "pm": pm, "cliente": cliente, "horas": horas,
             "importe": importe, "tarifa": tarifa, "agil": TIPOS[tipo][3] and rng.random() < 0.75}
        _Proyecto(self, p).generar()
        return pid

    def _estado_de_clientes(self) -> None:
        hoy = self.ctx.hoy
        for c in self.clientes_ext:
            if c["proyectos"] == 0:
                c["fila"]["status"] = "prospect" if (hoy - c["alta"]).days < 720 else "inactive"
            elif self.rng.random() < 0.12:
                c["fila"]["status"] = "churned"
            else:
                c["fila"]["status"] = "active"


def _nombre_tipo(tipo: str) -> str:
    return {"development": "Desarrollo", "consulting": "Consultoría", "maintenance": "Mantenimiento",
            "rd": "I+D", "internal": "Proyecto interno"}[tipo]


def _tarea(rng) -> str:
    return rng.choice(TAREAS).format(x=rng.choice(OBJETOS))


def _estado_proyecto(rng, inicio: date, fin_plan: date, hoy: date):
    """(estado, fin real) según dónde cae hoy respecto a las fechas del proyecto."""
    if inicio > hoy:
        return "planning", None
    if fin_plan < hoy:
        suerte = rng.random()
        if suerte < 0.06:
            return "cancelled", inicio + (fin_plan - inicio) * rng.uniform(0.2, 0.7)
        fin = fin_plan + timedelta(days=rng.choice((0, 0, 0, 7, 14, 30, 60)))
        if fin >= hoy:
            return "active", None
        return ("closed" if (hoy - fin).days > 365 else "completed"), fin
    return rng.choices(["active", "on_hold", "paused"], weights=[86, 8, 6])[0], None


class _Proyecto:
    """Fases, equipo, tareas, sprints, entregables, UAT, riesgos, cambios y contrato de un proyecto."""

    def __init__(self, g: _Generador, p: dict):
        self.g, self.p, self.add, self.rng = g, p, g.lote.add, g.rng
        self.hoy = g.ctx.hoy
        self.miembros: list = []
        self.tareas: list[dict] = []
        self.fases: list[dict] = []

    def generar(self) -> None:
        self._equipo()
        self._fases_y_tareas()
        if self.p["agil"]:
            self._epicas()
            self._sprints()
        self._entregables_y_uat()
        self._riesgos_y_cambios()
        self._contrato()
        self._lecciones()

    def _equipo(self) -> None:
        p, g = self.p, self.g
        deps = TIPOS[p["tipo"]][4]
        gente = [x for x in g.gente(p["inicio"], deps) if x.id != p["pm"].id]
        self.miembros = [p["pm"]] + self.rng.sample(gente, min(len(gente), self.rng.randint(4, 10)))
        fin = min(p["fin"], self.hoy) if p["estado"] not in ("planning",) else p["fin"]
        roles = {"Calidad y QA": "qa", "Diseno UX": "designer", "Infraestructura": "devops",
                 "Consultoría de Procesos": "analyst", "IA / Data": "analyst"}
        for i, m in enumerate(self.miembros):
            self.add("project_members", project_id=p["id"], user_id=m.id, is_active=True,
                     role="lead" if i == 0 else roles.get(m.departamento, "developer"),
                     allocation_pct=self.rng.choice((20, 50, 50, 80, 100)) if i else 30,
                     start_date=max(p["inicio"], m.alta), end_date=min(fin, m.baja) if m.baja else
                     (fin if p["estado"] in ("completed", "closed", "cancelled") else None),
                     created_at=utc(p["inicio"]))

    def _fases_y_tareas(self) -> None:
        p = self.p
        nombres = FASES[p["tipo"]]
        dur = (p["fin"] - p["inicio"]) / len(nombres)
        for i, nombre in enumerate(nombres):
            ini = p["inicio"] + dur * i
            fin = p["inicio"] + dur * (i + 1)
            estado = _estado_fase(p["estado"], ini, fin, self.hoy)
            fid = self.add("project_phases", project_id=p["id"], name=nombre, order=i, is_active=True,
                           budget_hours=round(p["horas"] / len(nombres), 1), start_date=ini, end_date=fin,
                           status=estado, created_at=utc(p["inicio"]))
            fase = {"id": fid, "nombre": nombre, "ini": ini, "fin": fin, "estado": estado, "tareas": []}
            self.fases.append(fase)
            self._tareas_de_fase(fase)
            self._hito(fase, i, len(nombres))
        self._dependencias()

    def _tareas_de_fase(self, fase: dict) -> None:
        p, rng = self.p, self.rng
        for _ in range(rng.randint(5, 14)):
            ini = self.g.entre(fase["ini"], fase["fin"] - timedelta(days=3))
            fin = min(ini + timedelta(days=rng.randint(3, 15)), fase["fin"])
            estado = _estado_tarea(rng, p["estado"], ini, fin, self.hoy)
            quien = rng.choice(self.miembros)
            self.g.n_tarea += 1
            horas = float(rng.choice((4, 8, 12, 16, 24, 32, 40)))
            hecho = estado == "done"
            tid = self.add(
                "tasks", code=f"TSK-{p['codigo'][4:8]}{p['codigo'][9:]}-{len(self.tareas) + 1:03d}", project_id=p["id"],
                phase_id=fase["id"], title=_tarea(rng), description="Detalle y criterios en la ficha de la tarea",
                acceptance_criteria="Revisado por el responsable y sin incidencias abiertas", assignee_id=quien.id,
                reporter_id=p["pm"].id, status=estado, priority=rng.choices(["critical", "high", "medium", "low"],
                                                                            weights=[5, 25, 50, 20])[0],
                estimated_hours=horas, story_points=rng.choice((1, 2, 3, 5, 8, 13)) if p["agil"] else None,
                issue_type=rng.choices(["story", "task", "bug"], weights=[50, 35, 15])[0] if p["agil"] else "task",
                start_date=ini, due_date=fin, started_at=utc(ini, 9) if estado not in ("backlog", "todo") else None,
                completed_at=utc(fin, 17) if hecho else None,
                progress_pct=100.0 if hecho else (50.0 if estado in ("in_progress", "in_review") else 0.0),
                blocked_reason="A la espera de datos del cliente" if estado == "blocked" else None,
                is_active=True, created_at=utc(fase["ini"]), updated_at=utc(min(fin, self.hoy)),
                created_by=p["pm"].id, version=1)
            t = {"id": tid, "ini": ini, "fin": fin, "estado": estado, "puntos": self.g.lote.tablas["tasks"][-1]["story_points"]}
            fase["tareas"].append(t)
            self.tareas.append(t)

    def _hito(self, fase: dict, i: int, total: int) -> None:
        p = self.p
        hecho = fase["estado"] in ("completed", "closed")
        fijo = p["importe"] and p["tipo"] in ("development", "consulting")
        importe = round(p["importe"] / total, 2) if fijo else None
        fase["hito"] = self.add(
            "project_milestones", project_id=p["id"], name=f"Fin de {fase['nombre'].lower()}", is_active=True,
            due_date=fase["fin"], sort_order=i, is_go_live=i == total - 1, is_completed=hecho,
            completed_date=fase["fin"] if hecho else None, completed_by=p["pm"].id if hecho else None,
            approved_at=utc(fase["fin"] + timedelta(days=3)) if hecho else None,
            approved_by=p["pm"].id if hecho else None, billing_amount=importe,
            billing_pct=round(100 / total, 1) if fijo else None,
            billing_status=("billed" if hecho else "pending") if fijo else None, is_billed=bool(hecho and fijo),
            billed_at=fase["fin"] + timedelta(days=5) if hecho and fijo else None, created_at=utc(p["inicio"]))

    def _dependencias(self) -> None:
        anterior = None
        for fase in self.fases:
            cadena = fase["tareas"][:4]
            if anterior and cadena:
                self._dep(anterior, cadena[0])
            for a, b in zip(cadena, cadena[1:], strict=False):
                self._dep(a, b)
            anterior = cadena[-1] if cadena else anterior

    def _dep(self, a: dict, b: dict) -> None:
        self.add("task_dependencies", predecessor_id=a["id"], successor_id=b["id"], dependency_type="finish_to_start",
                 is_active=True, lag_days=0, link_type="blocks", created_by=self.p["pm"].id, created_at=utc(self.p["inicio"]))

    def _epicas(self) -> None:
        p, rng = self.p, self.rng
        epicas = []
        for i in range(rng.randint(3, 6)):
            estado = "done" if p["estado"] in ("completed", "closed") else rng.choice(["in_progress", "todo", "done"])
            e = self.add("epics", project_id=p["id"], title=f"Épica: {rng.choice(OBJETOS)}", is_active=True,
                         description="Agrupa las historias de una capacidad de negocio", status=estado,
                         color=rng.choice(["#2563eb", "#16a34a", "#f59e0b", "#db2777", "#7c3aed"]),
                         priority=rng.choice(["high", "medium", "low"]), start_date=p["inicio"].isoformat(),
                         end_date=p["fin"].isoformat(), sort_order=i, created_by=p["pm"].id, created_at=utc(p["inicio"]))
            epicas.append(e)
        for t in self.tareas:
            self.add("epic_tasks", epic_id=rng.choice(epicas), task_id=t["id"], is_active=True)
        for a, b in zip(epicas, epicas[1:2], strict=False):
            self.add("epic_dependencies", epic_id=b, depends_on_id=a, is_active=True)

    def _sprints(self) -> None:
        p = self.p
        ini, n = p["inicio"], 0
        limite = min(p["fin"], self.hoy + timedelta(days=28))
        pendientes = sorted(self.tareas, key=lambda t: t["fin"])
        while ini < limite and n < 80:
            n += 1
            fin = ini + timedelta(days=13)
            del_sprint = [t for t in pendientes if ini <= t["fin"] <= fin]
            self._sprint(n, ini, fin, del_sprint)
            ini = fin + timedelta(days=1)

    def _sprint(self, n: int, ini: date, fin: date, tareas: list[dict]) -> None:
        p, rng = self.p, self.rng
        estado = "completed" if fin < self.hoy else ("active" if ini <= self.hoy else "planning")
        if p["estado"] == "cancelled" and p["fin"] < ini:
            estado = "cancelled"
        plan = float(sum(t["puntos"] or 0 for t in tareas))
        hecho = float(sum(t["puntos"] or 0 for t in tareas if t["estado"] == "done"))
        sid = self.add("sprints", project_id=p["id"], number=n, name=f"Sprint {n}",
                       goal=f"Cerrar las historias de {rng.choice(OBJETOS)}", status=estado, start_date=ini,
                       end_date=fin, planned_points=plan, completed_points=hecho if estado == "completed" else 0.0,
                       velocity=hecho if estado == "completed" else None,
                       went_well="Buena coordinación con el cliente" if estado == "completed" else None,
                       to_improve="Refinar mejor las historias antes del sprint" if estado == "completed" else None,
                       created_by=p["pm"].id, created_at=utc(ini - timedelta(days=2)),
                       closed_at=utc(fin, 18) if estado == "completed" else None)
        self.g.sprints_ids.append(sid)
        for orden, t in enumerate(tareas):
            self.add("sprint_tasks", sprint_id=sid, task_id=t["id"], is_active=True, backlog_order=orden,
                     added_at=utc(ini, 10))
        if estado == "completed" and tareas:
            self.add("sprint_retro_notes", sprint_id=sid, project_id=p["id"], velocity_completed=hecho,
                     velocity_planned=plan, completion_rate_pct=round(100 * hecho / plan, 1) if plan else 0.0,
                     blocked_count=rng.randint(0, 2), added_mid_sprint=rng.randint(0, 3),
                     carryover_count=sum(1 for t in tareas if t["estado"] != "done"),
                     went_well_items=js(["Daily corta y útil", "Demo aceptada por el cliente"]),
                     improve_items=js(["Estimaciones de historias grandes"]),
                     action_items=js(["Partir historias de más de 8 puntos"]), is_active=True,
                     facilitated_by_id=p["pm"].id, created_at=utc(fin, 17))

    def _entregables_y_uat(self) -> None:
        p = self.p
        for i, fase in enumerate(self.fases):
            estado = _estado_entregable(fase["estado"], self.rng)
            d = self.add("deliverables", code=f"DEL-{p['codigo'][4:]}-{i + 1}", project_id=p["id"], phase_id=fase["id"],
                         name=f"Entregable · {fase['nombre']}", format=self.rng.choice(["Documento", "Software", "Informe"]),
                         status=estado, planned_date=fase["fin"],
                         delivered_date=fase["fin"] if estado in ("delivered", "accepted", "rejected") else None,
                         accepted_date=fase["fin"] + timedelta(days=5) if estado == "accepted" else None,
                         owner_id=p["pm"].id, delivered_by=p["pm"].id if estado != "planned" else None,
                         milestone_id=fase["hito"], billing_pct=round(100 / len(self.fases), 1), sort_order=i,
                         acceptance_criteria="Validado en UAT por el usuario clave", is_active=True,
                         rejection_reason="No cumple el criterio de rendimiento" if estado == "rejected" else None,
                         created_at=utc(p["inicio"]))
            if p["tipo"] in ("development", "rd", "maintenance") and fase["estado"] != "planning" and i >= 1:
                _Uat(self, d, fase).generar()
        self._casos_internos()

    def _casos_internos(self) -> None:
        rng = self.rng
        for t in rng.sample(self.tareas, min(len(self.tareas), rng.randint(3, 8))):
            estado = "passed" if t["estado"] == "done" else rng.choice(["pending", "failed", "blocked", "pending"])
            self.add("uat_cases", project_id=self.p["id"], task_id=t["id"], title="Caso de prueba de aceptación",
                     description="Verificar el flujo completo con datos reales anonimizados",
                     expected_result="El resultado coincide con lo especificado", status=estado,
                     priority=rng.choice(["high", "medium", "low"]), assigned_to_id=rng.choice(self.miembros).id,
                     executed_at=utc(t["fin"], 12) if estado != "pending" else None, is_active=True,
                     created_at=utc(t["ini"]))

    def _riesgos_y_cambios(self) -> None:
        p, rng = self.p, self.rng
        terminado = p["estado"] in ("completed", "closed", "cancelled")
        for k, (titulo, cat) in enumerate(rng.sample(RIESGOS, rng.randint(2, 5))):
            prob = rng.choice(["very_low", "low", "medium", "high", "very_high"])
            imp = rng.choice(["negligible", "minor", "moderate", "major", "critical"])
            estado = rng.choice(["closed", "closed", "materialized"]) if terminado else \
                rng.choice(["identified", "analyzing", "mitigating", "monitoring"])
            ident = self.g.entre(p["inicio"], min(p["fin"], self.hoy))
            self.add("risks", code=f"RSK-{p['codigo'][4:]}-{k + 1}", project_id=p["id"], title=titulo, category=cat,
                     probability=prob, impact=imp, risk_score=_puntuacion(prob, imp), status=estado, is_active=True,
                     mitigation_plan="Plan de mitigación revisado en el comité quincenal",
                     contingency_plan="Reasignar capacidad y renegociar hitos", response_type="mitigate",
                     owner_id=p["pm"].id, identified_by=rng.choice(self.miembros).id, identified_date=ident,
                     review_date=ident + timedelta(days=30), closed_date=p["fin"] if terminado else None,
                     cost_impact_min=float(rng.choice((0, 1000, 5000))), cost_impact_max=float(rng.choice((5000, 20000))),
                     schedule_impact_days=rng.randint(0, 20), created_at=utc(ident))
        for k in range(rng.randint(0, 3)):
            self._cambio(k, terminado)

    def _cambio(self, k: int, terminado: bool) -> None:
        p, rng = self.p, self.rng
        pedido = self.g.entre(p["inicio"], min(p["fin"], self.hoy))
        estado = rng.choice(["approved", "implemented", "rejected"]) if terminado else \
            rng.choice(["draft", "submitted", "under_review", "approved"])
        aprobado = estado in ("approved", "implemented")
        self.add("change_requests", code=f"CR-{p['codigo'][4:]}-{k + 1}", project_id=p["id"],
                 title=f"Ampliación: {rng.choice(OBJETOS)}", description="El cliente pide ampliar el alcance",
                 justification="Nueva necesidad de negocio detectada en la UAT", impact=rng.choice(["low", "medium", "high"]),
                 cost_impact=float(rng.choice((1500, 4000, 9000, 15000))), schedule_impact_days=rng.randint(0, 25),
                 status=estado, is_active=True, requested_by=p["pm"].id, reviewed_by=p["pm"].id,
                 approved_by=p["pm"].id if aprobado else None, submitted_at=pedido,
                 reviewed_at=pedido + timedelta(days=4) if estado != "draft" else None,
                 approved_at=pedido + timedelta(days=7) if aprobado else None,
                 implemented_at=pedido + timedelta(days=30) if estado == "implemented" else None,
                 created_at=utc(pedido))

    def _contrato(self) -> None:
        p = self.p
        if p["tipo"] == "internal":
            return
        tipo = {"fixed_price": "fixed_price", "time_material": "time_material",
                "recurring_retainer": "retainer"}[TIPOS[p["tipo"]][2]]
        estado = {"cancelled": "cancelled", "completed": "expired", "closed": "expired", "planning": "draft"}.get(
            p["estado"], "active")
        self.add("contracts", code=f"CNT-{p['codigo'][4:]}", name=f"Contrato {p['codigo']}", project_id=p["id"],
                 client_name=p["cliente"]["nombre"], client_id=p["cliente"]["id"], contract_type=tipo, status=estado,
                 is_active=True, total_amount=p["importe"], hourly_rate=p["tarifa"] or None, currency="EUR",
                 monthly_retainer=round((p["importe"] or 0) / max(1, (p["fin"] - p["inicio"]).days / 30), 2)
                 if tipo == "retainer" else None, start_date=p["inicio"], end_date=p["fin_plan"],
                 signed_date=p["inicio"] - timedelta(days=5), payment_terms="30 días fecha factura",
                 created_by=p["pm"].id, created_at=utc(p["inicio"] - timedelta(days=6)))

    def _lecciones(self) -> None:
        p, rng = self.p, self.rng
        if p["estado"] not in ("completed", "closed", "cancelled") or rng.random() < 0.45:
            return
        from app.services.lecciones import TIPOS, categorias
        validas = categorias(self.g.db, self.g.ctx.org_id)
        for titulo, cat, tipo in rng.sample(LECCIONES, rng.randint(1, 3)):
            cat = cat if cat in validas else (validas[0] if validas else cat)
            tipo = tipo if tipo in TIPOS else TIPOS[0]
            self.add("lecciones", codigo=f"LEC-{p['codigo'][4:]}-{self.g.ctx.siguiente('lec' + p['id']):02d}",
                     titulo=titulo, tipo=tipo, categoria=cat,
                     severidad=rng.choice(["baja", "media", "alta"]), que_paso=f"En {p['codigo']}: {titulo.lower()}.",
                     causa="Se detectó tarde en el proyecto", impacto="Retraso y retrabajo en la fase siguiente",
                     recomendacion=titulo, estado=rng.choice(["validada", "validada", "en_revision"]),
                     origen_tipo="project", origen_id=p["id"], origen_ref=p["codigo"], proyecto_id=p["id"],
                     cliente_id=p["cliente"]["id"], tipo_proyecto=p["tipo"], etiquetas=cat, autor_id=p["pm"].id,
                     created_at=utc(p["fin"] + timedelta(days=7)))


class _Uat:
    """Una sesión de aceptación con su guion de pruebas, incidencias y firmas."""

    def __init__(self, pr: _Proyecto, entregable: str, fase: dict):
        self.pr, self.entregable, self.fase, self.rng = pr, entregable, fase, pr.rng

    def generar(self) -> None:
        pr, rng, fase = self.pr, self.rng, self.fase
        p = pr.p
        terminada = fase["estado"] in ("completed", "closed")
        resultado = rng.choices(["passed", "conditional", "failed"], weights=[70, 20, 10])[0] if terminada else "in_progress"
        firmante = self._usuario_portal()
        firmada = terminada and resultado in ("passed", "conditional")
        sid = pr.add("uat_sessions", code=f"UAT-{p['codigo'][4:]}-{fase['nombre'][:3].upper()}", project_id=p["id"],
                     deliverable_id=self.entregable, title=f"UAT · {fase['nombre']}",
                     description="Pruebas de aceptación con los usuarios clave del cliente",
                     test_environment="Preproducción", status=resultado, available_from=fase["fin"] - timedelta(days=10),
                     deadline=fase["fin"], completed_at=utc(fase["fin"], 16) if terminada else None,
                     client_result=resultado if terminada else "pending",
                     client_notes="Aceptado con observaciones menores" if resultado == "conditional" else None,
                     client_signed_by=firmante if firmada else None,
                     client_signed_at=utc(fase["fin"], 17) if firmada else None,
                     internal_signed_by=p["pm"].id if firmada else None, created_at=utc(fase["fin"] - timedelta(days=12)))
        for orden in range(rng.randint(5, 12)):
            estado = "passed" if resultado == "passed" else rng.choice(["passed", "passed", "failed", "pending"])
            pr.add("uat_test_cases", session_id=sid, title=f"Caso {orden + 1}: {rng.choice(OBJETOS)}",
                   steps="1. Entrar\n2. Ejecutar el flujo\n3. Comprobar el resultado",
                   expected_result="Resultado según especificación", status=estado, order=orden,
                   actual_result="Correcto" if estado == "passed" else ("Error de validación" if estado == "failed" else None),
                   tested_at=utc(fase["fin"] - timedelta(days=3)) if estado != "pending" else None)
        if resultado in ("failed", "conditional", "in_progress"):
            for _ in range(rng.randint(1, 4)):
                pr.add("uat_issues", session_id=sid, title=f"Incidencia en {rng.choice(OBJETOS)}",
                       description="El resultado no coincide con lo esperado",
                       severity=rng.choice(["low", "medium", "high", "blocker"]),
                       status=rng.choice(["fixed", "fixed", "wontfix", "deferred"]) if terminada else "open",
                       reported_by=firmante, steps_to_reproduce="Ver el caso de prueba asociado",
                       fixed_at=utc(fase["fin"] + timedelta(days=4)) if terminada else None,
                       created_at=utc(fase["fin"] - timedelta(days=4)))

    def _usuario_portal(self) -> str:
        """El usuario del portal del cliente que firma (se crea la primera vez)."""
        pr = self.pr
        cliente = pr.p["cliente"]
        ya = pr.g.portal.get(cliente["id"])
        if not ya:
            ctx = pr.g.ctx
            nombre = ctx.nombre_persona()
            uid = pr.add("client_users", client_org_id=cliente["id"], full_name=nombre,
                         email=f"{ctx.usuario_de(nombre)}.{ctx.siguiente('portal')}@cliente.example.com",
                         job_title="Usuario clave", company=cliente["nombre"], is_active=True,
                         can_approve_deliverables=True, can_request_changes=True, can_view_budget=False,
                         can_view_team=True, language="es", avatar_initials="".join(x[0] for x in nombre.split()[:2]),
                         created_at=utc(pr.p["inicio"]))
            pr.g.portal[cliente["id"]] = ya = [uid]
        if (ya[0], pr.p["id"]) not in pr.g.portal_proyectos:
            pr.g.portal_proyectos.add((ya[0], pr.p["id"]))
            pr.add("client_user_projects", client_user_id=ya[0], project_id=pr.p["id"])
        return ya[0]


def _estado_fase(estado_proyecto: str, ini: date, fin: date, hoy: date) -> str:
    if estado_proyecto == "cancelled":
        return "cancelled" if fin > hoy or ini > hoy else "completed"
    if fin < hoy:
        return "closed" if estado_proyecto == "closed" else "completed"
    if ini > hoy:
        return "planning"
    return estado_proyecto if estado_proyecto in ("on_hold", "paused") else "active"


def _estado_tarea(rng, estado_proyecto: str, ini: date, fin: date, hoy: date) -> str:
    if fin < hoy:
        if estado_proyecto == "cancelled":
            return rng.choice(["done", "cancelled"])
        return "done" if rng.random() < 0.97 else "cancelled"
    if ini > hoy:
        return "backlog" if rng.random() < 0.5 else "todo"
    if estado_proyecto in ("on_hold", "paused"):
        return "blocked"
    return rng.choices(["in_progress", "in_review", "blocked", "todo", "done"], weights=[40, 15, 8, 20, 17])[0]


def _estado_entregable(estado_fase: str, rng) -> str:
    if estado_fase in ("completed", "closed"):
        return rng.choices(["accepted", "delivered", "rejected"], weights=[85, 10, 5])[0]
    if estado_fase in ("planning", "cancelled"):
        return "planned"
    return rng.choice(["in_progress", "in_review"])


def _puntuacion(prob: str, impacto: str) -> float:
    pv = {"very_low": 0.05, "low": 0.2, "medium": 0.5, "high": 0.7, "very_high": 0.9}[prob]
    iv = {"negligible": 1, "minor": 2, "moderate": 3, "major": 4, "critical": 5}[impacto]
    return round(pv * iv, 2)
