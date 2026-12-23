"""Historia · proyectos completos: ningún proyecto de la demo se ve a medias.

ORDEN 980 (tras la cobertura de personas, 960, y `p90_completar`, 970, que crea proyectos para los clientes
que no tenían; antes del relleno, 999); `SIEMPRE`: busca por
consulta TODOS los proyectos de la empresa demo (los de la historia, los del seed base, los de
`seed_full_data` y los de cualquier otro módulo) y a cada uno le completa SOLO lo que le falte:

- equipo con roles, fases, volumen de tareas acorde a sus horas (cientos en los grandes), hitos,
  dependencias, épicas (todas las tareas en alguna), sprints bisemanales si es ágil
  (`_completitud.TIPOS_AGILES`; las tareas nuevas entran en el sprint de su fecha);
- entregables y UAT (sesión con guion, incidencias y firma) y casos de aceptación internos;
- riesgos, peticiones de cambio con su aprobación, presupuesto del proyecto con partidas y su
  aprobación;
- carpeta del proyecto en el gestor documental con su documentación (acta de constitución, plan,
  actas de seguimiento, informes de estado, especificaciones, actas de aceptación con revisión y
  cierre), versiones y enlace a la ficha;
- imputaciones del equipo, comentarios en hilo en las tareas y actividad (registro de cambios).

Idempotente por sí mismo: lo que ya existe no se toca. Al final MIDE y escribe cuántos proyectos
quedan sin épicas, tareas, documentos, imputaciones o flujos (deben ser 0).
"""
from __future__ import annotations

import hashlib
from datetime import date, timedelta

from sqlalchemy import text

from app.db.seed_parts.historia._completitud import TIPOS_AGILES
from app.db.seed_parts.historia._util_b import Lote, Recuento, plantilla, utc
from app.db.seed_parts.historia.p30_clientes_proyectos import (
    FASES, OBJETOS, TIPOS, _estado_entregable, _estado_fase, _estado_tarea, _Generador, _Proyecto, _tarea, _Uat)
from app.db.seed_parts.historia.p50_aprobaciones_bpm import _Bandeja
from app.db.seed_parts.historia.p60_flujos_tardios import _cargar_flujos

ORDEN = 980
SIEMPRE = True

#: Tareas por proyecto: una cada `HORAS_POR_TAREA` horas presupuestadas, entre el mínimo y el máximo.
HORAS_POR_TAREA, TAREAS_MIN, TAREAS_MAX = 12, 25, 300
#: clave → (es, en, zh, requiere aprobación).
TIPOS_DOC = {
    "proyecto_acta_constitucion": ("Acta de constitución", "Project charter", "项目章程", False),
    "proyecto_plan": ("Plan de proyecto", "Project plan", "项目计划", False),
    "proyecto_acta_reunion": ("Acta de reunión de seguimiento", "Follow-up meeting minutes", "跟进会议纪要", False),
    "proyecto_informe_estado": ("Informe de estado", "Status report", "状态报告", False),
    "proyecto_especificacion": ("Especificación funcional", "Functional specification", "功能规格", False),
    "proyecto_acta_aceptacion": ("Acta de aceptación", "Acceptance certificate", "验收证书", True),
    "proyecto_informe_cierre": ("Informe de cierre", "Closure report", "结项报告", True),
}
ESTADO_CAMBIO = {"approved": "approved", "implemented": "approved", "rejected": "rejected",
                 "submitted": "pending", "under_review": "pending"}
ORDEN_TABLAS = ["documentos_tipos", "client_users", "client_user_projects", "project_members", "project_phases",
                "project_milestones", "tasks", "task_dependencies", "epics", "epic_tasks", "epic_dependencies",
                "sprints", "sprint_tasks", "sprint_retro_notes", "deliverables", "uat_sessions", "uat_test_cases",
                "uat_issues", "uat_cases", "risks", "change_requests", "budgets", "budget_lines", "documents",
                "document_versions", "documentos_enlaces", "imputations", "threaded_comments",
                "project_changelog_entries", "approval_requests", "approval_request_steps", "approval_decisions"]

