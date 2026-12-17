"""
Alert service — business logic for alert generation and management.
Called by both the API endpoint and the Celery worker.
"""
from datetime import timedelta, datetime, timezone, time
import logging

from sqlalchemy.orm import Session
from sqlalchemy import func, or_, false

from app.services.settings_service.por_empresa import capacidad_semanal
from app.models.alert import Alert, AlertType, AlertSeverity
from app.models.imputation import Imputation
from app.models.project import Project, ProjectStatus
from app.models.task import Task, TaskStatus
from app.models.user import User, UserRole, UserStatus
from app.core import timeutil
from app.services.formato_regional import formatear_importe, simbolo_de_moneda
from app.services.textos_de_salida import texto as _texto_plano


class _TextoPorClave(str):
    """Un texto de `textos_de_salida` que recuerda su clave y sus datos (migración 200):
    `_create_alert` los guarda en `title_key`/`description_key` para pintarlos al leer."""
    clave: str
    params: dict


def texto(clave, idioma=None, **params):
    from app.services.textos_guardados import diferido
    t = _TextoPorClave(_texto_plano(clave, idioma, **params))
    t.clave = clave
    t.params = {k: (diferido(v.clave, **v.params) if isinstance(v, _TextoPorClave) else v)
                for k, v in params.items()}
    return t

logger = logging.getLogger(__name__)


def derive_alert_org_id(db: Session, *, user_id=None, project_id=None, task_id=None):
    """Deriva la organización de una alerta a partir de su ámbito.

    Por qué existe (auditoría 2026-08 §7): `_scope_alert_to_org` considera visibles
    para TODAS las organizaciones las alertas que tienen `organization_id`, `user_id`
    y `project_id` a NULL — un fallback pensado solo para datos anteriores a la
    migración 076. El problema es que había sitios creando alertas nuevas sin
    ninguno de los tres (p. ej. una automatización global sin project_id en su
    contexto), y esas alertas caían en ese fallback y se filtraban entre
    organizaciones.

    La solución correcta no es tocar el fallback, es dejar de crear filas
    ambiguas: si el ámbito permite deducir la organización, se persiste.
    """
    if project_id:
        org = db.query(Project.organization_id).filter(Project.id == project_id).scalar()
        if org:
            return org
    if user_id:
        org = db.query(User.organization_id).filter(User.id == user_id).scalar()
        if org:
            return org
    if task_id:
        org = (
            db.query(Project.organization_id)
            .join(Task, Task.project_id == Project.id)
            .filter(Task.id == task_id)
            .scalar()
        )
        if org:
            return org
    return None


