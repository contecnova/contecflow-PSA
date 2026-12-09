"""Quién ve qué en el motor analítico: capacidades y alcance de filas (docs/MOTOR_ANALITICO.md §5).

- Capacidades efectivas de la persona (`app.core.capacidades.capacidades_de`): deciden
  columnas `personal` (`analitica.datos_personales`) y `salarial` (`costes.ver`).
- Alcance de filas: con `analitica.ver` (dirección y PM) o `analitica.auditar`, toda la
  empresa; si no, solo sus proyectos (responsable o miembro activo) y, en entidades sin
  proyecto, lo suyo (`columna_usuario`). Igual que los handlers de BI con `project_ids` y
  `user_id`. El alcance aplicado viaja en la fila de auditoría y en el recibo.
"""
from __future__ import annotations

from sqlalchemy import or_

from app.services.analitica.sql.politica import Alcance

CAPACIDADES_DE_EMPRESA = ("analitica.ver", "analitica.auditar")


def capacidades(db, usuario) -> set:
    # 24-11-2026: la identidad de sistema (alertas, envíos, narrativa) tiene capacidades fijas
    # y mínimas (`gobierno/sistema.py`); no pasa por roles.
    if getattr(usuario, "es_sistema", False):
        return set(usuario.capacidades)
    from app.core.capacidades import capacidades_de
    return set(capacidades_de(db, usuario))


def alcance_de(db, usuario, caps: set) -> Alcance:
    # PENDIENTE 7b: las personas con el tratamiento limitado o sin consentimiento para la analítica, fuera.
    from app.services import rgpd_tratamiento
    excluidos = rgpd_tratamiento.ids_excluidos(db, usuario.organization_id, rgpd_tratamiento.ANALITICA)
    if getattr(usuario, "is_superadmin", False) or any(c in caps for c in CAPACIDADES_DE_EMPRESA):
        return Alcance(total=True, excluidos=excluidos)
    from app.models.project import Project, ProjectMember
    org = usuario.organization_id
    propios = {p for (p,) in db.query(Project.id).filter(Project.organization_id == org, Project.pm_id == usuario.id)}
    miembro = {p for (p,) in db.query(ProjectMember.project_id).filter(
        ProjectMember.organization_id == org, ProjectMember.user_id == usuario.id,
        or_(ProjectMember.is_active.is_(True), ProjectMember.is_active.is_(None)))}
    return Alcance(total=False, proyectos=tuple(sorted(propios | miembro)), usuario_id=usuario.id,
                   excluidos=excluidos)