#: Lo que ya tiene cada proyecto: nombre → SQL `(project_id, filas)` de la empresa `:o`.
YA = {
    "miembros": "SELECT project_id, count(*) FROM project_members WHERE organization_id = :o GROUP BY 1",
    "hitos": "SELECT project_id, count(*) FROM project_milestones WHERE organization_id = :o GROUP BY 1",
    "dependencias": ("SELECT t.project_id, count(*) FROM task_dependencies d JOIN tasks t ON t.id = d.successor_id "
                     "WHERE d.organization_id = :o GROUP BY 1"),
    "entregables": "SELECT project_id, count(*) FROM deliverables WHERE organization_id = :o GROUP BY 1",
    "uat": "SELECT project_id, count(*) FROM uat_sessions WHERE organization_id = :o GROUP BY 1",
    "riesgos": "SELECT project_id, count(*) FROM risks WHERE organization_id = :o GROUP BY 1",
    "flujos": ("SELECT c.project_id, count(*) FROM approval_requests r JOIN change_requests c ON c.id = r.entity_id "
               "WHERE r.entity_type = 'change_request' AND r.organization_id = :o GROUP BY 1"),
    "cambios": "SELECT project_id, count(*) FROM change_requests WHERE organization_id = :o GROUP BY 1",
    # La documentación del ciclo de vida (los tipos `proyecto_*` de aquí), no cualquier adjunto suelto.
    "documentos": ("SELECT e.entidad_id, count(*) FROM documentos_enlaces e JOIN documents d ON d.id = e.documento_id "
                   "JOIN documentos_tipos t ON t.id = d.tipo_id WHERE e.organization_id = :o AND e.entidad = 'project' "
                   "AND t.clave LIKE 'proyecto\\_%' GROUP BY 1"),
    "imputaciones": "SELECT project_id, count(*) FROM imputations WHERE organization_id = :o GROUP BY 1",
    "presupuesto": "SELECT project_id, count(*) FROM budgets WHERE organization_id = :o AND project_id IS NOT NULL GROUP BY 1",
    "comentarios": ("SELECT t.project_id, count(*) FROM threaded_comments c JOIN tasks t ON t.id = c.entity_id "
                    "WHERE c.organization_id = :o AND c.entity_type = 'task' GROUP BY 1"),
    "actividad": "SELECT project_id, count(*) FROM project_changelog_entries WHERE organization_id = :o GROUP BY 1",
}
#: Lo que se mide al final (debe quedar a 0).
MEDIDA = {
    "épicas": "SELECT DISTINCT project_id FROM epics WHERE organization_id = :o",
    "tareas": "SELECT DISTINCT project_id FROM tasks WHERE organization_id = :o",
    "documentos": "SELECT DISTINCT entidad_id FROM documentos_enlaces WHERE organization_id = :o AND entidad = 'project'",
    "imputaciones": "SELECT DISTINCT project_id FROM imputations WHERE organization_id = :o",
    "flujos": YA["flujos"].replace("c.project_id, count(*)", "DISTINCT c.project_id").replace(" GROUP BY 1", ""),
}


def sembrar(db, ctx) -> dict[str, int]:
    r, lote = Recuento(db, ctx), Lote()
    personas = plantilla(db, ctx)
    if not personas:
        return {}
    b = _Bandeja(db, ctx, lote, personas)
    if not _cargar_flujos(db, ctx, b):
        print("  historia.p62: no hay flujos de p50; nada que completar")
        return {}
    est = _Estado(db, ctx, lote, personas, b)
    for fila in est.proyectos:
        _Completar(est, fila).generar()
    if est.puntos:
        db.execute(text("UPDATE tasks SET story_points = :sp WHERE id = :i"), est.puntos)
    lote.volcar(r, ORDEN_TABLAS)
    db.flush()
    _medir(db, ctx)
    return r.filas


def _q(db, sql: str, **params) -> list:
    return db.execute(text(sql), params).all()


