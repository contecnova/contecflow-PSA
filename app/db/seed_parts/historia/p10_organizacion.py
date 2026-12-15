"""Historia · organización: 10 años de estructura y plantilla de la empresa demo.

Empresas del grupo (organizaciones enlazadas desde los clientes internos), sedes, áreas,
departamentos (algunos nacen a mitad de la historia), centros de coste, jerarquía completa
(dirección general → directores de área → responsables de departamento → jefes de equipo →
personas, con `manager_id`), ~250 personas con altas y bajas año a año (la plantilla crece
de ~50 a ~180), grados con promociones, perfiles de coste por año (salario con IPC y mérito),
tarifas de venta e interna por grado y año, competencias, certificaciones, roles propios,
jornadas laborales y festivos nacionales y locales de cada año.

Los periodos de empleo quedan en la base (alta = `users.hire_date`; baja = `valid_to` del
último perfil de coste de una persona inactiva): los módulos siguientes los leen de ahí
(`_util_b.plantilla`). Datos ficticios.
"""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select, update

from app.db.buscar_texto import termina_en
from app.db.seed_parts.historia._contexto import hoy_menos_anios
from app.db.seed_parts.historia._util_b import M, Recuento, festivos_nacionales, ipc, js, utc

ORDEN = 10

DOMINIO_CORREO = "plantilla.example.com"

#: Grado → (puesto genérico, salario bruto del primer año, tarifa de venta/h del primer año).
GRADOS = {
    "G1": ("Junior", 22000, 34), "G2": ("Analista", 28000, 44), "G3": ("Consultor/a", 35000, 54),
    "G4": ("Senior", 44000, 66), "G5": ("Lead", 54000, 78), "G6": ("Gerente", 68000, 92),
    "G7": ("Dirección", 98000, 120),
}
ORDEN_GRADOS = list(GRADOS)

#: Sedes: (nombre, país, ciudad, zona horaria, año de apertura relativo, coste empresa, peso).
SEDES = [
    ("Madrid · Sede central", "ES", "Madrid", "Europe/Madrid", 0, 0.32, 40),
    ("Barcelona", "ES", "Barcelona", "Europe/Madrid", 0, 0.32, 18),
    ("Valencia", "ES", "Valencia", "Europe/Madrid", 1, 0.32, 10),
    ("Sevilla", "ES", "Sevilla", "Europe/Madrid", 3, 0.32, 8),
    ("Bilbao", "ES", "Bilbao", "Europe/Madrid", 4, 0.32, 6),
    ("Lisboa", "PT", "Lisboa", "Europe/Lisbon", 6, 0.2375, 7),
    ("Ciudad de México", "MX", "Ciudad de México", "America/Mexico_City", 7, 0.30, 6),
    ("Londres", "GB", "London", "Europe/London", 8, 0.138, 5),
]
PAISES = {"ES": ("España", "EUR"), "PT": ("Portugal", "EUR"), "MX": ("México", "MXN"), "GB": ("Reino Unido", "GBP")}
#: Festivos locales por ciudad: (mes, día, nombre).
FESTIVOS_LOCALES = {
    "Madrid": [(5, 2, "Fiesta de la Comunidad de Madrid"), (5, 15, "San Isidro")],
    "Barcelona": [(9, 11, "Diada de Cataluña"), (9, 24, "La Mercè"), (12, 26, "Sant Esteve")],
    "Valencia": [(3, 19, "San José"), (10, 9, "Día de la Comunidad Valenciana")],
    "Sevilla": [(2, 28, "Día de Andalucía")],
    "Bilbao": [(7, 25, "Santiago Apóstol"), (7, 31, "San Ignacio de Loyola")],
    "Lisboa": [(4, 25, "Dia da Liberdade"), (6, 10, "Dia de Portugal"), (6, 13, "Santo António")],
    "Ciudad de México": [(2, 5, "Día de la Constitución (MX)"), (9, 16, "Día de la Independencia (MX)")],
    "London": [(5, 31, "Spring Bank Holiday"), (8, 30, "Summer Bank Holiday"), (12, 26, "Boxing Day")],
}