class AlertEngine:
    """Core engine that generates alerts based on current data state.

    Revisión 2026-11: umbrales, severidad y encendido salen de Ajustes → Alertas
    (`alert_configs` de la empresa de cada elemento; si no hay fila, la global y
    después los valores por defecto del catálogo de alertas). Antes eran números
    fijos aquí (100 %, 85 %, 7 días, 2 días) y la tabla no la leía nadie.
    """

    def __init__(self, db: Session):
        self.db = db
        self._configs: dict = {}

    def _config(self, alert_type: AlertType, org_id) -> tuple:
        """(encendida, umbral, severidad) de un tipo de alerta para una empresa."""
        clave = (alert_type.value, org_id)
        if clave not in self._configs:
            from app.models.advanced_config import AlertConfig
            from app.services.advanced_config_service import DEFAULT_ALERT_CONFIGS
            filas = self.db.query(AlertConfig).filter(
                AlertConfig.alert_type == alert_type.value,
                or_(AlertConfig.organization_id == org_id, AlertConfig.organization_id.is_(None)),
            ).all()
            fila = next((f for f in filas if f.organization_id == org_id), None) or next(iter(filas), None)
            defecto = next(d for d in DEFAULT_ALERT_CONFIGS if d[0] == alert_type.value)
            if fila is None:
                self._configs[clave] = (True, float(defecto[3]), AlertSeverity(defecto[9]))
            else:
                umbral = fila.threshold_value if fila.threshold_value is not None else defecto[3]
                severidad = getattr(fila, "severity", None) or defecto[9]
                self._configs[clave] = (bool(fila.is_enabled), float(umbral), AlertSeverity(severidad))
        return self._configs[clave]

    def run_all(self) -> int:
        """Run all alert checks. Returns count of new alerts created."""
        generated = 0
        generated += self._check_overload()
        generated += self._check_budget()
        from app.services.presupuestos_seguir import revisar_alertas
        generated += revisar_alertas(self)
        generated += self._check_blocked_tasks()
        generated += self._check_no_imputation()
        generated += self._check_deadline()
        generated += self._check_project_risk()
        # PENDIENTE 75 (docs/FDE.md §3): cuentas FDE que pasan a rojo (servicio de salud de la cuenta).
        from app.services.fde.salud import revisar_alertas as revisar_cuentas_fde
        generated += revisar_cuentas_fde(self)
        return generated

    def _alert_exists(self, alert_type: AlertType, user_id=None, project_id=None, task_id=None) -> bool:
        """Evita alertas duplicadas para la misma situación usando bloqueo de fila."""
        return self._alerta_abierta(alert_type, user_id=user_id, project_id=project_id, task_id=task_id) is not None

    def _alerta_abierta(self, alert_type: AlertType, user_id=None, project_id=None, task_id=None):
        """La alerta sin resolver de esa situación (o None), con bloqueo de fila."""
        q = self.db.query(Alert).filter(
            Alert.alert_type == alert_type,
            Alert.is_resolved == False,
        )
        if user_id:
            q = q.filter(Alert.user_id == user_id)
        if project_id:
            q = q.filter(Alert.project_id == project_id)
        if task_id:
            q = q.filter(Alert.task_id == task_id)

        try:
            q = q.with_for_update(read=True)
        except Exception:
            logger.debug("with_for_update not supported on this DB dialect; skipping")

        return q.first()

    def _idioma(self, org_id) -> str:
        """Idioma en que se escribe la alerta (el de la empresa; 23-11-2026)."""
        from app.services.formato_regional import idioma_de_salida
        return idioma_de_salida(self.db, org_id=org_id)

    def _create_alert(self, alert_type, severity, title, description=None,
                      user_id=None, project_id=None, task_id=None,
                      value=None, threshold=None, dedup_key=None):
        # PENDIENTE 75: `dedup_key` propia para situaciones sin proyecto ni tarea (la cuenta FDE de un cliente).
        dedup_key = (dedup_key or f"{alert_type}:{user_id or ''}:{project_id or ''}:{task_id or ''}")[:200]
        from app.services.textos_guardados import por_clave_json
        t_clave, t_params = por_clave_json(title.clave, **title.params) if isinstance(title, _TextoPorClave) else (None, None)
        d_clave, d_params = (por_clave_json(description.clave, **description.params)
                             if isinstance(description, _TextoPorClave) else (None, None))
        alert = Alert(
            title_key=t_clave, title_params=t_params,
            description_key=d_clave, description_params=d_params,
            alert_type=alert_type,
            severity=severity,
            title=title,
            description=description,
            organization_id=derive_alert_org_id(
                self.db, user_id=user_id, project_id=project_id, task_id=task_id,
            ),
            user_id=user_id,
            project_id=project_id,
            task_id=task_id,
            value=value,
            threshold=threshold,
            dedup_key=dedup_key,
        )
        self.db.add(alert)
        return alert

    def _check_overload(self) -> int:
        today = timeutil.today()
        week_start = today - timedelta(days=today.weekday())
        count = 0

        users = self.db.query(User).filter(
            User.is_active == True, User.status == UserStatus.active
        ).all()
        if not users:
            return 0
        user_ids = [u.id for u in users]

        hours_rows = self.db.query(
            Imputation.user_id,
            func.sum(Imputation.hours).label("hours"),
        ).filter(
            Imputation.user_id.in_(user_ids),
            Imputation.date >= week_start,
        ).group_by(Imputation.user_id).all()
        hours_by_uid = {r.user_id: float(r.hours or 0) for r in hours_rows}

        for user in users:
            hours = hours_by_uid.get(user.id, 0.0)
            capacity = capacidad_semanal(self.db, user)
            load_pct = (hours / capacity) * 100 if capacity > 0 else 0

            activa, umbral, severidad = self._config(AlertType.overload, user.organization_id)
            if activa and load_pct > umbral and not self._alert_exists(AlertType.overload, user_id=user.id):
                self._create_alert(
                    AlertType.overload,
                    severidad,
                    texto("alerta.sobrecarga.titulo", self._idioma(user.organization_id), nombre=user.full_name),
                    texto("alerta.sobrecarga.mensaje", self._idioma(user.organization_id), nombre=user.full_name,
                          carga=f"{load_pct:.0f}", horas=f"{hours:.1f}", capacidad=capacity),
                    user_id=user.id,
                    value=load_pct,
                    threshold=umbral,
                )
                count += 1
        self.db.commit()
        return count

    def _check_budget(self) -> int:
        count = 0
        projects = self.db.query(Project).filter(
            Project.status == ProjectStatus.active,
            Project.budget_amount > 0,
        ).all()
        if not projects:
            return 0
        project_ids = [p.id for p in projects]

        cost_rows = self.db.query(
            Imputation.project_id,
            func.sum(Imputation.cost_amount).label("total_cost"),
        ).filter(Imputation.project_id.in_(project_ids)).group_by(Imputation.project_id).all()
        cost_by_pid = {r.project_id: float(r.total_cost or 0) for r in cost_rows}

        # Un proyecto con presupuesto aprobado lo vigila su presupuesto (real + comprometido), no esto.
        from app.models.mfa import Budget
        con_presupuesto = {pid for (pid,) in self.db.query(Budget.project_id).filter(
            Budget.estado == "aprobado", Budget.escenario == "base", Budget.project_id.in_(project_ids)).all()}
        for p in projects:
            if p.id in con_presupuesto:
                continue
            total_cost = cost_by_pid.get(p.id, 0.0)
            pct = (total_cost / p.budget_amount) * 100

            critica, umbral_critico, sev_critica = self._config(AlertType.budget_critical, p.organization_id)
            simbolo = simbolo_de_moneda(self.db, p.organization_id, moneda=getattr(p, "currency", None))
            aviso, umbral_aviso, sev_aviso = self._config(AlertType.budget_exceeded, p.organization_id)
            if critica and pct >= umbral_critico and not self._alert_exists(AlertType.budget_critical, project_id=p.id):
                self._create_alert(
                    AlertType.budget_critical,
                    sev_critica,
                    f"Presupuesto agotado: {p.name}",
                    f"El proyecto {p.code} ha consumido {pct:.0f}% del presupuesto "
                    f"({formatear_importe(total_cost, simbolo)} / {formatear_importe(p.budget_amount, simbolo)})",
                    project_id=p.id, value=pct, threshold=umbral_critico,
                )
                count += 1
            elif aviso and pct >= umbral_aviso and not self._alert_exists(AlertType.budget_exceeded, project_id=p.id):
                self._create_alert(
                    AlertType.budget_exceeded,
                    sev_aviso,
                    f"Presupuesto al {pct:.0f}%: {p.name}",
                    f"El proyecto {p.code} ha consumido {pct:.0f}% del presupuesto",
                    project_id=p.id, value=pct, threshold=umbral_aviso,
                )
                count += 1
        self.db.commit()
        return count

    def _check_blocked_tasks(self) -> int:
        count = 0
        blocked = self.db.query(Task).filter(Task.status == TaskStatus.blocked).all()

        for task in blocked:
            org_id = derive_alert_org_id(self.db, task_id=task.id)
            activa, dias, severidad = self._config(AlertType.task_blocked, org_id)
            limite = datetime.combine(timeutil.today() - timedelta(days=dias), time.min, tzinfo=timezone.utc)
            actualizada = task.updated_at
            if actualizada is not None and actualizada.tzinfo is None:
                actualizada = actualizada.replace(tzinfo=timezone.utc)
            if not activa or actualizada is None or actualizada > limite:
                continue
            if not self._alert_exists(AlertType.task_blocked, task_id=task.id):
                self._create_alert(
                    AlertType.task_blocked,
                    severidad,
                    texto("alerta.bloqueada.titulo", self._idioma(org_id), codigo=task.code),
                    texto("alerta.bloqueada.mensaje", self._idioma(org_id),
                          titulo=task.title, dias=f"{dias:g}",
                          razon=task.blocked_reason or texto("alerta.bloqueada.sin_razon", self._idioma(org_id))),
                    task_id=task.id,
                    project_id=task.project_id,
                    user_id=task.assignee_id,
                )
                count += 1
        self.db.commit()
        return count

    def _check_no_imputation(self) -> int:
        count = 0

        users = self.db.query(User).filter(
            User.is_active == True, User.status == UserStatus.active,
            User.role.in_([UserRole.employee, UserRole.subcontractor]),
        ).all()
        if not users:
            return 0
        user_ids = [u.id for u in users]

        last_rows = self.db.query(
            Imputation.user_id,
            func.max(Imputation.date).label("last_date"),
        ).filter(Imputation.user_id.in_(user_ids)).group_by(Imputation.user_id).all()
        last_by_uid = {r.user_id: r.last_date for r in last_rows}

        for user in users:
            last_imp = last_by_uid.get(user.id)
            activa, dias, severidad = self._config(AlertType.no_imputation, user.organization_id)

            if activa and last_imp and last_imp < timeutil.today() - timedelta(days=dias):
                if not self._alert_exists(AlertType.no_imputation, user_id=user.id):
                    self._create_alert(
                        AlertType.no_imputation,
                        severidad,
                        f"Sin imputaciones: {user.full_name}",
                        f"{user.full_name} no ha registrado horas desde {last_imp}",
                        user_id=user.id,
                        value=(timeutil.today() - last_imp).days,
                    )
                    count += 1
        self.db.commit()
        return count

    def _check_deadline(self) -> int:
        count = 0
        today = timeutil.today()

        at_risk = self.db.query(Project).filter(
            Project.status == ProjectStatus.active,
            Project.end_date_planned >= today,
        ).all()

        for p in at_risk:
            activa, dias, severidad = self._config(AlertType.deadline_risk, p.organization_id)
            if not activa or p.end_date_planned > today + timedelta(days=dias):
                continue
            if not self._alert_exists(AlertType.deadline_risk, project_id=p.id):
                days_left = (p.end_date_planned - today).days
                self._create_alert(
                    AlertType.deadline_risk,
                    severidad,
                    texto("alerta.deadline.titulo", self._idioma(p.organization_id), dias=days_left, nombre=p.name),
                    texto("alerta.deadline.mensaje", self._idioma(p.organization_id), codigo=p.code, fecha=p.end_date_planned),
                    project_id=p.id,
                    value=days_left,
                    threshold=dias,
                )
                count += 1
        self.db.commit()
        return count


    def _check_project_risk(self) -> int:
        """Riesgo de proyecto (D-32, 01-12-2026): lee la FUENTE ÚNICA (`riesgo_de_proyecto.vigente`:
        el semáforo único de `project_risk_scores`, peor de estado actual y previsión), no recalcula
        por su cuenta.

        - Umbral por empresa (Ajustes → Alertas, `project_risk`): el nivel mínimo, 1 bajo · 2 medio ·
          3 alto · 4 crítico (por defecto 3). Un semáforo crítico sale con gravedad crítica.
        - Sin duplicar: una sola alerta abierta por proyecto (la bandeja común `notifications`,
          `canal = "alerta"`); si el nivel cambia mientras sigue abierta, se pone al día la MISMA
          fila (valor, gravedad y textos) y, si baja del umbral, se da por resuelta sola.
        """
        from app.services import riesgo_de_proyecto as riesgo
        count = 0
        proyectos = self.db.query(Project).filter(Project.status == ProjectStatus.active).all()
        configuradas = {org: self._config(AlertType.project_risk, org) for org in {p.organization_id for p in proyectos}}
        proyectos = [p for p in proyectos if configuradas[p.organization_id][0]]
        riesgos = riesgo.vigentes(self.db, proyectos, confirmar=False)
        for p in proyectos:
            _, umbral, severidad = configuradas[p.organization_id]
            r = riesgos[p.id]
            if isinstance(r, Exception):   # un proyecto sin datos no para el resto de alertas
                logger.warning("alerta de riesgo: sin riesgo vigente para %s", p.id, exc_info=r)
                continue
            nivel = r.get("nivel")
            orden = riesgo.ORDEN.index(nivel) + 1 if nivel in riesgo.ORDEN else 0
            abierta = self._alerta_abierta(AlertType.project_risk, project_id=p.id)
            if orden and orden >= umbral:
                gravedad = AlertSeverity.critical if nivel == "critical" else severidad
                idioma = self._idioma(p.organization_id)
                prevision = (r.get("prevision") or {}).get("nivel")
                titulo = texto("alerta.riesgo_proyecto.titulo", idioma, nombre=p.name,
                               nivel=texto(f"etiqueta.alerta_severidad.{nivel}", idioma))
                cuerpo = texto("alerta.riesgo_proyecto.mensaje", idioma, codigo=p.code,
                               nivel=texto(f"etiqueta.alerta_severidad.{nivel}", idioma),
                               actual=texto(f"etiqueta.alerta_severidad.{r.get('level') or nivel}", idioma),
                               prevision=(texto(f"etiqueta.alerta_severidad.{prevision}", idioma) if prevision
                                          else texto("alerta.riesgo_proyecto.sin_prevision", idioma)))
                if abierta is None:
                    self._create_alert(AlertType.project_risk, gravedad, titulo, cuerpo, project_id=p.id,
                                       value=orden, threshold=umbral)
                    count += 1
                elif abierta.value != orden:
                    self._poner_al_dia(abierta, gravedad, titulo, cuerpo, valor=orden, umbral=umbral)
            elif abierta is not None:
                abierta.is_resolved = True
                abierta.resolved_at = datetime.now(timezone.utc)
        self.db.commit()
        return count

    def _poner_al_dia(self, alerta, severidad, titulo, descripcion, *, valor, umbral) -> None:
        """La MISMA alerta abierta con el valor, la gravedad y los textos de ahora (no se duplica)."""
        from app.services.textos_guardados import por_clave_json
        alerta.title_key, alerta.title_params = por_clave_json(titulo.clave, **titulo.params)
        alerta.description_key, alerta.description_params = por_clave_json(descripcion.clave, **descripcion.params)
        alerta.title = titulo
        alerta.description = descripcion
        alerta.severity = severidad
        alerta.value = valor
        alerta.threshold = umbral
        alerta.is_read = False