class _Estado:
    """Todo lo que ya hay en la empresa, cargado de una vez (una consulta por tabla)."""

    def __init__(self, db, ctx, lote: Lote, personas, bandeja: _Bandeja):
        o = ctx.org_id
        self.db, self.ctx, self.lote, self.b = db, ctx, lote, bandeja
        self.g = _Generador(db, ctx, lote, personas)
        self.por_id = {p.id: p for p in personas}
        self.proyectos = _q(db, "SELECT p.id, p.code, p.name, p.project_type, p.status, p.start_date, p.end_date_planned, "
                                "p.end_date_real, p.pm_id, p.client_id, p.budget_hours, p.budget_amount, p.contract_amount, "
                                "p.billing_rate, p.is_billable, p.created_at, c.name AS cliente FROM projects p "
                                "LEFT JOIN clients c ON c.id = p.client_id WHERE p.organization_id = :o ORDER BY p.code", o=o)
        self.ya = {n: {str(k): int(v) for k, v in _q(db, sql, o=o) if k} for n, sql in YA.items()}
        self.miembros = self._agrupar("SELECT project_id, user_id FROM project_members WHERE organization_id = :o")
        self.fases = self._agrupar('SELECT project_id, id, name, start_date, end_date, status FROM project_phases '
                                   'WHERE organization_id = :o ORDER BY project_id, "order"')
        self.tareas = self._agrupar("SELECT project_id, id, phase_id, start_date, due_date, status, story_points "
                                    "FROM tasks WHERE organization_id = :o")
        self.epicas = self._agrupar("SELECT project_id, id FROM epics WHERE organization_id = :o")
        self.sprints = self._agrupar("SELECT project_id, id, start_date, end_date FROM sprints WHERE organization_id = :o")
        self.entregables = self._agrupar("SELECT project_id, id, phase_id FROM deliverables WHERE organization_id = :o")
        self.puntos: list[dict] = []   # story points que se ponen a tareas viejas al meterlas en sprints
        self.codigos = {c for (c,) in _q(db, "SELECT code FROM tasks WHERE organization_id = :o", o=o)}
        self._portal(o)
        self.cliente_interno = (_q(db, "SELECT id, name FROM clients WHERE organization_id = :o "
                                       "ORDER BY (kind = 'interno') DESC, name LIMIT 1", o=o) or [None])[0]
        self.tipos_doc = self._tipos_doc(o)
        self.admin = (_q(db, "SELECT id FROM users WHERE organization_id = :o AND username = 'admin'", o=o) or [[None]])[0][0]

    def _agrupar(self, sql: str) -> dict[str, list]:
        out: dict[str, list] = {}
        for f in _q(self.db, sql, o=self.ctx.org_id):
            out.setdefault(str(f[0]), []).append(f)
        return out

    def _portal(self, o: str) -> None:
        for uid, cid in _q(self.db, "SELECT id, client_org_id FROM client_users WHERE organization_id = :o", o=o):
            self.g.portal.setdefault(str(cid), [uid])
        self.g.portal_proyectos = {(u, p) for u, p in _q(
            self.db, "SELECT cup.client_user_id, cup.project_id FROM client_user_projects cup JOIN client_users u ON u.id = cup.client_user_id WHERE u.organization_id = :o", o=o)}

    def _tipos_doc(self, o: str) -> dict[str, str]:
        ya = dict(_q(self.db, "SELECT clave, id FROM documentos_tipos WHERE organization_id = :o", o=o))
        for orden, (clave, (es, en, zh, aprobar)) in enumerate(TIPOS_DOC.items()):
            if clave not in ya:
                ya[clave] = self.lote.add("documentos_tipos", clave=clave, nombres={"es": es, "en": en, "zh": zh},
                                          clasificacion_minima="interno", requiere_aprobacion=aprobar, activo=True,
                                          revision_meses=12 if clave == "proyecto_plan" else None, orden=100 + orden,
                                          modulo="proyectos", created_at=utc(self.ctx.inicio))
        return ya


