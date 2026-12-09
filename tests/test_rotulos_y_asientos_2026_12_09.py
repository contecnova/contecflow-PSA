"""PENDIENTE 35 y 36 (09-12-2026): nombres de estados de tarea, rótulos de métricas en su idioma y asientos legibles.

35. Un estado de tarea propio de la empresa (`WorkflowState`) salía con su código; `backlog` y `cancelled` (y
    tres estados de proyecto) no estaban en el catálogo y también. Las métricas calculadas fuera de una petición
    (informes programados, entregas, bots) o en otro idioma que el de la petición (el PDF va en el de la
    empresa) rotulaban en castellano; la caché de `/analytics/query` no separaba por idioma.
36. La exportación de asientos al ERP solo tenía columnas técnicas: ahora hay formato de intercambio (el de
    siempre) y uno legible (cabecera en es/en/zh, solo lectura).
"""
from __future__ import annotations

import ast
from pathlib import Path
from types import SimpleNamespace

RAIZ = Path(__file__).resolve().parents[1]


# ── 35: idioma de lo que se calcula fuera de una petición ────────────────────

def _tarea(db, tid: str, estado) -> None:
    from app.models.project import Project, ProjectStatus, ProjectType
    from app.models.task import Task
    if not db.get(Project, "p-35"):
        db.add(Project(id="p-35", code="P-35", name="P35", status=ProjectStatus.active,
                       project_type=ProjectType.consulting, organization_id="1"))
    db.add(Task(id=tid, organization_id="1", project_id="p-35", code=tid.upper(), title="t", status=estado))
    db.commit()


def test_en_idioma_fija_y_restaura_el_idioma():
    from app.core.idioma_de_la_peticion import actual, en_idioma
    from app.services.rotulos import etiqueta_de_codigo
    antes = actual()
    with en_idioma("en"):
        assert etiqueta_de_codigo("metricas.tarea", "done") == "Done"
    with en_idioma(None):
        assert actual() == antes
    assert actual() == antes


def test_el_pdf_programado_rotula_en_el_idioma_del_pdf(db):
    """Antes: fuera de una petición las filas salían en castellano aunque el PDF fuera en inglés."""
    from app.models.task import TaskStatus
    from app.services.report_pdf_service import datos_de_la_metrica, nombre_de_la_metrica
    _tarea(db, "t-35", TaskStatus.backlog)
    filas, resumen, _ = datos_de_la_metrica(SimpleNamespace(metric="tasks_by_status", filters_json="{}"), db, "1",
                                            "en")
    assert [f["label"] for f in filas] == ["Backlog"]
    assert "Rows" in resumen
    assert nombre_de_la_metrica("tasks_by_status", "zh") != "Tasks By Status"
    assert nombre_de_la_metrica("hours_by_project", "en") == "Hours by project"


def test_las_metricas_calculadas_del_catalogo_rotulan_en_el_idioma_pedido(db):
    from app.models.task import TaskStatus
    from app.services.analitica.metricas import calculadas
    from app.services.analitica.metricas.modelo import MetricQuery
    from app.services.analitica.sql.politica import Alcance
    _tarea(db, "t-35b", TaskStatus.cancelled)
    alcance = SimpleNamespace(total=True, proyectos=())
    _, filas, _ = calculadas.ejecutar(db, "1", "tasks_by_status", MetricQuery(metric="tasks_by_status"),
                                      alcance, 100, idioma="zh")
    assert filas == [["已取消", 1]]
    assert Alcance  # el tipo real existe (la prueba usa uno mínimo)


def test_la_cache_de_las_metricas_separa_por_idioma():
    from app.core.idioma_de_la_peticion import en_idioma
    from app.services.analytics_service import build_cache_key
    u = SimpleNamespace(is_superadmin=False, organization_id="1", id="u")
    with en_idioma("es"):
        es = build_cache_key("q", u, {"a": 1})
    with en_idioma("en"):
        en = build_cache_key("q", u, {"a": 1})
    assert es != en