# ── Service functions ─────────────────────────────────────────────────────────

def run_alert_engine(db: Session) -> dict:
    engine = AlertEngine(db)
    count = engine.run_all()
    return {"alerts_generated": count}


# Segunda auditoría 2026-11 (#19): `run_alert_engine_job` (sesión propia SIN
# contexto de tenant, sin llamadas) se borró; el worker usa `run_alert_engine`
# por organización.


def get_alerts_query(db: Session, resolved: bool, severity, current_user: User):
    """Return a filtered, ordered Alert query scoped to the current user's permissions."""
    # PENDIENTE 72 (11-12-2026): `AlertOut.user` (UserPublic, con sus empresas) y `project` se cargaban uno a uno:
    # 3 consultas por alerta (usuario, pertenencias, empresas). Medido: 29 consultas por página con 5 alertas.
    from sqlalchemy.orm import selectinload
    q = db.query(Alert).filter(Alert.is_resolved == resolved).options(
        selectinload(Alert.user).selectinload(User.organizations),
        selectinload(Alert.user).selectinload(User.organization_memberships),
        selectinload(Alert.project),
        selectinload(Alert.task).lazyload("*"),
    )

    if current_user.role in (UserRole.employee, UserRole.subcontractor):
        q = q.filter(Alert.user_id == current_user.id)
    elif not current_user.is_superadmin and current_user.organization_id:
        org_user_ids = db.query(User.id).filter(
            User.organization_id == current_user.organization_id
        ).scalar_subquery()
        org_project_ids = db.query(Project.id).filter(
            Project.organization_id == current_user.organization_id
        ).scalar_subquery()
        q = q.filter(
            or_(
                Alert.user_id.in_(org_user_ids),
                Alert.project_id.in_(org_project_ids),
            )
        )

    if severity:
        q = q.filter(Alert.severity == severity)

    return q.order_by(Alert.created_at.desc())