#: Área → [(departamento, año relativo de creación, peso en la plantilla, rol de sus personas)].
AREAS = {
    "Dirección General": [("Dirección", 0, 0, "employee"), ("PMO", 2, 3, "pm")],
    "Tecnología": [("Backend", 0, 18, "employee"), ("Frontend", 0, 12, "employee"),
                   ("IA / Data", 3, 9, "employee"), ("Infraestructura", 0, 8, "employee"),
                   ("Ciberseguridad", 5, 5, "employee"), ("Calidad y QA", 2, 6, "employee")],
    "Consultoría y Delivery": [("Gestion", 0, 8, "pm"), ("Consultoría de Procesos", 1, 8, "employee"),
                               ("Diseno UX", 0, 5, "employee")],
    "Negocio y Clientes": [("Ventas", 0, 5, "employee"), ("Marketing", 4, 3, "employee"),
                           ("Soporte y Service Desk", 1, 8, "employee")],
    "Corporativo": [("RRHH", 0, 3, "hr"), ("Finanzas", 0, 3, "employee"), ("Legal y Compliance", 6, 2, "employee")],
}
PUESTOS = {
    "Backend": ["Desarrollador/a backend", "Ingeniero/a de software", "Arquitecto/a de software"],
    "Frontend": ["Desarrollador/a frontend", "Ingeniero/a web", "Desarrollador/a móvil"],
    "IA / Data": ["Científico/a de datos", "Ingeniero/a de datos", "Ingeniero/a de ML"],
    "Infraestructura": ["Ingeniero/a DevOps", "Administrador/a de sistemas", "Ingeniero/a cloud"],
    "Ciberseguridad": ["Analista de ciberseguridad", "Pentester", "Ingeniero/a de seguridad"],
    "Calidad y QA": ["Analista QA", "Ingeniero/a de automatización de pruebas"],
    "Gestion": ["Jefe/a de proyecto", "Project manager", "Scrum master"],
    "PMO": ["Analista PMO", "Responsable de cartera"],
    "Consultoría de Procesos": ["Consultor/a de procesos", "Analista funcional", "Business analyst"],
    "Diseno UX": ["Diseñador/a UX", "Diseñador/a UI", "Investigador/a UX"],
    "Ventas": ["Ejecutivo/a de cuentas", "Preventa", "Key account manager"],
    "Marketing": ["Especialista de marketing", "Content manager"],
    "Soporte y Service Desk": ["Técnico/a de soporte N1", "Técnico/a de soporte N2", "Coordinador/a de soporte"],
    "RRHH": ["Técnico/a de RRHH", "Técnico/a de selección", "Responsable de nóminas"],
    "Finanzas": ["Controller", "Técnico/a de contabilidad", "Analista financiero/a"],
    "Legal y Compliance": ["Abogado/a", "Técnico/a de cumplimiento"],
    "Dirección": ["Asistente de dirección"],
}
DIRECTORES = {"Dirección General": "Director/a general", "Tecnología": "Director/a de tecnología (CTO)",
              "Consultoría y Delivery": "Director/a de delivery", "Negocio y Clientes": "Director/a comercial",
              "Corporativo": "Director/a financiero/a y corporativo/a (CFO)"}
EMPRESAS_DEL_GRUPO = [("Contecflow Iberia Servicios S.L.", "contecflow-grupo-iberia"),
                      ("Contecflow México S.A. de C.V.", "contecflow-grupo-mexico"),
                      ("Contecflow Digital Labs S.L.U.", "contecflow-grupo-labs")]
SKILLS_EXTRA = [
    ("Java", "technical"), ("Spring Boot", "technical"), ("C#", "technical"), (".NET", "technical"),
    ("Angular", "technical"), ("Kotlin", "technical"), ("Swift", "technical"), ("Azure", "technical"),
    ("Google Cloud", "technical"), ("Ansible", "technical"), ("Kafka", "technical"), ("Spark", "technical"),
    ("SAP S/4HANA", "tool"), ("Salesforce", "tool"), ("ServiceNow", "tool"), ("Tableau", "tool"),
    ("Confluence", "tool"), ("Inglés", "language"), ("Portugués", "language"), ("Francés", "language"),
    ("Alemán", "language"), ("ITIL 4", "methodology"), ("Kanban", "methodology"), ("SAFe", "methodology"),
    ("PRINCE2", "methodology"), ("Lean", "methodology"), ("Liderazgo", "soft"), ("Negociación", "soft"),
    ("Comunicación", "soft"), ("ISO 27001", "certification"), ("PMP", "certification"),
    ("AWS Solutions Architect", "certification"), ("CKA", "certification"),
]
CERTIFICACIONES = [("AWS Certified Solutions Architect – Associate", "Amazon Web Services", 3),
                   ("Professional Scrum Master I", "Scrum.org", None), ("PMP", "PMI", 3),
                   ("ITIL 4 Foundation", "PeopleCert", None), ("ISO/IEC 27001 Lead Auditor", "PECB", 3),
                   ("Microsoft Azure Administrator (AZ-104)", "Microsoft", 1),
                   ("Certified Kubernetes Administrator", "CNCF", 2), ("PRINCE2 Practitioner", "PeopleCert", 3),
                   ("Google Professional Data Engineer", "Google Cloud", 2), ("SAFe Agilist", "Scaled Agile", 1),
                   ("Cambridge C1 Advanced", "Cambridge English", None), ("CISSP", "ISC2", 3)]
