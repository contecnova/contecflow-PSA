"""Historia · personas: 10 años de ausencias, saldos, horas imputadas, horas extra y desarrollo.

Por cada persona y año de su periodo de empleo (leído de la base, `_util_b.plantilla`):
vacaciones repartidas como en la vida real (verano, Semana Santa, Navidad y sueltos), bajas
médicas cortas y largas, asuntos propios, formación, maternidad/paternidad, consultas
médicas por horas y otros permisos; solicitudes aprobadas, rechazadas, canceladas y las
pendientes de hoy, con su historial de eventos y quién decidió. Saldos anuales de
vacaciones con arrastre. Imputación diaria de horas a los proyectos en que está cada
persona (o a la estructura interna cuando no tiene proyecto), sin imputar en festivos,
fines de semana ni ausencias; partes semanales aprobados/enviados/en borrador. Horas extra
pedidas y decididas (pago en nómina o bolsa de horas) con sus apuntes de saldo. Ciclos de
evaluación anuales, evaluaciones, cursos, inscripciones y planes de desarrollo.

ORDEN 30: después de `p30_clientes_proyectos` (ORDEN 20), que crea los proyectos y equipos.
"""
from __future__ import annotations

import bisect
from collections import defaultdict
from datetime import date, time, timedelta

from sqlalchemy import func, select

from app.db.seed_parts.historia._util_b import M, Recuento, en_euros, festivos_nacionales, js, plantilla, utc
from app.db.seed_parts.historia._util_b import pascua

ORDEN = 30

#: Filas de imputación que se acumulan antes de volcarlas (memoria acotada).
VOLCADO = 20000
CODIGO_ESTRUCTURA = "PRJ-INT-0001"

#: Tipos de ausencia propios además de los de sistema: clave → (es, en, zh, color, icono, unidad, cupo, retribuido).
TIPOS_EXTRA = {
    "asuntos_propios": ("Asuntos propios", "Personal days", "个人事务日", "#a855f7", "user", "dias", 2.0, True),
    "consulta_medica": ("Consulta médica", "Medical appointment", "就医", "#f43f5e", "stethoscope", "horas", 20.0, True),
    "matrimonio": ("Matrimonio o pareja de hecho", "Marriage leave", "婚假", "#ec4899", "heart", "dias", 15.0, True),
    "mudanza": ("Traslado de domicilio", "Moving day", "搬家", "#84cc16", "home", "dias", 1.0, True),
    "fallecimiento": ("Fallecimiento de familiar", "Bereavement leave", "丧假", "#475569", "circle", "dias", 3.0, True),
    "bolsa_horas": ("Bolsa de horas", "Time bank", "工时银行", "#0ea5e9", "clock", "horas", None, True),
}
CURSOS = [("Python avanzado", "Tecnología", 24), ("Kubernetes para desarrolladores", "Tecnología", 16),
          ("Liderazgo de equipos", "Habilidades", 20), ("Gestión ágil con Scrum", "Metodología", 16),
          ("Prevención de riesgos laborales", "Obligatoria", 4), ("Protección de datos (RGPD)", "Obligatoria", 3),
          ("Ciberseguridad para todos", "Obligatoria", 2), ("Inglés B2-C1", "Idiomas", 60),
          ("Comunicación eficaz", "Habilidades", 12), ("AWS Cloud Practitioner", "Tecnología", 20),
          ("Power BI de cero a experto", "Datos", 24), ("Negociación con clientes", "Habilidades", 12),
          ("Machine Learning aplicado", "Datos", 40), ("ITIL 4 Foundation", "Metodología", 18),
          ("Igualdad y diversidad", "Obligatoria", 3), ("Accesibilidad web (WCAG)", "Tecnología", 10)]


