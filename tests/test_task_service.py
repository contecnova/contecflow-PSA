
import pytest
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core import timeutil
from app.core.errores import ErrorDeDominio
from app.models.task import Task, TaskStatus
from app.models.user import User, UserRole
from app.services.task_service import (
    apply_status_side_effects,
    bulk_update_tasks,
    cascade_reschedule,
    validate_task_transition,
)

pytestmark = pytest.mark.usefixtures("reloj_fijo")

@pytest.fixture
def db_session(db) -> Session:
    return db

def test_validate_task_transition_valid():
    validate_task_transition(TaskStatus.todo, TaskStatus.in_progress)
    validate_task_transition(TaskStatus.in_progress, TaskStatus.done)

def test_validate_task_transition_invalid():
    with pytest.raises((HTTPException, ErrorDeDominio)):
        validate_task_transition(TaskStatus.done, TaskStatus.todo)

def test_apply_status_side_effects_sets_timestamps():
    class DummyTask:
        started_at = None
        completed_at = None
        project_id = None
        assignee_id = None
    t = DummyTask()
    apply_status_side_effects(t, TaskStatus.in_progress)
    assert t.started_at is not None
    apply_status_side_effects(t, TaskStatus.done)
    assert t.completed_at is not None

def test_cascade_reschedule_no_task(db_session):
    with pytest.raises((HTTPException, ErrorDeDominio)):
        cascade_reschedule("nonexistent", timeutil.today(), db_session)

# bulk_update_tasks edge case: forbidden for employee

def test_bulk_update_tasks_forbidden(db_session):
    user = db_session.query(User).filter(User.role == UserRole.employee).first()
    assert user is not None, "conftest debe sembrar un empleado"
    # El seed base no trae tareas: se crean aquí, con su proyecto.
    from app.models.project import Project, ProjectStatus, ProjectType
    proyecto = Project(
        code="TSK-BULK-001",
        name="Proyecto bulk forbidden",
        project_type=ProjectType.development,
        status=ProjectStatus.active,
        organization_id=1,
        pm_id="pm-test-id",
    )
    db_session.add(proyecto)
    db_session.flush()
    task = Task(
        id="task-bulk-forbidden-id",
        code="TSK-BULK-T1",
        project_id=proyecto.id,
        title="Tarea ajena al empleado",
        assignee_id="pm-test-id",
    )
    db_session.add(task)
    db_session.commit()
    result = bulk_update_tasks([task.id], {"status": TaskStatus.done}, user, db_session)
    assert any(x["reason"] == "forbidden" for x in result.get("skipped", []))