class _Completar:
    """Completa un proyecto: solo lo que le falta."""

    def __init__(self, est: _Estado, f):
        self.est, self.f, self.rng, self.hoy = est, f, est.ctx.rng, est.ctx.hoy
        self.pid = str(f.id)
        self.ya = {n: est.ya[n].get(self.pid, 0) for n in YA}
        self.pr = _Proyecto(est.g, self._p(f))
        self.p = self.pr.p
        self.nuevas: list[dict] = []

    def _p(self, f) -> dict:
        est = self.est
        tipo = str(getattr(f.project_type, "value", f.project_type))
        inicio = f.start_date or (f.created_at.date() if f.created_at else self.hoy - timedelta(days=180))
        fin = f.end_date_real or f.end_date_planned or inicio + timedelta(days=180)
        fin = max(fin, inicio + timedelta(days=21))
        miembros = [est.por_id[m.user_id] for m in est.miembros.get(str(f.id), []) if m.user_id in est.por_id]
        pm = est.por_id.get(f.pm_id) or (miembros[0] if miembros else est.g.uno(inicio))
        cliente = {"id": f.client_id, "nombre": f.cliente} if f.client_id else (
            {"id": est.cliente_interno.id, "nombre": est.cliente_interno.name} if est.cliente_interno else None)
        horas = float(f.budget_hours or 400)
        return {"id": str(f.id), "codigo": f.code, "nombre": f.name, "tipo": tipo if tipo in TIPOS else "internal",
                "tipo_real": tipo, "estado": str(getattr(f.status, "value", f.status)), "inicio": inicio, "fin": fin,
                "fin_plan": f.end_date_planned or fin, "pm": pm, "horas": horas,
                "importe": float(f.contract_amount or f.budget_amount or 0) or None, "tarifa": float(f.billing_rate or 0),
                "facturable": bool(f.is_billable), "cliente": cliente, "agil": tipo in TIPOS_AGILES, "miembros": miembros}

    def generar(self) -> None:
        self._equipo()
        self._fases()
        self._volumen()
        self._planificacion()
        self._agil()
        self._aceptacion()
        self._gobierno()
        if not self.ya["documentos"]:
            _Documentos(self).generar()
        if not self.ya["imputaciones"]:
            self._imputaciones()
        if not self.ya["comentarios"]:
            self._comentarios()
        if not self.ya["actividad"]:
            self._actividad()

    # ── equipo, fases y tareas ───────────────────────────────────────────────
    def _equipo(self) -> None:
        if self.ya["miembros"] and self.p["miembros"]:
            self.pr.miembros = self.p["miembros"]
            return
        self.pr._equipo()

    def _fases(self) -> None:
        p, est = self.p, self.est
        for f in est.fases.get(self.pid, []):
            ini, fin = f.start_date or p["inicio"], f.end_date or p["fin"]
            fase = {"id": f.id, "nombre": f.name, "ini": ini, "fin": max(fin, ini + timedelta(days=4)),
                    "estado": str(getattr(f.status, "value", f.status)), "tareas": [], "hito": None}
            self.pr.fases.append(fase)
        if not self.pr.fases:
            self._fases_nuevas()
        por_fase = {x["id"]: x for x in self.pr.fases}
        for t in est.tareas.get(self.pid, []):
            ini = t.start_date or p["inicio"]
            d = {"id": t.id, "ini": ini, "fin": t.due_date or ini, "estado": str(getattr(t.status, "value", t.status)),
                 "puntos": t.story_points}
            self.pr.tareas.append(d)
            por_fase.get(t.phase_id, self.pr.fases[0])["tareas"].append(d)

    def _fases_nuevas(self) -> None:
        p = self.p
        nombres = FASES[p["tipo"]]
        dur = (p["fin"] - p["inicio"]) / len(nombres)
        for i, nombre in enumerate(nombres):
            ini, fin = p["inicio"] + dur * i, p["inicio"] + dur * (i + 1)
            estado = _estado_fase(p["estado"], ini, fin, self.hoy)
            fid = self.pr.add("project_phases", project_id=p["id"], name=nombre, order=i, is_active=True,
                              budget_hours=round(p["horas"] / len(nombres), 1), start_date=ini, end_date=fin,
                              status=estado, created_at=utc(p["inicio"]))
            self.pr.fases.append({"id": fid, "nombre": nombre, "ini": ini, "fin": fin, "estado": estado,
                                  "tareas": [], "hito": None})

    def _volumen(self) -> None:
        objetivo = min(TAREAS_MAX, max(TAREAS_MIN, int(self.p["horas"] / HORAS_POR_TAREA)))
        faltan = objetivo - len(self.pr.tareas)
        fases = self.pr.fases
        for i in range(max(0, faltan)):
            self._tarea(fases[i % len(fases)])

    def _codigo(self) -> str:
        est, base = self.est, self.p["codigo"].replace("PRJ-", "")
        n = len(self.pr.tareas) + 1
        while f"TSK-{base}-{n:03d}" in est.codigos:
            n += 1
        est.codigos.add(f"TSK-{base}-{n:03d}")
        return f"TSK-{base}-{n:03d}"

    def _tarea(self, fase: dict) -> None:
        p, rng = self.p, self.rng
        ini = self.est.g.entre(fase["ini"], fase["fin"] - timedelta(days=3))
        fin = min(ini + timedelta(days=rng.randint(3, 15)), max(fase["fin"], ini))
        estado = _estado_tarea(rng, p["estado"], ini, fin, self.hoy)
        hecho = estado == "done"
        puntos = rng.choice((1, 2, 3, 5, 8, 13)) if p["agil"] else None
        tid = self.pr.add(
            "tasks", code=self._codigo(), project_id=p["id"], phase_id=fase["id"], title=_tarea(rng),
            description="Detalle y criterios en la ficha de la tarea",
            acceptance_criteria="Revisado por el responsable y sin incidencias abiertas",
            assignee_id=rng.choice(self.pr.miembros).id, reporter_id=p["pm"].id, status=estado,
            priority=rng.choices(["critical", "high", "medium", "low"], weights=[5, 25, 50, 20])[0],
            estimated_hours=float(rng.choice((4, 8, 12, 16, 24, 32, 40))), story_points=puntos,
            issue_type=rng.choices(["story", "task", "bug"], weights=[50, 35, 15])[0] if p["agil"] else "task",
            start_date=ini, due_date=fin, started_at=utc(ini, 9) if estado not in ("backlog", "todo") else None,
            completed_at=utc(fin, 17) if hecho else None,
            progress_pct=100.0 if hecho else (50.0 if estado in ("in_progress", "in_review") else 0.0),
            blocked_reason="A la espera de datos del cliente" if estado == "blocked" else None, is_active=True,
            created_at=utc(fase["ini"]), updated_at=utc(min(fin, self.hoy)), created_by=p["pm"].id, version=1)
        t = {"id": tid, "ini": ini, "fin": fin, "estado": estado, "puntos": puntos}
        fase["tareas"].append(t)
        self.pr.tareas.append(t)
        self.nuevas.append(t)

    # ── hitos, dependencias, épicas y sprints ────────────────────────────────
    def _planificacion(self) -> None:
        if not self.ya["hitos"]:
            for i, fase in enumerate(self.pr.fases):
                self.pr._hito(fase, i, len(self.pr.fases))
        if not self.ya["dependencias"]:
            self.pr._dependencias()
        epicas = [e.id for e in self.est.epicas.get(self.pid, [])]
        if not epicas:
            self.pr._epicas()
            return
        for t in self.nuevas:
            self.pr.add("epic_tasks", epic_id=self.rng.choice(epicas), task_id=t["id"], is_active=True)

    def _agil(self) -> None:
        sprints = self.est.sprints.get(self.pid, [])
        if not sprints:
            if self.p["agil"]:
                for t in self.pr.tareas:
                    if not t["puntos"]:
                        t["puntos"] = self.rng.choice((1, 2, 3, 5, 8))
                        self.est.puntos.append({"i": t["id"], "sp": t["puntos"]})
                self.pr._sprints()
            return
        for t in self.nuevas:
            s = next((s for s in sprints if s.start_date and s.end_date and s.start_date <= t["fin"] <= s.end_date), None)
            if s is not None:
                self.pr.add("sprint_tasks", sprint_id=s.id, task_id=t["id"], is_active=True, backlog_order=999,
                            added_at=utc(s.start_date, 10))

    # ── entregables y UAT ────────────────────────────────────────────────────
    def _aceptacion(self) -> None:
        por_fase = {e.phase_id: e.id for e in self.est.entregables.get(self.pid, [])}
        if not self.ya["entregables"]:
            por_fase = self._entregables()
        if self.ya["uat"] or not self.p["cliente"]:
            return
        fases = [f for f in self.pr.fases if f["estado"] not in ("planning", "cancelled")] or self.pr.fases[:1]
        cualquiera = next(iter(por_fase.values()), None)
        for fase in fases[-2:]:
            _Uat(self.pr, por_fase.get(fase["id"], cualquiera), fase).generar()
        self.pr._casos_internos()

    def _entregables(self) -> dict:
        p, out = self.p, {}
        for i, fase in enumerate(self.pr.fases):
            estado = _estado_entregable(fase["estado"], self.rng)
            out[fase["id"]] = self.pr.add(
                "deliverables", code=f"DEL-{p['codigo'][4:]}-{i + 1}", project_id=p["id"], phase_id=fase["id"],
                name=f"Entregable · {fase['nombre']}", format=self.rng.choice(["Documento", "Software", "Informe"]),
                status=estado, planned_date=fase["fin"],
                delivered_date=fase["fin"] if estado in ("delivered", "accepted", "rejected") else None,
                accepted_date=fase["fin"] + timedelta(days=5) if estado == "accepted" else None,
                owner_id=p["pm"].id, delivered_by=p["pm"].id if estado != "planned" else None,
                milestone_id=fase.get("hito"), billing_pct=round(100 / len(self.pr.fases), 1), sort_order=i,
                acceptance_criteria="Validado en UAT por el usuario clave", is_active=True,
                rejection_reason="No cumple el criterio de rendimiento" if estado == "rejected" else None,
                created_at=utc(p["inicio"]))
        return out

    # ── riesgos, cambios con su aprobación y presupuesto ─────────────────────
    def _gobierno(self) -> None:
        if not self.ya["riesgos"]:
            self.pr._riesgos_y_cambios()
        if not self.ya["flujos"]:
            for k in range(self.rng.randint(1, 3)):
                self._cambio(self.ya["cambios"] + 10 + k)
        if not self.ya["presupuesto"]:
            self._presupuesto()

    def _momento(self) -> date:
        p = self.p
        return self.est.g.entre(min(p["inicio"], self.hoy), min(p["fin"], self.hoy))

    def _cambio(self, k: int) -> None:
        p, rng = self.p, self.rng
        pedido = self._momento()
        terminado = p["estado"] in ("completed", "closed", "cancelled") or pedido < self.hoy - timedelta(days=60)
        estado = rng.choice(["approved", "implemented", "rejected"]) if terminado else \
            rng.choice(["submitted", "under_review", "approved"])
        aprobado = estado in ("approved", "implemented")
        objeto = rng.choice(OBJETOS)
        cid = self.pr.add(
            "change_requests", code=f"CR-{p['codigo'][4:]}-{k}", project_id=p["id"], title=f"Ampliación: {objeto}",
            description="Se pide ampliar el alcance", justification="Nueva necesidad de negocio detectada en el seguimiento",
            impact=rng.choice(["low", "medium", "high"]), cost_impact=float(rng.choice((1500, 4000, 9000, 15000))),
            schedule_impact_days=rng.randint(0, 25), status=estado, is_active=True, requested_by=p["pm"].id,
            reviewed_by=p["pm"].id, approved_by=p["pm"].id if aprobado else None, submitted_at=pedido,
            reviewed_at=pedido + timedelta(days=4), approved_at=pedido + timedelta(days=7) if aprobado else None,
            implemented_at=pedido + timedelta(days=30) if estado == "implemented" else None, created_at=utc(pedido))
        self.est.b.solicitud("change_request", cid, f"Cambio {p['codigo']} · {objeto} · {pedido:%d/%m/%Y}", p["pm"].id,
                             pedido, ESTADO_CAMBIO[estado], {"proyecto": p["codigo"]}, pm=p["pm"].id)

    def _presupuesto(self) -> None:
        p, rng = self.p, self.rng
        creado = p["inicio"] - timedelta(days=15)
        estado = "aprobado" if p["inicio"] <= self.hoy else rng.choice(["borrador", "enviado", "aprobado"])
        lineas = [("personal", m, round(p["horas"] / len(self.pr.miembros), 1)) for m in self.pr.miembros]
        extra = {"licencias": 1500.0, "viajes": 2500.0, "subcontratacion": 0.0, "otros": 1000.0}
        if rng.random() < 0.3:
            extra["subcontratacion"] = float(rng.choice((8000, 15000, 30000)))
        total = sum(m.coste_hora * h for _, m, h in lineas) + sum(extra.values())
        bid = self.pr.add(
            "budgets", name=f"Presupuesto {p['codigo']}", year=p["inicio"].year, project_id=p["id"],
            total_amount=round(total, 2), currency="EUR", ambito="proyecto", cliente_id=p["cliente"]["id"] if p["cliente"] else None,
            tipo_proyecto=p["tipo_real"], periodo_desde=p["inicio"], periodo_hasta=p["fin"], version=1, estado=estado,
            is_approved=estado == "aprobado", approved_by=p["pm"].manager_id if estado == "aprobado" else None,
            approved_at=utc(creado + timedelta(days=5)) if estado == "aprobado" else None, created_by=p["pm"].id,
            responsable_id=p["pm"].id, escenario="base", techo=round(total * 1.1, -2), created_at=utc(creado))
        for tipo, m, horas in lineas:
            self.pr.add("budget_lines", budget_id=bid, tipo=tipo, descripcion=f"Dedicación de {m.nombre}", user_id=m.id,
                        perfil=m.grado, horas=horas, coste_hora=round(m.coste_hora, 2), importe=round(m.coste_hora * horas, 2),
                        sentido="gasto", naturaleza="opex", created_at=utc(creado))
        for tipo, importe in extra.items():
            if importe:
                self.pr.add("budget_lines", budget_id=bid, tipo=tipo, descripcion=tipo.capitalize(), importe=importe,
                            sentido="gasto", naturaleza="opex", created_at=utc(creado))
        estado_ap = {"aprobado": "approved", "enviado": "pending"}.get(estado)
        if estado_ap:
            self.est.b.solicitud("budget", bid, f"Presupuesto {p['codigo']} · {total:,.0f} €", p["pm"].id, creado,
                                 estado_ap, {"proyecto": p["codigo"], "importe": round(total, 2)}, pm=p["pm"].id)

    # ── imputaciones, comentarios y actividad ────────────────────────────────
    def _ventana(self) -> tuple[date, date]:
        p = self.p
        if p["inicio"] > self.hoy:
            return self.hoy - timedelta(days=30), self.hoy
        return p["inicio"], min(p["fin"], self.hoy)

    def _imputaciones(self) -> None:
        p, rng = self.p, self.rng
        desde, hasta = self._ventana()
        dias = self.est.ctx.fechas_laborables(desde, hasta) or [hasta]
        tareas = self.pr.tareas or [None]
        for _ in range(int(min(p["horas"], 3000) / 6) + 5):
            m, d = rng.choice(self.pr.miembros), rng.choice(dias)
            if not m.activa_en(d):
                continue
            horas = float(rng.choice((2, 4, 6, 8)))
            t = rng.choice(tareas)
            self.pr.add("imputations", user_id=m.id, task_id=t["id"] if t else None, project_id=p["id"], date=d,
                        hours=horas, hourly_rate_snapshot=round(p["tarifa"] or m.tarifa, 2),
                        cost_amount=round(m.coste_hora * horas, 2), description=f"Trabajo en {p['codigo']}",
                        is_approved=d < self.hoy - timedelta(days=7), approved_by=p["pm"].id if d < self.hoy - timedelta(days=7) else None,
                        approved_at=utc(d + timedelta(days=7)) if d < self.hoy - timedelta(days=7) else None,
                        is_billable=p["facturable"], work_type="billable" if p["facturable"] else "internal",
                        is_invoiced=False, is_active=True, created_at=utc(d, 18), updated_at=utc(d, 18))
        self.pr.add("imputations", user_id=p["pm"].id, task_id=None, project_id=p["id"], date=hasta, hours=2.0,
                    hourly_rate_snapshot=round(p["tarifa"] or p["pm"].tarifa, 2), cost_amount=round(p["pm"].coste_hora * 2, 2),
                    description="Seguimiento y coordinación", is_approved=False, is_billable=False, work_type="internal",
                    is_invoiced=False, is_active=True, created_at=utc(hasta, 18), updated_at=utc(hasta, 18))

    def _comentarios(self) -> None:
        rng = self.rng
        tareas = self.pr.tareas
        for t in rng.sample(tareas, max(1, int(len(tareas) * 0.3))):
            cuando = min(t["ini"], self.hoy)
            raiz = self.pr.add("threaded_comments", entity_type="task", entity_id=t["id"], is_active=True,
                               content=rng.choice(COMENTARIOS), is_resolved=t["estado"] == "done",
                               created_by=rng.choice(self.pr.miembros).id, created_at=utc(cuando, 10))
            for k in range(rng.randint(0, 3)):
                self.pr.add("threaded_comments", entity_type="task", entity_id=t["id"], parent_id=raiz, is_active=True,
                            content=rng.choice(RESPUESTAS), is_resolved=False, created_by=rng.choice(self.pr.miembros).id,
                            created_at=utc(cuando, 11 + k))

    def _actividad(self) -> None:
        p, rng = self.p, self.rng
        desde, hasta = self._ventana()
        d, n = desde, 0
        while d <= hasta and n < 60:
            n += 1
            tipo = rng.choices(["feature", "improvement", "bugfix"], weights=[50, 30, 20])[0]
            self.pr.add("project_changelog_entries", project_id=p["id"], version_tag=f"v{1 + n // 12}.{n % 12}",
                        entry_date=d, entry_type=tipo, title=f"{ACTIVIDAD[tipo]} {rng.choice(OBJETOS)}",
                        description="Resumen de lo entregado en el periodo", is_auto_generated=rng.random() < 0.4,
                        author_id=p["pm"].id, created_at=utc(d, 17), updated_at=utc(d, 17), is_active=True)
            d += timedelta(days=rng.randint(21, 40))
        for fase in self.pr.fases:
            if fase["estado"] in ("completed", "closed"):
                self.pr.add("project_changelog_entries", project_id=p["id"], entry_date=fase["fin"], entry_type="milestone",
                            title=f"Fin de {fase['nombre'].lower()}", description="Hito alcanzado y aceptado",
                            is_auto_generated=True, author_id=p["pm"].id, created_at=utc(fase["fin"], 18),
                            updated_at=utc(fase["fin"], 18), is_active=True)