ROLES_PROPIOS = [
    ("Controller financiero", "Ve costes, márgenes y cierres; aprueba gastos y facturas", "#0ea5e9",
     ["dashboard", "profitability", "contracts", "reports", "exports"], {"ver_costes": True, "aprobar_gastos": True}),
    ("Responsable de PMO", "Cartera, proyectos, riesgos y cambios de todos los proyectos", "#8b5cf6",
     ["dashboard", "projects", "tasks", "risks", "changes", "deliverables", "reports"], {"ver_todos_los_proyectos": True}),
    ("Auditor interno (solo lectura)", "Consulta registros y evidencias sin modificar", "#64748b",
     ["dashboard", "reports", "exports"], {"solo_lectura": True}),
    ("Técnico de soporte N1", "Bandeja de tickets y base de conocimiento", "#22c55e",
     ["dashboard", "tasks", "imputations"], {"service_desk": True}),
    ("Gestor de cuentas", "Clientes, oportunidades y contratos", "#f59e0b",
     ["dashboard", "pipeline", "contracts", "reports"], {"ver_tarifas": True}),
    ("RRHH regional", "Ausencias, saldos y capacidad de su sede", "#ec4899",
     ["dashboard", "absences", "resources", "capacity"], {"ver_datos_personales": True}),
    ("Arquitecto de soluciones", "Preventa técnica y diseño de soluciones", "#14b8a6",
     ["dashboard", "projects", "pipeline", "skills"], {}),
    ("Coordinador de UAT", "Sesiones de aceptación, casos y firmas", "#f97316",
     ["dashboard", "projects", "deliverables", "tasks"], {"firmar_uat": True}),
    ("Compras", "Proveedores, subcontratas y facturas de proveedor", "#a855f7",
     ["dashboard", "contracts", "reports"], {"aprobar_compras": True}),
    ("Responsable de seguridad (CISO)", "Riesgos, cumplimiento y accesos", "#ef4444",
     ["dashboard", "risks", "reports", "settings"], {"gestionar_accesos": True}),
]


def _salario(ctx, grado: str, anio: int) -> float:
    return GRADOS[grado][1] * ipc(anio, ctx.inicio.year)


def _tarifa(ctx, grado: str, anio: int) -> float:
    return round(GRADOS[grado][2] * ipc(anio, ctx.inicio.year), 2)