def _scope_alert_to_org(db: Session, q, current_user):
    """Audit #62 — restrict an Alert query to the current user's organization.

    Alert.organization_id (añadido en migración 076) es la fuente primaria
    de tenant. Como fallback (alertas legacy creadas antes de la migración),
    también aceptamos alertas asociadas a usuarios/proyectos de la org.
    """
    if current_user is None:
        return q
    if getattr(current_user, "is_superadmin", False):
        return q
    org_id = getattr(current_user, "organization_id", None)
    if not org_id:
        # Auditoría 22-11-2026 (A9): sin empresa, ninguna (antes, todas).
        return q.filter(false())
    org_user_ids = db.query(User.id).filter(
        User.organization_id == org_id
    ).scalar_subquery()
    org_project_ids = db.query(Project.id).filter(
        Project.organization_id == org_id
    ).scalar_subquery()
    return q.filter(
        or_(
            Alert.organization_id == org_id,
            Alert.user_id.in_(org_user_ids),
            Alert.project_id.in_(org_project_ids),
            # Auditoría 22-11-2026 (A9): fuera el «fallback» de alertas sin empresa,
            # usuario ni proyecto: las veía y resolvía CUALQUIER empresa.
        )
    )


def mark_alert_read(db: Session, alert_id: str, current_user: User = None) -> None:
    """Mark an alert as read. Scoped to the caller's organization (audit #62)."""
    q = db.query(Alert).filter(Alert.id == alert_id)
    q = _scope_alert_to_org(db, q, current_user)
    alert = q.first()
    if alert:
        alert.is_read = True
        db.commit()