COMENTARIOS = ["¿Tenemos ya los datos de prueba del cliente?", "He dejado el análisis en la carpeta del proyecto.",
               "Ojo: depende de la integración con el ERP.", "Propongo partir esta tarea en dos.",
               "Revisado con el usuario clave; hay que ajustar los textos.", "Bloqueado hasta tener acceso al entorno."]
RESPUESTAS = ["De acuerdo, lo miro hoy.", "Hecho, ya está subido.", "Lo hablamos en la daily.",
              "Pido el acceso a sistemas.", "Validado, se puede cerrar."]
ACTIVIDAD = {"feature": "Nueva funcionalidad de", "improvement": "Mejora en", "bugfix": "Corrección en"}


class _Documentos:
    """La carpeta del proyecto en el gestor documental y su documentación a lo largo de la vida."""

    def __init__(self, c: _Completar):
        self.c, self.pr, self.p, self.rng = c, c.pr, c.p, c.rng
        self.org = c.est.ctx.org_id

    def generar(self) -> None:
        # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
        from app.services.documentos.carpetas import carpeta_de_ficha
        p, c = self.p, self.c
        self.carpeta = carpeta_de_ficha(c.est.db, self.org, "project", p["id"]).id
        desde, hasta = c._ventana()
        self._doc("proyecto_acta_constitucion", f"Acta de constitución {p['codigo']}", desde, 1)
        self._doc("proyecto_plan", f"Plan de proyecto {p['codigo']}", desde + timedelta(days=7), self.rng.randint(1, 4))
        d = desde + timedelta(days=30)
        while d <= hasta:
            self._doc("proyecto_informe_estado", f"Informe de estado {p['codigo']} {d:%Y-%m}", d, 1)
            if self.rng.random() < 0.6:
                self._doc("proyecto_acta_reunion", f"Acta de seguimiento {p['codigo']} {d:%d-%m-%Y}", d - timedelta(days=3), 1)
            d += timedelta(days=30 if (hasta - desde).days < 1100 else 90)
        self._por_fase()

    def _por_fase(self) -> None:
        p = self.p
        for fase in self.pr.fases:
            self._doc("proyecto_especificacion", f"Especificación · {fase['nombre']} · {p['codigo']}",
                      min(fase["ini"], self.c.hoy), self.rng.randint(1, 3))
            if fase["estado"] in ("completed", "closed"):
                self._doc("proyecto_acta_aceptacion", f"Acta de aceptación · {fase['nombre']} · {p['codigo']}",
                          fase["fin"], 1, aprobar="approved")
        if p["estado"] in ("completed", "closed"):
            self._doc("proyecto_informe_cierre", f"Informe de cierre {p['codigo']}", min(p["fin"], self.c.hoy), 1,
                      aprobar="approved")
        elif self.rng.random() < 0.3:
            self._doc("proyecto_acta_aceptacion", f"Acta de aceptación pendiente · {p['codigo']}",
                      self.c.hoy - timedelta(days=self.rng.randint(1, 10)), 1, aprobar="pending")

    def _doc(self, clave: str, titulo: str, cuando: date, versiones: int, aprobar: str | None = None) -> None:
        p, rng = self.p, self.rng
        autor = rng.choice(self.pr.miembros)
        did = self.pr.add(
            "documents", title=titulo, description=f"{TIPOS_DOC[clave][0]} del proyecto {p['nombre']}",
            requires_approval=bool(aprobar), approval_status=aprobar or "approved", approved_by=p["pm"].manager_id if aprobar == "approved" else None,
            approved_at=utc(cuando + timedelta(days=2)) if aprobar == "approved" else None, is_archived=False,
            created_by=autor.id, updated_by=autor.id, created_at=utc(cuando, 10),
            updated_at=utc(cuando + timedelta(days=7 * (versiones - 1)), 10), carpeta_id=self.carpeta,
            tipo_id=self.c.est.tipos_doc[clave], metadatos={"proyecto": p["codigo"]}, clasificacion="interno",
            modulo="proyectos")
        nombre = f"{titulo.replace(' · ', '_').replace(' ', '_')}.pdf"
        for v in range(1, versiones + 1):
            vig = v == versiones
            momento = utc(cuando + timedelta(days=7 * (v - 1)), 10)
            self.pr.add("document_versions", document_id=did, version_num=v, file_key=f"{self.org}/{did}/v{v}/{nombre}",
                        file_name=nombre, file_size=rng.randint(40_000, 2_500_000), file_mime_type="application/pdf",
                        almacen="documentos", change_note="Versión inicial" if v == 1 else "Revisión tras comentarios",
                        created_by=autor.id, created_at=momento, estado="vigente" if vig else "obsoleto",
                        vigente_desde=momento, obsoleto_desde=None if vig else utc(cuando + timedelta(days=7 * v), 10),
                        huella=hashlib.sha256(f"{did}{v}".encode()).hexdigest())
        self.pr.add("documentos_enlaces", documento_id=did, entidad="project", entidad_id=p["id"],
                    created_by=autor.id, created_at=utc(cuando, 10))
        if aprobar:
            self.c.est.b.solicitud("document", did, f"Revisión de documento · {titulo}", autor.id, cuando, aprobar,
                                   {"proyecto": p["codigo"]}, pm=p["pm"].id)


def _medir(db, ctx) -> None:
    o = ctx.org_id
    todos = {str(i) for (i,) in _q(db, "SELECT id FROM projects WHERE organization_id = :o", o=o)}
    partes = []
    for nombre, sql in MEDIDA.items():
        con = {str(i) for (i,) in _q(db, sql, o=o)}
        partes.append(f"sin {nombre} = {len(todos - con)}")
    print(f"  historia.p62: proyectos = {len(todos)}; " + "; ".join(partes))