def _grado_en(p: dict, anio: int) -> str:
    """Promoción cada ~3 años desde el alta, sin pasar del techo de la persona."""
    anios = max(0, anio - p["alta"].year)
    i = min(ORDEN_GRADOS.index(p["grado0"]) + anios // p["ritmo"], ORDEN_GRADOS.index(p["techo"]))
    return ORDEN_GRADOS[i]


def sembrar(db, ctx) -> dict[str, int]:
    from app.models.user import User
    if db.execute(select(User.id).where(termina_en(User.email, f"@{DOMINIO_CORREO}")).limit(1)).first():
        return {}
    r = Recuento(db, ctx)
    _empresas_del_grupo(db, ctx, r)
    sedes = _sedes(db, ctx, r)
    _festivos(db, ctx, r, sedes)
    personas = _plantilla(db, ctx, r, sedes)
    _costes_y_tarifas(db, ctx, r, personas)
    _competencias(db, ctx, r, personas)
    _roles_propios(db, ctx, r, personas)
    _jornadas(db, ctx, r, personas, sedes)
    ctx.registrar("empleados", [p["id"] for p in personas])
    ctx.registrar("sedes", [s["id"] for s in sedes])
    return r.filas


# ── Empresas del grupo y sedes ────────────────────────────────────────────────

def _empresas_del_grupo(db, ctx, r: Recuento) -> None:
    from app.models.mfa import Organization
    filas = []
    for nombre, slug in EMPRESAS_DEL_GRUPO:
        if db.execute(select(Organization.id).where(Organization.slug == slug)).first() is None:
            filas.append({"name": nombre, "slug": slug, "plan": "enterprise", "is_active": True, "max_users": 50,
                          "max_projects": 100, "timezone": "Europe/Madrid", "locale": "es",
                          "admin_email": f"admin@{slug}.example.com"})
    r.insertar(Organization, filas)
    todas = [o for (o,) in db.execute(select(Organization.id).where(
        Organization.slug.in_([s for _, s in EMPRESAS_DEL_GRUPO])))]
    ctx.registrar("empresas_del_grupo", todas, reemplazar=True)


def _sedes(db, ctx, r: Recuento) -> list[dict]:
    Office, CountryEmployerCost = M("offices"), M("country_employer_costs")
    sedes = []
    for nombre, pais, ciudad, tz, anio_rel, pct, peso in SEDES:
        apertura = hoy_menos_anios(ctx.inicio, -anio_rel) if anio_rel else ctx.inicio   # 29-F seguro
        sedes.append({"id": None, "nombre": nombre, "pais": pais, "ciudad": ciudad, "apertura": apertura,
                      "pct": pct, "peso": peso,
                      "fila": {"name": nombre, "country": pais, "city": ciudad, "timezone": tz, "is_active": True,
                               "created_at": utc(apertura)}})
    ids = r.insertar(Office, [s["fila"] for s in sedes])
    for s, i in zip(sedes, ids, strict=True):
        s["id"] = i
    hay = {c for (c,) in db.execute(select(CountryEmployerCost.country_code).where(
        CountryEmployerCost.organization_id == ctx.org_id))}
    r.insertar(CountryEmployerCost, [
        {"country_code": c, "country_name": n, "currency": m, "employer_cost_pct": next(s["pct"] for s in sedes
                                                                                         if s["pais"] == c),
         "productive_hours_year": 1720.0 if c != "MX" else 2000.0, "is_active": True,
         "notes": "Cotizaciones a cargo de la empresa (demo)"}
        for c, (n, m) in PAISES.items() if c not in hay])
    return sedes


def _festivos(db, ctx, r: Recuento, sedes: list[dict]) -> None:
    Holiday = M("holidays")
    hay = {d for (d,) in db.execute(select(Holiday.date).where(Holiday.organization_id == ctx.org_id,
                                                               Holiday.office_id.is_(None)))}
    filas = []
    for anio in range(ctx.inicio.year, ctx.hoy.year + 2):
        for d, nombre in festivos_nacionales(anio):
            if d not in hay:
                filas.append({"name": nombre, "date": d, "type": "national"})
        for s in sedes:
            for mes, dia, nombre in FESTIVOS_LOCALES.get(s["ciudad"], []):
                d = date(anio, mes, dia)
                if s["pais"] != "ES" or d >= s["apertura"]:
                    filas.append({"name": nombre, "date": d, "type": "regional", "office_id": s["id"],
                                  "applies_to": s["nombre"][:50]})
    r.insertar(Holiday, filas)


# ── Plantilla: estructura, altas, bajas y jerarquía ──────────────────────────

def _plantilla(db, ctx, r: Recuento, sedes: list[dict]) -> list[dict]:
    return _Plantilla(db, ctx, r, sedes).sembrar()


class _Plantilla:
    """Estructura (áreas, departamentos, jefes), simulación de altas/bajas por año y usuarios."""

    def __init__(self, db, ctx, r: Recuento, sedes: list[dict]):
        self.db, self.ctx, self.r, self.sedes, self.rng = db, ctx, r, sedes, ctx.rng
        self.personas: list[dict] = []
        self.usados: set[str] = {u for (u,) in db.execute(select(M("users").username))}
        self.areas: dict = {}
        self.departamentos: dict = {}
        self.ceo: dict = {}

    def anio_de(self, rel: int) -> date:
        return hoy_menos_anios(self.ctx.inicio, -rel)   # 29-F seguro

    def sembrar(self) -> list[dict]:
        self._estructura()
        for y in range(0, (self.ctx.hoy - self.ctx.inicio).days // 365 + 1):
            if (self.ctx.hoy - self.anio_de(y)).days < 60:
                break
            self._anio(y)
        self._usuarios()
        self._completar_estructura()
        self._base_existente()
        self.db.flush()
        return self.personas

    def _sede_para(self, d: date) -> dict:
        abiertas = [s for s in self.sedes if s["apertura"] <= d] or self.sedes[:1]
        return self.ctx.elegir(abiertas, pesos=[s["peso"] for s in abiertas])

    def _usuario_libre(self, nombre: str) -> str:
        base = self.ctx.usuario_de(nombre)
        usuario, n = base, 1
        while usuario in self.usados:
            n += 1
            usuario = f"{base}{n}"
        self.usados.add(usuario)
        return usuario

    def alta(self, dep: str, rol: str, grados: tuple, cuando: date, puesto: str, manager: dict | None,
             lider: bool = False, equipo: str | None = None) -> dict:
        nombre = self.ctx.nombre_persona()
        p = {"id": None, "nombre": nombre, "usuario": self._usuario_libre(nombre), "dep": dep, "rol": rol,
             "grado0": grados[0], "techo": grados[1], "ritmo": self.rng.choice((2, 3, 3, 4)), "alta": cuando,
             "baja": None, "lider": lider, "manager": manager, "equipo": equipo, "puesto": puesto,
             "sede": self._sede_para(max(cuando, self.ctx.inicio)), "capacidad": 40.0}
        if not lider and self.rng.random() < 0.07:
            p["capacidad"] = self.rng.choice((20.0, 30.0, 32.0))
        self.personas.append(p)
        return p

    def _estructura(self) -> None:
        rng, inicio = self.rng, self.ctx.inicio
        self.ceo = self.alta("Dirección", "admin", ("G7", "G7"), inicio - timedelta(days=rng.randint(2000, 4000)),
                             DIRECTORES["Dirección General"], None, lider=True)
        for area, deps in AREAS.items():
            director = self.ceo if area == "Dirección General" else self.alta(
                "Dirección", "admin", ("G7", "G7"), inicio - timedelta(days=rng.randint(300, 3000)), DIRECTORES[area],
                self.ceo, lider=True)
            self.areas[area] = {"director": director, "id": None}
            for dep, rel, peso, rol in deps:
                self._departamento(area, director, dep, rel, peso, rol)
        filas = [{"name": a, "description": f"Área de {a.lower()}", "is_active": True, "created_at": utc(inicio)}
                 for a in self.areas]
        for a, i in zip(self.areas, self.r.insertar(M("areas"), filas), strict=True):
            self.areas[a]["id"] = i

    def _departamento(self, area: str, director: dict, dep: str, rel: int, peso: int, rol: str) -> None:
        rng, inicio = self.rng, self.ctx.inicio
        creado = self.anio_de(rel) + timedelta(days=rng.randint(0, 90)) if rel else inicio
        if dep == "Dirección":
            jefe = self.ceo
        else:
            rol_jefe = {"RRHH": "hr", "Gestion": "pm", "PMO": "pm"}.get(dep, "team_lead")
            jefe = self.alta(dep, rol_jefe, ("G6", "G6"), creado if rel else inicio - timedelta(days=rng.randint(200, 2500)),
                             f"Responsable de {dep}", director, lider=True)
        self.departamentos[dep] = {"area": area, "creado": creado, "peso": peso, "rol": rol, "jefe": jefe,
                                   "equipos": [], "miembros": 0}

    def _anio(self, y: int) -> None:
        """Bajas (~10 % anual) y altas hasta el objetivo del año (la plantilla crece de ~50 a ~175)."""
        rng, hoy = self.rng, self.ctx.hoy
        ini, fin = self.anio_de(y), min(self.anio_de(y + 1) - timedelta(days=1), hoy)
        for p in self.personas:
            if not p["lider"] and p["baja"] is None and p["alta"] < ini and rng.random() < 0.10:
                p["baja"] = ini + timedelta(days=rng.randint(0, max((fin - ini).days, 1)))
        vivos = sum(1 for p in self.personas if p["baja"] is None or p["baja"] > fin)
        abiertos = [d for d, v in self.departamentos.items() if v["peso"] and v["creado"] <= fin]
        for _ in range(max(0, round(50 * 1.15 ** y) - vivos)):
            dep = self.ctx.elegir(abiertos, pesos=[self.departamentos[d]["peso"] for d in abiertos])
            info = self.departamentos[dep]
            cuando = (self.ctx.inicio - timedelta(days=rng.randint(30, 2500))) if y == 0 else \
                max(info["creado"], ini + timedelta(days=rng.randint(0, max((fin - ini).days, 1))))
            self._contratar(dep, info, cuando)

    def _contratar(self, dep: str, info: dict, cuando: date) -> None:
        rng, ctx = self.rng, self.ctx
        info["miembros"] += 1
        n_equipo = (info["miembros"] - 1) // 8 + 1
        if n_equipo > len(info["equipos"]):
            # Un equipo nuevo: su primera persona es su jefe/a de equipo.
            rol_lider = info["rol"] if info["rol"] in ("pm", "hr") else "team_lead"
            info["equipos"].append(self.alta(dep, rol_lider, ("G5", "G6"), cuando, f"Jefe/a de equipo de {dep}",
                                             info["jefe"], lider=True, equipo=f"{dep} · Equipo {n_equipo}"))
            return
        grado = ctx.elegir(["G1", "G2", "G3", "G4", "G5"], pesos=[25, 30, 25, 15, 5])
        techo = max(ctx.elegir(["G3", "G4", "G5", "G6"], pesos=[25, 40, 28, 7]), grado, key=ORDEN_GRADOS.index)
        lider = info["equipos"][-1]
        rol = info["rol"] if (info["rol"] != "pm" or rng.random() < 0.5) else "employee"
        self.alta(dep, rol, (grado, techo), cuando, ctx.elegir(PUESTOS.get(dep, ["Consultor/a"])), lider,
                  equipo=lider["equipo"])

    def _usuarios(self) -> None:
        """Usuarios (ids puestos aquí para enlazar `manager_id`; primero los jefes por la clave foránea)."""
        import uuid
        from app.core.config import settings
        from app.db.seed_parts.core import get_password_hash
        clave = get_password_hash(settings.DEFAULT_USER_PASSWORD)
        for p in self.personas:
            p["id"] = str(uuid.uuid4())
        filas = [self._fila_usuario(p, clave) for p in self.personas]
        nivel = {p["id"]: _nivel(p) for p in self.personas}
        filas.sort(key=lambda f: nivel[f["id"]])
        self.r.insertar(M("users"), filas)

    def _fila_usuario(self, p: dict, clave: str) -> dict:
        rng, hoy, inicio = self.rng, self.ctx.hoy, self.ctx.inicio
        nombre, apellidos = p["nombre"].split(" ", 1)
        activo = p["baja"] is None
        ultimo = (p["baja"] or hoy).year
        return {
            "id": p["id"], "username": p["usuario"], "email": f"{p['usuario']}@{DOMINIO_CORREO}",
            "hashed_password": clave, "full_name": p["nombre"], "first_name": nombre, "last_name": apellidos,
            "department": p["dep"], "team": p["equipo"], "job_title": p["puesto"], "grade": _grado_en(p, ultimo),
            "office_id": p["sede"]["id"], "hire_date": p["alta"], "role": p["rol"],
            "employment_type": "part_time" if p["capacidad"] < 40 else "full_time",
            "status": "active" if activo else "inactive", "weekly_capacity_hours": p["capacidad"],
            "hourly_rate": _tarifa(self.ctx, _grado_en(p, ultimo), ultimo), "currency": PAISES[p["sede"]["pais"]][1],
            "is_active": activo, "is_superadmin": False,
            "timezone": next(s[3] for s in SEDES if s[0] == p["sede"]["nombre"]),
            "manager_id": p["manager"]["id"] if p["manager"] else None,
            "last_login": utc(min(p["baja"] or hoy, hoy) - timedelta(days=rng.randint(0, 20)), rng.randint(7, 19)),
            "password_changed_at": utc(max(p["alta"], inicio)), "created_at": utc(max(p["alta"], inicio))}

    def _completar_estructura(self) -> None:
        """Responsables de áreas y departamentos (los de la siembra base se completan) y centros de coste."""
        Area, Department = M("areas"), M("departments")
        db, ctx = self.db, self.ctx
        for info in self.areas.values():
            db.execute(update(Area).where(Area.id == info["id"]).values(manager_id=info["director"]["id"]))
        existentes = {d.name: d.id for d in db.query(Department).filter(Department.organization_id == ctx.org_id)}
        nuevos = []
        for dep, info in self.departamentos.items():
            valores = {"area_id": self.areas[info["area"]]["id"], "manager_id": info["jefe"]["id"],
                       "description": f"{dep} ({info['area']})"}
            if dep in existentes:
                db.execute(update(Department).where(Department.id == existentes[dep]).values(**valores))
            else:
                nuevos.append({"name": dep, "is_active": True, "created_at": utc(info["creado"]), **valores})
        self.r.insertar(Department, nuevos)
        ids = {d.name: d.id for d in db.query(Department).filter(Department.organization_id == ctx.org_id)}
        factor = ipc(ctx.hoy.year, ctx.inicio.year)
        self.r.insertar(M("alm_cost_centers"), [
            {"code": f"CC-{n:03d}", "name": f"Centro de coste · {dep}", "department_id": ids.get(dep),
             "manager_id": info["jefe"]["id"], "budget_annual": round(info["peso"] * 42000 * factor, -2) or 150000,
             "currency": "EUR", "is_active": True, "description": f"Costes de {dep}", "created_at": utc(info["creado"])}
            for n, (dep, info) in enumerate(self.departamentos.items(), start=100)])
        ctx.registrar("areas", [a["id"] for a in self.areas.values()])

    def _base_existente(self) -> None:
        """Las personas de la siembra base cuelgan de la jerarquía y entran en la plantilla."""
        User = M("users")
        base = self.db.query(User).filter(User.organization_id == self.ctx.org_id, User.username != "admin",
                                          ~termina_en(User.email, f"@{DOMINIO_CORREO}")).all()
        for u in base:
            dep = u.department if u.department in self.departamentos else None
            jefe = self.departamentos[dep]["jefe"] if dep else self.ceo
            u.manager_id = jefe["id"]
            u.hire_date = u.hire_date or (self.ctx.inicio - timedelta(days=self.rng.randint(100, 1500)))
            u.grade = u.grade or ("G5" if str(u.role) in ("pm", "hr") else "G4")
            u.office_id = u.office_id or self.sedes[0]["id"]
            self.personas.append({"id": u.id, "nombre": u.full_name, "dep": u.department, "rol": str(u.role),
                                  "grado0": "G3", "techo": u.grade, "ritmo": 3, "alta": u.hire_date, "baja": None,
                                  "lider": False, "manager": jefe, "equipo": u.team, "puesto": u.job_title,
                                  "sede": self.sedes[0], "capacidad": float(u.weekly_capacity_hours or 40)})


def _nivel(p: dict) -> int:
    n, m = 0, p["manager"]
    while m:
        n, m = n + 1, m["manager"]
    return n


# ── Costes por año y tarifas ─────────────────────────────────────────────────

def _costes_y_tarifas(db, ctx, r: Recuento, personas: list[dict]) -> None:
    UserCostProfile = M("user_cost_profiles")
    rng, inicio, hoy = ctx.rng, ctx.inicio, ctx.hoy
    filas = []
    for p in personas:
        desde = max(p["alta"], inicio)
        hasta = p["baja"] or hoy
        merito = 1.0
        for anio in range(desde.year, hasta.year + 1):
            grado = _grado_en(p, anio)
            merito *= 1 + rng.uniform(0, 0.025)
            pct = p["sede"]["pct"]
            moneda = PAISES[p["sede"]["pais"]][1]
            cambio = {"EUR": 1.0, "MXN": 20.5, "GBP": 0.86}[moneda]
            salario = round(_salario(ctx, grado, anio) * merito * rng.uniform(0.95, 1.06) * cambio
                            * (p["capacidad"] / 40), -1)
            extra = round(rng.uniform(600, 2400) * cambio, -1)
            total = round(salario * (1 + pct) + extra, 2)
            horas = (2000.0 if moneda == "MXN" else 1720.0) * p["capacidad"] / 40
            vf = max(desde, date(anio, 1, 1))
            vt = None if (anio == hasta.year and p["baja"] is None) else min(hasta, date(anio, 12, 31))
            filas.append({"user_id": p["id"], "country_code": p["sede"]["pais"], "currency": moneda,
                          "gross_annual_salary": salario, "employer_cost_pct": pct, "extra_annual_costs": extra,
                          "productive_hours_year": horas, "total_annual_cost": total,
                          "cost_per_hour": round(total / horas, 2), "valid_from": vf, "valid_to": vt,
                          "notes": f"Revisión salarial {anio} · {grado} {GRADOS[grado][0]}", "is_active": True,
                          "created_at": utc(vf)})
    r.insertar(UserCostProfile, filas)


def _competencias(db, ctx, r: Recuento, personas: list[dict]) -> None:
    RateTable, RateEntry, Skill, UserSkill = M("rate_tables"), M("rate_entries"), M("skills"), M("user_skills")
    UserCertification = M("user_certifications")
    rng, inicio, hoy = ctx.rng, ctx.inicio, ctx.hoy
    # Tarifas: de venta (por grado y año, con IPC) e interna para repercutir a clientes internos.
    t_venta, t_interna = r.insertar(RateTable, [
        {"name": "Tarifas de venta por grado", "description": "Precio/hora por grado; se revisa cada enero con IPC",
         "is_default": True, "is_active": True, "applies_to": "external", "created_at": utc(inicio)},
        {"name": "Tarifa interna de repercusión", "description": "Coste estándar + 8 % para clientes internos",
         "is_default": False, "is_active": True, "applies_to": "internal", "created_at": utc(inicio)}])
    filas = []
    for anio in range(inicio.year, hoy.year + 1):
        sube = round((ipc(anio, inicio.year) / ipc(anio - 1, inicio.year) - 1) * 100, 2)
        for g, (nombre, _sal, _tar) in GRADOS.items():
            venta = _tarifa(ctx, g, anio)
            coste = round(_salario(ctx, g, anio) * 1.32 / 1720, 2)
            vt = None if anio == hoy.year else date(anio, 12, 31)
            filas.append({"table_id": t_venta, "label": f"{g} · {nombre}", "cost_rate": coste, "billing_rate": venta,
                          "currency": "EUR", "valid_from": date(anio, 1, 1), "valid_to": vt, "escalation_pct": sube,
                          "is_active": vt is None, "notes": f"Tarifa {anio}"})
            filas.append({"table_id": t_interna, "label": f"{g} · {nombre}", "cost_rate": coste,
                          "billing_rate": round(coste * 1.08, 2), "currency": "EUR", "valid_from": date(anio, 1, 1),
                          "valid_to": vt, "escalation_pct": sube, "is_active": vt is None,
                          "notes": f"Repercusión interna {anio}"})
    r.insertar(RateEntry, filas)
    ctx.registrar("tablas_de_tarifas", [t_venta, t_interna])

    # Competencias: catálogo ampliado y 3-7 por persona, con nivel según grado.
    hay = {n: i for n, i in db.execute(select(Skill.name, Skill.id).where(Skill.organization_id == ctx.org_id))}
    nuevos = [{"name": n, "category": c, "is_active": True, "created_at": utc(inicio)}
              for n, c in SKILLS_EXTRA if n not in hay]
    for f, i in zip(nuevos, r.insertar(Skill, nuevos), strict=True):
        hay[f["name"]] = i
    skills = list(hay.values())
    ya = {(u, s) for u, s in db.execute(select(UserSkill.user_id, UserSkill.skill_id))}
    filas_s, filas_c = [], []
    niveles = ["basic", "intermediate", "advanced", "expert"]
    for p in personas:
        g = ORDEN_GRADOS.index(_grado_en(p, (p["baja"] or hoy).year))
        for s in ctx.elegir(skills, k=rng.randint(3, 7)):
            if (p["id"], s) in ya:
                continue
            nivel = niveles[min(3, max(0, g // 2 + rng.randint(-1, 1)))]
            filas_s.append({"user_id": p["id"], "skill_id": s, "level": nivel,
                            "years_experience": round(rng.uniform(0.5, 3 + g * 2.5), 1),
                            "certified": rng.random() < 0.2, "updated_at": utc(ctx.fecha(max(p["alta"], inicio),
                                                                                         p["baja"] or hoy))})
        if rng.random() < 0.45:
            for nombre, emisor, vigencia in ctx.elegir(CERTIFICACIONES, k=rng.randint(1, 3)):
                obtenida = ctx.fecha(max(p["alta"], inicio), p["baja"] or hoy)
                filas_c.append({"user_id": p["id"], "name": nombre, "issuer": emisor,
                                "cert_id": f"{emisor[:3].upper()}-{rng.randint(100000, 999999)}",
                                "obtained_at": obtenida,
                                # 15-12-2026: una obtención el 29-F + años de vigencia daba «day is out of range» y tumbaba la demo.
                                "expires_at": hoy_menos_anios(obtenida, -vigencia) if vigencia else None,
                                "created_at": utc(obtenida)})
    r.insertar(UserSkill, filas_s)
    r.insertar(UserCertification, filas_c)


def _roles_propios(db, ctx, r: Recuento, personas: list[dict]) -> None:
    CustomRole, User = M("custom_roles"), M("users")
    hay = {n for (n,) in db.execute(select(CustomRole.name).where(CustomRole.organization_id == ctx.org_id))}
    filas = [{"name": n, "description": d, "color": c, "is_active": True, "is_system": False,
              "module_access": js({m: True for m in mods}), "permissions": js(perm), "created_at": utc(ctx.inicio)}
             for n, d, c, mods, perm in ROLES_PROPIOS if n not in hay]
    ids = r.insertar(CustomRole, filas)
    por_nombre = dict(zip([f["name"] for f in filas], ids, strict=True))
    destino = {"Finanzas": "Controller financiero", "PMO": "Responsable de PMO", "Ventas": "Gestor de cuentas",
               "Soporte y Service Desk": "Técnico de soporte N1", "Ciberseguridad": "Responsable de seguridad (CISO)",
               "Calidad y QA": "Coordinador de UAT", "Legal y Compliance": "Auditor interno (solo lectura)"}
    for dep, rol in destino.items():
        if rol in por_nombre:
            db.execute(update(User).where(User.organization_id == ctx.org_id, User.department == dep,
                                          termina_en(User.email, f"@{DOMINIO_CORREO}")).values(custom_role_id=por_nombre[rol]))


def _jornadas(db, ctx, r: Recuento, personas: list[dict], sedes: list[dict]) -> None:
    AsignacionDeJornada, JornadaLaboral = M("asignaciones_de_jornada"), M("jornadas_laborales")
    partida = [["09:00", "14:00"], ["15:00", "18:00"]]
    semana = lambda lj, v: {str(d): (lj if d <= 4 else v if d == 5 else []) for d in range(1, 8)}  # noqa: E731
    jornadas = [
        ("Jornada completa (viernes intensivo)", {"es": "Jornada completa (viernes intensivo)",
                                                  "en": "Full time (short Friday)", "zh": "全职（周五短班）"},
         "#2563eb", semana(partida, [["08:00", "15:00"]]), 60),
        ("Jornada intensiva de verano", {"es": "Jornada intensiva de verano", "en": "Summer hours",
                                         "zh": "夏季工作时间"}, "#f59e0b", semana([["08:00", "15:00"]], [["08:00", "14:00"]]), 0),
        ("Media jornada de mañana", {"es": "Media jornada de mañana", "en": "Part time (mornings)", "zh": "半天（上午）"},
         "#10b981", semana([["09:00", "13:00"]], [["09:00", "13:00"]]), 0),
        ("Jornada reducida 30 h", {"es": "Jornada reducida 30 h", "en": "Reduced 30 h", "zh": "缩短工时 30 小时"},
         "#8b5cf6", semana([["08:30", "14:30"]], [["08:30", "14:30"]]), 0),
        ("Turno de soporte de tarde", {"es": "Turno de soporte de tarde", "en": "Support late shift",
                                       "zh": "支持晚班"}, "#ef4444", semana([["14:00", "22:00"]], [["14:00", "22:00"]]), 30),
    ]
    ids = r.insertar(JornadaLaboral, [
        {"nombre": n, "nombres": js(ns), "color": c, "semana": js(s), "pausa_minutos": pausa, "activo": True,
         "orden": i * 10, "created_at": utc(ctx.inicio)} for i, (n, ns, c, s, pausa) in enumerate(jornadas)])
    completa, verano, media, reducida, tarde = ids
    filas = [{"jornada_id": completa, "ambito": "empresa", "valor": None, "desde": ctx.inicio, "prioridad": 0,
              "nota": "Jornada general de la empresa"},
             {"jornada_id": verano, "ambito": "empresa", "valor": None, "desde": date(ctx.inicio.year, 7, 1),
              "hasta": date(ctx.inicio.year, 8, 31), "recurrente_anual": True, "prioridad": 10,
              "nota": "Intensiva de julio y agosto (convenio)"},
             {"jornada_id": tarde, "ambito": "departamento", "valor": "Soporte y Service Desk",
              "desde": ctx.inicio, "prioridad": 5, "nota": "Cobertura de tarde del service desk"}]
    for s in sedes:
        if s["pais"] in ("MX", "GB"):
            filas.append({"jornada_id": completa, "ambito": "sede", "valor": s["id"], "desde": s["apertura"],
                          "prioridad": 20, "nota": f"Sin intensiva de verano en {s['nombre']}"})
    for p in personas:
        if p["capacidad"] < 40:
            j = media if p["capacidad"] <= 20 else reducida
            filas.append({"jornada_id": j, "ambito": "persona", "valor": p["id"], "desde": max(p["alta"], ctx.inicio),
                          "hasta": p["baja"], "prioridad": 30, "nota": "Reducción de jornada por guarda legal"})
    r.insertar(AsignacionDeJornada, filas)