def resolve_alert(db: Session, alert_id: str, resolved_by_id, current_user: User = None) -> None:
    """Mark an alert as resolved. Scoped to the caller's organization (audit #62).

    Auditoría 22-11-2026 (A9): un empleado o externo solo resuelve las SUYAS
    (como las ve en `get_alerts_query`); antes, cualquiera de la empresa por id.
    """
    q = db.query(Alert).filter(Alert.id == alert_id)
    q = _scope_alert_to_org(db, q, current_user)
    if current_user is not None and getattr(current_user, "role", None) in (UserRole.employee, UserRole.subcontractor):
        q = q.filter(Alert.user_id == current_user.id)
    alert = q.first()
    if alert:
        alert.is_resolved = True
        alert.resolved_at = datetime.now(timezone.utc)
        alert.resolved_by = resolved_by_id
        db.commit()


def unidades_por_tipo(db) -> dict:
    """Unidad del umbral de cada tipo de alerta: la configurada o la de fabrica."""
    from app.models.advanced_config import AlertConfig
    from app.services.advanced_config_service import DEFAULT_ALERT_CONFIGS
    unidades = {d[0]: d[4] for d in DEFAULT_ALERT_CONFIGS}
    unidades.update({c.alert_type: c.threshold_unit for c in db.query(AlertConfig).all() if c.threshold_unit})
    return unidades
