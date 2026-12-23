"""Rendimiento, punto 60 de PENDIENTE (casos 6 y 10 de `docs/propuestas/RENDIMIENTO.md`).

Caso 6 (relaciones `selectin` que cargaban de más) y caso 10 (lecturas de `audit_logs`): cada ruta arreglada queda
con su **tope de consultas**, medido con un contador `before_cursor_execute` sobre el motor de la suite y con datos
sembrados a dos volúmenes (2 y 8 de cada cosa): el número de consultas no puede crecer con los datos (sin consultas
por persona, documento o fila de auditoría) y no puede pasar de su techo. Las cifras con volumen real (PostgreSQL 16,
tres empresas, `scripts/datos_de_volumen.py`) están en `docs/propuestas/RENDIMIENTO.md` («Resultado del punto 60»).
"""
from __future__ import annotations

import datetime as dt
import sys
from collections import deque
from pathlib import Path

import pytest
from sqlalchemy import insert
from sqlalchemy import inspect as sa_inspect

from app.core import timeutil
from tests.conftest import auth, usuario_de_prueba
from tests.test_rendimiento_punto_41 import contar

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from datos_de_volumen import Relleno  # noqa: E402

HOY = dt.date(2026, 6, 15)  # el día que fija `reloj_fijo`
pytestmark = pytest.mark.usefixtures("reloj_fijo")
ORG = "1"


def sembrar(db, n: int, pref: str) -> dict:
    """`n` personas, proyectos (2 fases, `n` tareas con 3 imputaciones y 2 comentarios), documentos (2 versiones,
    un permiso, una etiqueta) y `n` × 10 entradas de auditoría encadenadas, en la empresa del administrador."""
    from app.models.documents import Document, DocumentPermission, DocumentVersion
    from app.models.epics import ThreadedComment
    from app.models.etiquetas import Etiqueta, EtiquetaEnlace
    from app.models.imputation import Imputation
    from app.models.project import Project, ProjectPhase
    from app.models.task import Task
    from app.services.audit import audit_log
    r = Relleno(f"p60{pref}")
    personas = [usuario_de_prueba(db, f"p60-{pref}u{i}", ORG).id for i in range(n)]
    filas: dict = {m: [] for m in (Project, ProjectPhase, Task, Imputation, ThreadedComment, Document,
                                   DocumentVersion, DocumentPermission, EtiquetaEnlace)}
    etiqueta = r.fila(Etiqueta, id=f"p60-{pref}e", organization_id=ORG, ambito="libre", contexto="documentos",
                      nombre=f"etiqueta-{pref}", is_active=True)
    for i in range(n):
        pid = f"p60-{pref}p{i}"
        filas[Project].append(r.fila(Project, id=pid, organization_id=ORG, name=f"Proyecto {pref}{i}",
                                     code=f"P60-{pref}{i}", owner_id="pm-test-id", start_date=HOY))
        for f in range(2):
            filas[ProjectPhase].append(r.fila(ProjectPhase, id=f"{pid}f{f}", organization_id=ORG, project_id=pid,
                                              name=f"Fase {f}", order=f))
        for j in range(n):
            tid = f"{pid}t{j}"
            filas[Task].append(r.fila(Task, id=tid, organization_id=ORG, project_id=pid, phase_id=f"{pid}f{j % 2}",
                                      title=f"T{j}", assignee_id=personas[j], reporter_id=personas[(j + 1) % n]))
            filas[Imputation] += [r.fila(Imputation, id=f"{tid}i{k}", organization_id=ORG, user_id=personas[k % n],
                                         project_id=pid, task_id=tid, date=HOY - dt.timedelta(days=k),
                                         hours=0.5 + k) for k in range(3)]
            filas[ThreadedComment] += [r.fila(ThreadedComment, id=f"{tid}c{k}", organization_id=ORG,
                                              entity_type="task", entity_id=tid, content="Comentario",
                                              is_active=True, created_by=personas[(j + k) % n]) for k in range(2)]
        did = f"p60-{pref}d{i}"
        filas[Document].append(r.fila(Document, id=did, organization_id=ORG, title=f"Documento {pref}{i}",
                                      created_by=personas[i]))
        filas[DocumentVersion] += [r.fila(DocumentVersion, id=f"{did}v{k}", organization_id=ORG, document_id=did,
                                          version_num=k + 1, created_by=personas[(i + k) % n]) for k in range(2)]
        filas[DocumentPermission].append(r.fila(DocumentPermission, id=f"{did}p", organization_id=ORG,
                                                document_id=did, user_id=personas[i]))
        filas[EtiquetaEnlace].append(r.fila(EtiquetaEnlace, id=f"{did}e", organization_id=ORG,
                                            etiqueta_id=etiqueta["id"], objeto_tipo="documento", documento_id=did))
    db.execute(insert(Etiqueta.__table__), [etiqueta])
    for modelo, lista in filas.items():
        db.execute(insert(modelo.__table__), lista)
    for k in range(10 * n):
        audit_log(db, None, ("CREATE", "UPDATE", "DELETE")[k % 3], ("tasks", "projects", "documents")[k % 3],
                  resource_id=f"p60-{pref}p0t0", resource_name=f"Elemento {k}", new_values={"n": k},
                  organization_id=ORG, user_id=personas[k % n], user_name=f"Persona {pref}{k % n}")
    db.commit()
    return {"proyecto": f"p60-{pref}p0", "tareas": [t["id"] for t in filas[Task]]}


