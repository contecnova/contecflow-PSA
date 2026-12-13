import enum

from sqlalchemy.orm import relationship, synonym

from app.models.avisos import Aviso


class AlertType(str, enum.Enum):
    overload = "overload"              # Person >100% capacity
    burnout_risk = "burnout_risk"      # 3+ weeks at high load
    budget_exceeded = "budget_exceeded"  # Project >90% budget
    budget_critical = "budget_critical"  # Project >100% budget
    deadline_risk = "deadline_risk"    # Project behind schedule
    task_blocked = "task_blocked"      # Task blocked for >2 days
    hours_deviation = "hours_deviation"  # Task >50% over estimate
    no_imputation = "no_imputation"    # Person hasn't logged for 2+ days
    automation = "automation"          # Creada por una regla de automatizacion
    budget_forecast_overrun = "budget_forecast_overrun"  # La previsión al cierre de un presupuesto pasa de su plan
    # D-32 (01-12-2026): el semáforo ÚNICO del proyecto (`riesgo_de_proyecto`, estado actual y previsión)
    # llega al nivel configurado por la empresa. Texto en `subtipo`: sin migración.
    project_risk = "project_risk"
    # PENDIENTE 75 (docs/FDE.md §3): la salud de una cuenta FDE pasa a rojo (al FDE líder y a su responsable).
    fde_account_red = "fde_account_red"


class AlertSeverity(str, enum.Enum):
    info = "info"
    warning = "warning"
    critical = "critical"


class Alert(Aviso):
    """Alerta generada por el sistema sobre umbrales o riesgos detectados.

    D-28 resto (01-12-2026, migración 252): fila `canal = "alerta"` de la bandeja común
    `notifications` (`app/models/avisos.py`). Antes, tabla propia `alerts` (mismos ids). Los nombres
    de siempre son sinónimos de las columnas comunes; la resolución es un estado de la fila.
    """
    __mapper_args__ = {"polymorphic_identity": "alerta"}

    alert_type = synonym("subtipo")
    severity = synonym("severidad")
    description = synonym("body")
    # Migracion 200: titulo y descripcion por clave (se pintan en el idioma de quien lee).
    title_key = synonym("titulo_clave")
    title_params = synonym("titulo_params")
    description_key = synonym("cuerpo_clave")
    description_params = synonym("cuerpo_params")
    value = synonym("valor")        # e.g. 110 (% load) or 92000 (€ spent)
    threshold = synonym("umbral")   # e.g. 100 (% limit)
    dedup_key = synonym("clave_dedup")
    is_resolved = synonym("resuelta")
    resolved_at = synonym("resuelta_en")
    resolved_by = synonym("resuelta_por")
    email_sent = synonym("delivered_email")
    slack_sent = synonym("delivered_slack")

    user = relationship("User", back_populates="alerts", foreign_keys="Aviso.user_id")
    project = relationship("Project", foreign_keys="Aviso.project_id")
    task = relationship("Task", foreign_keys="Aviso.task_id")

    def __repr__(self):
        return f"<Alert {self.alert_type} severity={self.severity}>"