def test_quien_ejecuta_un_handler_de_metrica_fija_el_idioma():
    """Vigilante: cada sitio que llama a un handler del registro fuera de `/analytics/query` usa `en_idioma`."""
    permitidos = {
        "app/api/v1/endpoints/analytics.py": "dentro de la petición: el idioma es el de quien pide (y la caché lo separa)",
        "app/services/analytics_service.py": "`get_metric_breaches`, solo desde su endpoint (petición)",
    }
    sin_idioma = []
    for p in sorted((RAIZ / "app").rglob("*.py")):
        rel = p.relative_to(RAIZ).as_posix()
        fuente = p.read_text(encoding="utf-8")
        if "METRICS_REGISTRY" not in fuente or rel.startswith("app/services/metrics/") or rel in permitidos:
            continue
        arbol = ast.parse(fuente)
        for f in ast.walk(arbol):
            if not isinstance(f, ast.FunctionDef):
                continue
            cuerpo = ast.unparse(f)
            usa = "METRICS_REGISTRY.get(" in cuerpo or "METRICS_REGISTRY[" in cuerpo
            if usa and "en_idioma(" not in cuerpo:
                sin_idioma.append(f"{rel}:{f.lineno} {f.name}")
    assert not sin_idioma, "handler de métrica ejecutado sin fijar el idioma (`en_idioma`):\n" + "\n".join(sin_idioma)
    for rel, motivo in permitidos.items():
        assert (RAIZ / rel).exists() and motivo


# ── 35: estados de tarea con su nombre ───────────────────────────────────────

def test_todos_los_estados_de_tarea_y_de_proyecto_tienen_nombre_en_tres_idiomas():
    from app.models.project import ProjectStatus
    from app.models.task import TaskStatus
    from app.services.textos_de_salida import TEXTOS
    for prefijo, enum in (("metricas.tarea", TaskStatus), ("metricas.proyecto", ProjectStatus)):
        for e in enum:
            variantes = TEXTOS.get(f"{prefijo}.{e.value}") or {}
            assert all((variantes.get(i) or "").strip() for i in ("es", "en", "zh")), (prefijo, e.value)


def test_un_estado_propio_sale_con_su_nombre_y_no_con_su_codigo(db):
    from app.models.custom_fields import WorkflowState
    from app.services.rotulos import nombre_de_estado_de_tarea, nombres_de_estados_de_tarea
    db.add(WorkflowState(organization_id="1", value="qa_review", name="Revisión QA", is_active=True))
    db.commit()
    assert nombre_de_estado_de_tarea(db, "qa_review", "en") == "Revisión QA"
    nombres = nombres_de_estados_de_tarea(db, ["done", "qa_review", "inventado", None], "en")
    assert nombres["done"] == "Done" and nombres["qa_review"] == "Revisión QA"
    assert nombres["inventado"] == "inventado"  # sin fila en ningún catálogo: el dato tal cual


def test_nadie_rotula_un_estado_de_tarea_sin_su_catalogo():
    """Vigilante: el rótulo de un estado de tarea sale de `nombres_de_estados_de_tarea` (o, en la interfaz, de
    `useNombreDeEstado`/`nombreDeEstado` con el catálogo de la empresa), no del catálogo de textos a secas."""
    malos = []
    for p in (RAIZ / "app").rglob("*.py"):
        rel = p.relative_to(RAIZ).as_posix()
        if rel == "app/services/rotulos.py" or rel.startswith("app/services/textos_de_salida"):
            continue
        fuente = p.read_text(encoding="utf-8")
        if 'etiqueta_de_codigo("metricas.tarea"' in fuente:
            malos.append(rel)
    front = (RAIZ / "frontend" / "src" / "pages" / "tareas" / "compartido.tsx").read_text(encoding="utf-8")
    assert "deCatalogo: (clave: string) => string" in front, "nombreDeEstado debe exigir el catálogo de la empresa"
    assert not malos, malos