def medir(client, ruta, cabeceras):
    client.get(ruta, headers=cabeceras)  # la primera calienta las cachés de ajustes y permisos
    n, _seg, r = contar(lambda: client.get(ruta, headers=cabeceras))
    assert r.status_code == 200, f"{ruta}: {r.status_code} {r.text[:300]}"
    return n, r


#: (nombre, ruta, techo con el volumen mayor). En PostgreSQL con volumen real (empresa mayor), antes → después:
#: proyectos 25 → 15 consultas y 36 227 → 227 objetos; tareas de un proyecto 64 → 19 (dos por persona distinta);
#: imputaciones 68 → 21 y 4 327 → 339 objetos; documentos 443 → 20 (la marca de agua cargaba el mapa de carpetas por
#: documento); estadísticas de auditoría de un año 59 836 objetos → 3 y 3,3 s → 94 ms; exportación firmada 120 011
#: objetos (dos pasadas) → una pasada por columnas. Aquí, SQLite de la suite con 2 → 8 de cada cosa; el techo es
#: lo medido tras el arreglo (con el código de antes: tareas, imputaciones y documentos crecían con los datos).
RUTAS = [
    # 14-12-2026 (PENDIENTE 79): +1 en proyectos y ficha: lectura de la frontera de `resumen_imputaciones_estado` (una por petición,
    # igual con 2 y con 8); a cambio las sumas de imputaciones dejan de recorrer toda la historia.
    ("proyectos", "/api/v1/projects?page_size=50", 12),
    # 10-12-2026 (PENDIENTE 62): 9 → 10. La consulta nueva es el catálogo de niveles de clasificación de la empresa
    # (PENDIENTE 54: marca de clasificación y registro de lecturas de prototipo), una por petición (memo en la sesión,
    # `clasificacion._por_clave`); medido igual con 2 y con 8: no crece con los datos.
    ("ficha_de_proyecto", "/api/v1/projects/{proyecto}", 11),
    ("tareas", "/api/v1/tasks?project_id={proyecto}&page_size=50", 15),
    ("imputaciones", "/api/v1/imputations?page_size=50", 17),
    ("documentos", "/api/v1/documents?page_size=50", 16),
    ("auditoria_lista", "/api/v1/enterprise/audit-log?page_size=50", 6),
    ("auditoria_por_recurso", "/api/v1/enterprise/audit-log?resource=tasks&page_size=50", 6),
    ("auditoria_estadisticas", "/api/v1/enterprise/audit-log/stats?days=365", 8),
    ("auditoria_verificar", "/api/v1/enterprise/audit-log/chain/verify", 6),
    ("auditoria_exportar", "/api/v1/enterprise/audit-log/chain/export", 8),
]


@pytest.mark.parametrize("nombre,ruta,techo", RUTAS, ids=[r[0] for r in RUTAS])
def test_la_ruta_no_crece_con_los_datos(nombre, ruta, techo, client, admin_token, db):
    cabeceras = auth(admin_token)
    medidas = []
    ctx = sembrar(db, 2, "a")
    for n, pref in ((2, None), (8, "b")):
        if pref:
            sembrar(db, 8, pref)
        q, _r = medir(client, ruta.format(**ctx), cabeceras)
        medidas.append((n, q))
    assert medidas[0][1] == medidas[1][1], f"{nombre}: {medidas[0][1]} consultas con 2 y {medidas[1][1]} con 8"
    assert medidas[1][1] <= techo, f"{nombre}: {medidas[1][1]} consultas, techo {techo}"