def sembrar(db, ctx) -> dict[str, int]:
    Absence = M("absences")
    if db.execute(select(Absence.id).where(Absence.organization_id == ctx.org_id,
                                           Absence.reason.like("[h]%")).limit(1)).first():
        return {}
    r = Recuento(db, ctx)
    personas = plantilla(db, ctx)
    festivos = {d for a in range(ctx.inicio.year, ctx.hoy.year + 2) for d, _ in festivos_nacionales(a)}
    tipos = _tipos(db, ctx, r)
    ausentes = _Ausencias(db, ctx, r, tipos, festivos).sembrar(personas)
    _Imputaciones(db, ctx, r, festivos, ausentes).sembrar(personas)
    _horas_extra(db, ctx, r, personas, tipos)
    _desarrollo(db, ctx, r, personas)
    return r.filas


def _tipos(db, ctx, r: Recuento) -> dict[str, str]:
    """clave → id de los tipos de ausencia (los de sistema y los propios de la demo)."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.ausencias.catalogo import asegurar
    T = M("tipos_de_ausencia")
    asegurar(db, ctx.org_id)
    hay = dict(db.execute(select(T.clave, T.id).where(T.organization_id == ctx.org_id)).all())
    filas = [{"clave": k, "nombre": es, "nombres": js({"es": es, "en": en, "zh": zh}), "color": c, "icono": i,
              "descuenta_saldo": cupo is not None, "saldo": "propio" if cupo is not None else None,
              "cupo_anual": cupo, "unidad": u, "visibilidad": "equipo", "requiere_aprobacion": True,
              "activo": True, "orden": 100 + n * 10, "de_sistema": False, "retribuido": ret,
              "modos": js(["horas"] if u == "horas" else ["dias", "medio_dia"])}
             for n, (k, (es, en, zh, c, i, u, cupo, ret)) in enumerate(TIPOS_EXTRA.items()) if k not in hay]
    for f, i in zip(filas, r.insertar(T, filas), strict=True):
        hay[f["clave"]] = i
    return hay


class _Ausencias:
    def __init__(self, db, ctx, r: Recuento, tipos: dict, festivos: set):
        self.db, self.ctx, self.r, self.rng, self.tipos, self.festivos = db, ctx, r, ctx.rng, tipos, festivos
        self.filas: list[dict] = []
        self.eventos: list[dict] = []
        self.saldos: list[dict] = []

    def laborables(self, a: date, b: date) -> list[date]:
        return [d for d in self.ctx.fechas_laborables(a, b) if d not in self.festivos]

    def sembrar(self, personas) -> dict[str, set]:
        """Crea las ausencias; devuelve persona → días ausente (aprobados) para no imputar en ellos."""
        ausentes: dict[str, set] = defaultdict(set)
        for p in personas:
            arrastre = 0.0
            for anio in range(max(p.alta, self.ctx.inicio).year, (p.baja or self.ctx.hoy).year + 1):
                arrastre = self._anio(p, anio, arrastre, ausentes[p.id])
        ids = self.r.insertar(M("absences"), self.filas)
        for ev in self.eventos:
            ev["absence_id"] = ids[ev.pop("_n")]
        self.r.insertar(M("eventos_de_ausencia"), self.eventos)
        self.r.insertar(M("user_vacation_balances"), self.saldos)
        return ausentes

    def _anio(self, p, anio: int, arrastre: float, ausentes: set) -> float:
        desde = max(date(anio, 1, 1), p.alta, self.ctx.inicio)
        hasta = min(date(anio, 12, 31), p.baja or date(anio, 12, 31))
        if desde > hasta:
            return 0.0
        derecho = round(23 * ((hasta - desde).days + 1) / 365, 1)
        tomadas = self._vacaciones(p, desde, hasta, derecho + arrastre, ausentes)
        self._otras(p, desde, hasta, ausentes)
        pendientes = max(0.0, derecho + arrastre - tomadas)
        self.saldos.append({"user_id": p.id, "year": anio, "days_entitled": derecho, "days_taken": tomadas,
                            "days_pending": round(pendientes, 1), "days_carried_over": round(arrastre, 1),
                            "updated_at": utc(min(hasta, self.ctx.hoy))})
        return min(5.0, pendientes) if hasta.month == 12 and hasta.day == 31 else 0.0

    def _vacaciones(self, p, desde: date, hasta: date, derecho: float, ausentes: set) -> float:
        anio, rng = desde.year, self.rng
        p_ = _pascua_lunes(anio)
        bloques = [(date(anio, rng.choice((7, 8)), rng.randint(1, 18)), rng.randint(8, 12)),
                   (date(anio, 12, rng.randint(22, 27)), rng.randint(3, 5))]
        if rng.random() < 0.45:
            bloques.append((p_ - timedelta(days=rng.choice((7, 0))), rng.randint(2, 4)))
        for _ in range(rng.randint(1, 4)):
            bloques.append((self.ctx.fecha(date(anio, 1, 8), date(anio, 11, 30)), rng.randint(1, 3)))
        tomadas = 0.0
        for ini, n in sorted(bloques):
            dias = [d for d in self.laborables(ini, ini + timedelta(days=n * 2)) if desde <= d <= hasta][:n]
            if not dias or tomadas + len(dias) > derecho:
                continue
            tomadas += self._ausencia(p, "vacation", dias, ausentes, "Vacaciones")
        if rng.random() < 0.06:
            d = self.ctx.fecha(desde, hasta)
            self._ausencia(p, "vacation", self.laborables(d, d + timedelta(days=4)), ausentes, "Vacaciones",
                           forzar="rejected")
        return tomadas

    def _otras(self, p, desde: date, hasta: date, ausentes: set) -> None:
        rng = self.rng
        for clave, prob, minimo, maximo, motivo in (
                ("sick", 0.40, 1, 4, "Proceso gripal"), ("sick", 0.04, 15, 70, "Baja por intervención quirúrgica"),
                ("asuntos_propios", 0.55, 1, 2, "Asuntos propios"), ("training", 0.30, 1, 3, "Curso externo"),
                ("mudanza", 0.03, 1, 1, "Traslado de domicilio"), ("fallecimiento", 0.03, 2, 3, "Fallecimiento de familiar"),
                ("matrimonio", 0.006, 15, 15, "Matrimonio"), ("maternity", 0.008, 80, 80, "Nacimiento de hijo/a"),
                ("paternity", 0.012, 80, 80, "Nacimiento de hijo/a"), ("personal", 0.15, 1, 1, "Gestión personal"),
                ("other", 0.05, 1, 2, "Deber inexcusable")):
            if rng.random() < prob:
                ini = self.ctx.fecha(desde, hasta)
                dias = [d for d in self.laborables(ini, ini + timedelta(days=maximo * 2)) if d <= hasta]
                dias = dias[:rng.randint(minimo, maximo)]
                if dias:
                    self._ausencia(p, clave, dias, ausentes, motivo)
        for _ in range(rng.choice((0, 0, 1, 2, 3))):
            self._consulta(p, self.ctx.fecha(desde, hasta))

    def _decision(self, p, ini: date, forzar: str | None) -> str:
        if forzar:
            return forzar
        if ini > self.ctx.hoy:
            return self.rng.choice(["pending", "pending", "approved"])
        return self.rng.choices(["approved", "cancelled"], weights=[97, 3])[0]

    def _ausencia(self, p, clave: str, dias: list[date], ausentes: set, motivo: str,
                  forzar: str | None = None) -> float:
        if not dias:
            return 0.0
        rng, ini, fin = self.rng, dias[0], dias[-1]
        estado = self._decision(p, ini, forzar)
        pedida = ini - timedelta(days=rng.randint(1, 3) if clave == "sick" else rng.randint(7, 60))
        decidida = estado in ("approved", "rejected")
        self.filas.append({
            "user_id": p.id, "type": clave, "absence_type_id": self.tipos.get(clave), "status": estado,
            "is_active": True, "start_date": ini, "end_date": fin, "working_days": float(len(dias)),
            "reason": f"[h] {motivo}", "unit": "dias", "amount": float(len(dias)), "modo": "dias",
            "requested_at": utc(pedida, rng.randint(8, 18)), "approved_by": p.manager_id if decidida else None,
            "approved_at": utc(pedida + timedelta(days=rng.randint(0, 4)), 12) if decidida else None,
            "rejection_reason": "Coincide con la entrega del proyecto; propón otras fechas" if estado == "rejected" else None,
            "created_at": utc(pedida)})
        self._eventos(p, len(self.filas) - 1, estado, pedida)
        if estado == "approved" and ini <= self.ctx.hoy:
            ausentes.update(dias)
        return float(len(dias)) if estado in ("approved", "pending") else 0.0

    def _consulta(self, p, d: date) -> None:
        if d.weekday() >= 5 or d in self.festivos:
            return
        estado = self._decision(p, d, None)
        h = self.rng.choice((2.0, 3.0))
        self.filas.append({
            "user_id": p.id, "type": "consulta_medica", "absence_type_id": self.tipos.get("consulta_medica"),
            "status": estado, "is_active": True, "start_date": d, "end_date": d, "working_days": 0.0,
            "reason": "[h] Consulta médica", "unit": "horas", "amount": h, "hours": h, "modo": "horas",
            "start_time": time(9, 0), "end_time": time(9 + int(h), 0), "requested_at": utc(d - timedelta(days=3)),
            "approved_by": p.manager_id if estado == "approved" else None,
            "approved_at": utc(d - timedelta(days=2)) if estado == "approved" else None,
            "created_at": utc(d - timedelta(days=3))})
        self._eventos(p, len(self.filas) - 1, estado, d - timedelta(days=3))

    def _eventos(self, p, n: int, estado: str, pedida: date) -> None:
        secuencia = [("pedida", p.id), ("en_aprobacion", None)]
        final = {"approved": "aprobada", "rejected": "rechazada", "cancelled": "cancelada"}.get(estado)
        if final:
            secuencia.append((final, p.manager_id if final != "cancelada" else p.id))
        for orden, (tipo, actor) in enumerate(secuencia, start=1):
            self.eventos.append({"_n": n, "tipo": tipo, "actor_id": actor, "orden": orden,
                                 "created_at": utc(pedida + timedelta(days=orden - 1), 9 + orden)})


def _pascua_lunes(anio: int) -> date:
    return pascua(anio) + timedelta(days=1)


class _Imputaciones:
    """Horas por persona y día laborable a sus proyectos (o a la estructura interna)."""

    def __init__(self, db, ctx, r: Recuento, festivos: set, ausentes: dict):
        self.db, self.ctx, self.r, self.rng = db, ctx, r, ctx.rng
        self.festivos, self.ausentes = festivos, ausentes
        self.pendientes: list[dict] = []
        self.partes: list[dict] = []
        self.mes_actual = ctx.hoy.replace(day=1)

    def sembrar(self, personas) -> None:
        self.estructura = self._proyecto_estructura()
        self.equipos = self._equipos()
        self.tareas = self._tareas()
        self.coste = self._costes()
        for p in personas:
            self._persona(p)
        self._volcar(final=True)
        self.r.insertar(M("timesheets"), self.partes)

    def _proyecto_estructura(self) -> str:
        P = M("projects")
        pid = self.db.execute(select(P.id).where(P.organization_id == self.ctx.org_id,
                                                 P.code == CODIGO_ESTRUCTURA)).scalar()
        if pid:
            return pid
        return self.r.insertar(P, [{
            "code": CODIGO_ESTRUCTURA, "name": "Estructura, gestión interna y formación", "project_type": "internal",
            "status": "active", "risk_level": "low", "is_billable": False, "billing_type": "time_material",
            "currency": "EUR", "start_date": self.ctx.inicio, "is_active": True, "version": 1,
            "description": "Horas no asignadas a proyecto: gestión, preventa, formación y disponibilidad",
            "created_at": utc(self.ctx.inicio)}])[0]

    def _equipos(self) -> dict:
        PM, P = M("project_members"), M("projects")
        filas = self.db.execute(select(PM.user_id, PM.project_id, PM.start_date, PM.end_date, PM.allocation_pct,
                                       P.is_billable, P.end_date_real, P.end_date_planned, P.status)
                                .join(P, P.id == PM.project_id).where(PM.organization_id == self.ctx.org_id)).all()
        equipos = defaultdict(list)
        for f in filas:
            if f.status == "planning" or f.start_date is None:
                continue
            fin = f.end_date or f.end_date_real or (self.ctx.hoy if f.status in ("active", "on_hold", "paused")
                                                    else f.end_date_planned) or self.ctx.hoy
            equipos[f.user_id].append((f.start_date, fin, f.project_id, bool(f.is_billable), f.allocation_pct or 50))
        return equipos

    def _tareas(self) -> dict:
        T = M("tasks")
        tareas = defaultdict(list)
        for t in self.db.execute(select(T.id, T.project_id, T.assignee_id, T.start_date, T.due_date)
                                 .where(T.organization_id == self.ctx.org_id, T.start_date.isnot(None))):
            tareas[(t.project_id, t.assignee_id)].append((t.start_date, t.due_date or t.start_date, t.id))
        for lista in tareas.values():
            lista.sort()
        return tareas

    def _costes(self) -> dict:
        C = M("user_cost_profiles")
        coste = {}
        for f in self.db.execute(select(C.user_id, C.valid_from, C.cost_per_hour, C.currency)
                                 .where(C.organization_id == self.ctx.org_id)):
            coste[(f.user_id, f.valid_from.year)] = en_euros(f.cost_per_hour, f.currency)
        return coste

    def _tarea(self, proyecto: str, usuario: str, d: date):
        lista = self.tareas.get((proyecto, usuario))
        if not lista:
            return None
        i = bisect.bisect_right(lista, (d, date.max, "")) - 1
        return lista[i][2] if i >= 0 and lista[i][1] >= d else lista[max(i, 0)][2]

    def _persona(self, p) -> None:
        if p.rol == "admin" and not p.departamento:
            return
        desde, hasta = max(p.alta, self.ctx.inicio), min(p.baja or self.ctx.hoy, self.ctx.hoy)
        semana: dict | None = None
        for d in self.ctx.fechas_laborables(desde, hasta):
            if semana is None or d - semana["week_start"] >= timedelta(days=7):
                semana = self._nuevo_parte(p, d)
            if d in self.festivos or d in self.ausentes.get(p.id, ()):
                continue
            self._dia(p, d, semana)
        if len(self.pendientes) >= VOLCADO:
            self._volcar()

    def _horas_del_dia(self, p, d: date) -> float:
        base = p.capacidad / 5
        if d.month in (7, 8) and p.capacidad >= 40:
            base = 7.0
        if p.rol == "admin":
            base *= 0.5
        return round(base + self.rng.choice((0, 0, 0, 0.5, -0.5, 1.0)), 1)

    def _dia(self, p, d: date, semana: dict) -> None:
        horas = self._horas_del_dia(p, d)
        activos = [e for e in self.equipos.get(p.id, ()) if e[0] <= d <= e[1]]
        if not activos:
            reparto = [(self.estructura, False, horas)]
        elif len(activos) == 1:
            reparto = [(activos[0][2], activos[0][3], horas)]
        else:
            a, b = self.rng.choices(activos, weights=[e[4] for e in activos], k=2)
            parte = round(horas * self.rng.choice((0.5, 0.6, 0.75)) * 2) / 2
            reparto = [(a[2], a[3], parte), (b[2], b[3], round(horas - parte, 1))]
        for proyecto, facturable, h in reparto:
            if h > 0:
                self._fila(p, d, proyecto, facturable, h, semana)

    def _fila(self, p, d: date, proyecto: str, facturable: bool, h: float, semana: dict) -> None:
        coste = self.coste.get((p.id, d.year), p.coste_hora)
        aprobada = d < self.ctx.hoy - timedelta(days=14)
        self.pendientes.append({
            "user_id": p.id, "task_id": self._tarea(proyecto, p.id, d), "project_id": proyecto, "date": d,
            "hours": h, "hourly_rate_snapshot": coste, "cost_amount": round(coste * h, 2),
            "description": "Trabajo en tareas del proyecto" if facturable else "Gestión interna, preventa o formación",
            "is_approved": aprobada, "approved_by": p.manager_id if aprobada else None,
            "approved_at": utc(d + timedelta(days=7), 10) if aprobada else None, "is_billable": facturable,
            "work_type": "billable" if facturable else "internal", "is_invoiced": facturable and d < self.mes_actual,
            "is_active": True, "created_at": utc(d, 18)})
        semana["total_hours"] += h
        semana["billable_hours"] += h if facturable else 0.0
        semana["total_cost"] = round(semana["total_cost"] + coste * h, 2)

    def _nuevo_parte(self, p, d: date) -> dict:
        lunes = d - timedelta(days=d.weekday())
        domingo = lunes + timedelta(days=6)
        hoy = self.ctx.hoy
        estado = "approved" if domingo < hoy - timedelta(days=14) else ("submitted" if domingo < hoy else "draft")
        parte = {"user_id": p.id, "week_start": lunes, "week_end": domingo, "status": estado, "is_active": True,
                 "total_hours": 0.0, "billable_hours": 0.0, "total_cost": 0.0,
                 "submitted_at": utc(domingo - timedelta(days=2), 17) if estado != "draft" else None,
                 "reviewed_by": p.manager_id if estado == "approved" else None,
                 "reviewed_at": utc(domingo + timedelta(days=3)) if estado == "approved" else None,
                 "created_at": utc(lunes)}
        self.partes.append(parte)
        return parte

    def _volcar(self, final: bool = False) -> None:
        if self.pendientes:
            self.r.insertar(M("imputations"), self.pendientes)
            self.pendientes = []


def _horas_extra(db, ctx, r: Recuento, personas, tipos: dict) -> None:
    rng = ctx.rng
    PM = M("project_members")
    proyectos = defaultdict(list)
    for u, pid in db.execute(select(PM.user_id, PM.project_id).where(PM.organization_id == ctx.org_id)):
        proyectos[u].append(pid)
    C = M("config_horas_extra")
    if db.execute(select(func.count()).select_from(C).where(C.organization_id == ctx.org_id)).scalar() == 0:
        r.insertar(C, [{"activo": True, "control_imputacion": "avisar", "tolerancia_minutos": 15,
                        "compensaciones": js(["pago", "bolsa"]), "compensacion_por_defecto": "bolsa",
                        "tipo_bolsa_id": tipos.get("bolsa_horas"), "pedir_en_nombre": True, "exigir_motivo": True}])
    peticiones, eventos, movimientos = [], [], []
    for p in personas:
        if p.departamento not in ("Soporte y Service Desk", "Infraestructura", "Backend", "Ciberseguridad", "Gestion"):
            continue
        for anio in range(max(p.alta, ctx.inicio).year, (p.baja or ctx.hoy).year + 1):
            for _ in range(rng.choice((0, 1, 2, 3, 4, 6))):
                _peticion(ctx, p, anio, proyectos.get(p.id), tipos, peticiones, eventos, movimientos)
    ids = r.insertar(M("peticiones_de_horas_extra"), peticiones)
    for ev in eventos:
        ev["peticion_id"] = ids[ev.pop("_n")]
    for m in movimientos:
        m["referencia"] = f"horas_extra:{ids[m.pop('_n')]}"
    r.insertar(M("eventos_de_horas_extra"), eventos)
    r.insertar(M("movimientos_de_saldo"), movimientos)
    deps = {p.departamento for p in personas if p.departamento}
    r.insertar(M("presupuestos_de_horas_extra"), [
        {"ambito": "departamento", "valor": dep, "periodo": "anual", "anio": anio, "horas": float(rng.choice((80, 120, 200))),
         "nota": f"Tope anual {anio}", "activo": anio == ctx.hoy.year}
        for dep in sorted(deps) for anio in range(ctx.inicio.year, ctx.hoy.year + 1)])


def _peticion(ctx, p, anio, proyectos, tipos, peticiones, eventos, movimientos) -> None:
    rng = ctx.rng
    d = ctx.fecha(max(date(anio, 1, 1), p.alta, ctx.inicio), min(date(anio, 12, 31), p.baja or ctx.hoy, ctx.hoy))
    tipo = "laborable" if d.weekday() < 5 else rng.choice(["festivo", "guardia"])
    horas = float(rng.choice((1.5, 2, 2, 3, 4, 6)))
    estado = "pendiente" if d > ctx.hoy - timedelta(days=10) else rng.choices(
        ["aprobada", "rechazada", "cancelada"], weights=[84, 11, 5])[0]
    compensacion = rng.choice(["pago", "bolsa"])
    factor = 1.75 if tipo != "laborable" else 1.25
    n = len(peticiones)
    peticiones.append({
        "user_id": p.id, "solicitante_id": p.id, "origen": rng.choice(["previa", "posterior"]), "tipo": tipo,
        "clase_dia": "laborable" if d.weekday() < 5 else "no_laborable", "fecha": d, "hora_inicio": time(18, 0),
        "hora_fin": time(min(23, 18 + int(horas)), 30 if horas % 1 else 0), "horas": horas,
        "horas_autorizadas": horas if estado == "aprobada" else None,
        "motivo": rng.choice(["Despliegue en producción fuera de horario", "Incidencia crítica del cliente",
                              "Cierre de entrega comprometida", "Guardia de fin de semana"]),
        "project_id": rng.choice(proyectos) if proyectos else None, "compensacion": compensacion, "factor": factor,
        "estado": estado, "decidido_por": p.manager_id if estado in ("aprobada", "rechazada") else None,
        "decidido_en": utc(d + timedelta(days=2)) if estado in ("aprobada", "rechazada") else None,
        "motivo_rechazo": "No estaba autorizada previamente" if estado == "rechazada" else None,
        "liquidada_en": utc(d.replace(day=28)) if estado == "aprobada" and compensacion == "pago" else None,
        "liquidada_por": p.manager_id if estado == "aprobada" and compensacion == "pago" else None,
        "referencia_pago": f"NOM-{d.year}-{d.month:02d}" if estado == "aprobada" and compensacion == "pago" else None,
        "created_at": utc(d, 17), "updated_at": utc(d + timedelta(days=2))})
    final = {"aprobada": "aprobada", "rechazada": "rechazada", "cancelada": "cancelada"}.get(estado)
    for k, t in enumerate(["creada", "en_aprobacion"] + ([final] if final else [])):
        eventos.append({"_n": n, "tipo": t, "actor_id": p.id if k == 0 else p.manager_id, "created_at": utc(d, 17 + k)})
    if estado == "aprobada" and compensacion == "bolsa" and tipos.get("bolsa_horas"):
        eventos.append({"_n": n, "tipo": "compensada_bolsa", "actor_id": None, "created_at": utc(d + timedelta(days=3))})
        movimientos.append({"_n": n, "user_id": p.id, "saldo_clave": tipos["bolsa_horas"], "fecha": d,
                            "cantidad": round(horas * factor, 2), "unidad": "horas", "origen": "manual",
                            "caduca": d + timedelta(days=365), "nota": "Horas extra compensadas en bolsa",
                            "created_by": p.manager_id})


def _desarrollo(db, ctx, r: Recuento, personas) -> None:
    rng = ctx.rng
    ciclos = []
    for anio in range(ctx.inicio.year + 1, ctx.hoy.year + 1):
        estado = "closed" if anio < ctx.hoy.year else "active"
        ciclos.append((anio, estado))
    ids = r.insertar(M("review_cycles"), [
        {"name": f"Evaluación del desempeño {anio}", "description": "Autoevaluación y evaluación del responsable",
         "start_date": date(anio, 11, 15), "end_date": date(anio, 12, 31), "status": estado, "is_active": True,
         "include_self": True, "include_peers": anio >= ctx.inicio.year + 5, "include_manager": True,
         "created_at": utc(date(anio, 11, 1))} for anio, estado in ciclos])
    evaluaciones, planes = [], []
    for (anio, estado), cid in zip(ciclos, ids, strict=True):
        d = date(anio, 12, 1)
        for p in personas:
            if p.activa_en(d) and p.manager_id and p.alta < date(anio, 9, 1):
                _evaluacion(rng, p, cid, (anio, ctx.hoy.year), estado, evaluaciones, planes)
    r.insertar(M("performance_reviews"), evaluaciones)
    r.insertar(M("development_plans"), planes)
    cursos = r.insertar(M("training_courses"), [
        {"title": t, "description": f"Curso de {t.lower()}", "provider": rng.choice(["Interno", "Udemy Business",
                                                                                     "Coursera", "Escuela externa"]),
         "category": c, "duration_h": float(h), "cost": float(0 if c == "Obligatoria" else rng.choice((150, 300, 600, 1200))),
         "is_active": True, "created_at": utc(ctx.inicio)} for t, c, h in CURSOS])
    inscripciones = []
    for p in personas:
        for _ in range(rng.randint(1, 2 + (p.baja or ctx.hoy).year - max(p.alta, ctx.inicio).year)):
            ini = ctx.fecha(max(p.alta, ctx.inicio), p.baja or ctx.hoy)
            fin = ini + timedelta(days=rng.randint(7, 60))
            estado = "completed" if fin < ctx.hoy else rng.choice(["in_progress", "planned"])
            if rng.random() < 0.05:
                estado = "cancelled"
            inscripciones.append({"course_id": rng.choice(cursos), "user_id": p.id, "status": estado, "start_date": ini,
                                  "end_date": fin, "score": round(rng.uniform(6, 10), 1) if estado == "completed" else None,
                                  "created_at": utc(ini - timedelta(days=5))})
    r.insertar(M("training_enrollments"), inscripciones)


def _evaluacion(rng, p, ciclo: str, anios: tuple, estado: str, evaluaciones: list, planes: list) -> None:
    anio, anio_hoy = anios
    def nota():
        return round(rng.uniform(2.6, 5.0), 1)
    base = {"cycle_id": ciclo, "reviewee_id": p.id, "status": "approved" if estado == "closed" else "pending"}
    gestor = {**base, "reviewer_id": p.manager_id, "review_type": "manager", "score_quality": nota(),
              "score_delivery": nota(), "score_teamwork": nota(), "score_leadership": nota(), "score_innovation": nota(),
              "strengths": "Compromiso con el cliente y calidad del trabajo", "improvements": "Delegar y documentar más",
              "goals_next": "Liderar una entrega completa el año que viene",
              "submitted_at": utc(date(anio, 12, 15)) if estado == "closed" else None, "created_at": utc(date(anio, 11, 15))}
    gestor["score_overall"] = round(sum(gestor[k] for k in gestor if k.startswith("score_")) / 5, 2)
    evaluaciones.append(gestor)
    if rng.random() < 0.7:
        evaluaciones.append({**gestor, "reviewer_id": p.id, "review_type": "self",
                             "score_overall": min(5.0, gestor["score_overall"] + 0.3)})
    if rng.random() < 0.35:
        planes.append({"subject_id": p.id, "cycle_id": ciclo, "title": f"Plan de desarrollo {anio + 1}",
                       "summary": "Certificación técnica, mentoría y rotación por un proyecto con cliente nuevo",
                       "status": "completed" if anio + 1 < anio_hoy else "active", "is_active": True,
                       "target_date": date(anio + 1, 12, 31), "next_review_at": date(anio + 1, 6, 30),
                       "created_by": p.manager_id, "created_at": utc(date(anio, 12, 20))})