def test_leer_un_proyecto_no_carga_las_tareas_de_sus_fases(db):
    """Caso 6: `ProjectPhase.tasks` ya no es `selectin` (nadie lo serializa y arrastraba tareas, imputaciones y
    comentarios de todo el proyecto). Las fases sí siguen viniendo con el proyecto."""
    from app.models.project import Project
    ctx = sembrar(db, 3, "a")
    db.expire_all()
    proyecto = db.get(Project, ctx["proyecto"])
    assert len(proyecto.phases) == 2
    assert all("tasks" in sa_inspect(f).unloaded for f in proyecto.phases)


def test_las_horas_anotadas_son_las_de_siempre(db):
    """`anotar_horas_reales` (dos columnas, en lote) da lo mismo que sumar `Task.imputations` cargadas."""
    from app.models.task import Task
    from app.services.tasks.queries import anotar_horas_reales
    ctx = sembrar(db, 3, "a")
    db.expire_all()
    de_siempre = {t.id: t.real_hours for t in db.query(Task).filter(Task.id.in_(ctx["tareas"]))}
    db.expire_all()
    from sqlalchemy.orm import lazyload
    tareas = db.query(Task).options(lazyload(Task.imputations)).filter(Task.id.in_(ctx["tareas"])).all()
    n, _s, _r = contar(lambda: anotar_horas_reales(db, tareas))
    assert n == 1
    assert {t.id: t.real_hours for t in tareas} == de_siempre
    assert all("imputations" not in t.__dict__ for t in tareas), "no debe cargar las imputaciones"


def test_la_exportacion_recortada_son_las_ultimas_filas_de_una_pasada(db):
    """Caso 10: la exportación verifica y se queda con las últimas `limite` filas en la misma pasada; son las
    mismas que con el algoritmo de antes (todas en memoria y la cola)."""
    from app.db import cadena_auditoria
    sembrar(db, 2, "a")
    todas = list(cadena_auditoria._filas(db, ORG))
    n, _s, doc = contar(lambda: cadena_auditoria.exportar(db, ORG, 7))
    assert doc["truncated"] is True and doc["verification"]["ok"] is True
    assert doc["verification"]["rows_checked"] == len(todas)
    assert [e["seq"] for e in doc["entries"]] == [f.seq for f in todas[-7:]]
    assert n <= 3, f"una sola pasada por la cadena: {n} consultas"
    ultimas: deque = deque(maxlen=3)
    cadena_auditoria.verificar(db, ORG, ultimas=ultimas)
    assert [f.id for f in ultimas] == [f.id for f in todas[-3:]]


def test_las_estadisticas_de_auditoria_cuentan_en_sql_y_solo_la_empresa(client, admin_token, db, reloj_fijo):
    """Caso 10: los recuentos agregados coinciden con contar las filas de la empresa, y no entran las de otra."""
    from app.models.enterprise import AuditLog
    from app.services.audit import audit_log
    from tests.conftest import organizaciones
    sembrar(db, 2, "a")
    organizaciones(db, "p60-otra")
    for _ in range(5):
        audit_log(db, None, "DELETE", "tasks", organization_id="p60-otra", user_name="Ajena")
    db.commit()
    reloj_fijo.avanzar(seconds=1)  # la ventana es [desde, hasta): con el reloj quieto, «ahora» quedaría fuera
    r = client.get("/api/v1/enterprise/audit-log/stats?days=30", headers=auth(admin_token))
    assert r.status_code == 200, r.text
    datos = r.json()["data"]
    desde = timeutil.utcnow_aware() - dt.timedelta(days=30)
    propias = [a for a in db.query(AuditLog).filter(AuditLog.organization_id == ORG).all()
               if a.created_at.replace(tzinfo=a.created_at.tzinfo or dt.timezone.utc) >= desde]
    assert datos["total_events"] == len(propias)
    assert "Ajena" not in datos["top_users"]
    assert datos["by_action"]["DELETE"] == sum(1 for a in propias if a.action == "DELETE")
