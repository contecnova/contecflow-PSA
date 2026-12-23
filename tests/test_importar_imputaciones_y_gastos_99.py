"""Importar desde Excel imputaciones de horas y gastos (PENDIENTE 99), el historial y los permisos por tipo.

Los dos tipos que solo tenía la importación CSV antigua (retirada): cada fila es de quien importa, como su alta a mano,
y pasa por su servicio de alta. Por tipo: plantilla, vista previa con errores (sin guardar), confirmar con auditoría y
trabajo en el historial, repetidos, permiso y aislamiento entre empresas. Además: el permiso de importar clientes es el
de darlos de alta (admin y PM) y las rutas CSV antiguas ya no existen.
"""
from io import BytesIO

import pytest
from openpyxl import Workbook, load_workbook

from app.core import timeutil
from tests.conftest import auth

pytestmark = pytest.mark.usefixtures("reloj_fijo")

_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
_BASE = {"imputaciones": "/api/v1/imputations/import", "gastos": "/api/v1/expenses/import"}
_IMP = ["fecha", "proyecto", "tarea", "horas", "descripcion"]
_GAS = ["fecha", "categoria", "descripcion", "importe", "moneda", "proyecto", "facturable"]


def _xlsx(cabecera: list[str], *filas: list) -> bytes:
    libro = Workbook()
    hoja = libro.active
    hoja.append(cabecera)
    for fila in filas:
        hoja.append(list(fila))
    salida = BytesIO()
    libro.save(salida)
    return salida.getvalue()


def _subir(client, token, tipo: str, paso: str, contenido: bytes):
    return client.post(f"{_BASE[tipo]}/{paso}", headers=auth(token), files={"file": ("datos.xlsx", contenido, _XLSX)})


def _estados(data: dict) -> list[str]:
    return [f["estado"] for f in data["filas"]]


def _codigos(data: dict, numero: int) -> set[tuple]:
    fila = next(f for f in data["filas"] if f["fila"] == numero)
    return {(e["columna"], e["code"]) for e in fila["errores"]}


def _hoy(db):
    """«Hoy» en la zona de la persona, como el alta (una fecha de UTC podría ser futura para ella)."""
    from app.core.timeutil import today_for_user
    from app.models.user import User
    return today_for_user(db.get(User, "dev-test-id")).isoformat()


def _auditoria(db, recurso: str, accion: str = "CREATE") -> list:
    from app.models.enterprise import AuditLog
    db.expire_all()
    return db.query(AuditLog).filter(AuditLog.resource == recurso, AuditLog.action == accion).all()


def _trabajos(db, tipo: str) -> list:
    from app.models.billing_reports import ImportJob
    db.expire_all()
    return db.query(ImportJob).filter(ImportJob.entity_type == tipo).all()


# ── Comunes a los dos tipos ──────────────────────────────────────────────────

@pytest.mark.parametrize("tipo", list(_BASE))
def test_plantilla_en_el_idioma_y_sin_claves_tecnicas(client, dev_token, tipo):
    r = client.get(f"{_BASE[tipo]}/template", headers=auth(dev_token))
    assert r.status_code == 200, r.text
    libro = load_workbook(BytesIO(r.content), read_only=True)
    filas = list(libro.worksheets[0].iter_rows(values_only=True))
    assert len(filas) == 2 and all(filas[0])
    assert not any("_" in str(c) for c in filas[0])


@pytest.mark.parametrize("tipo", list(_BASE))
def test_sin_sesion_401(client, tipo):
    assert client.get(f"{_BASE[tipo]}/template").status_code == 401


def test_las_rutas_csv_antiguas_ya_no_existen(client, admin_token):
    for metodo, ruta in (("GET", "/api/v1/billing-reports/import/template/projects"),
                         ("POST", "/api/v1/billing-reports/import/validate"),
                         ("POST", "/api/v1/billing-reports/import/execute")):
        assert client.request(metodo, ruta, headers=auth(admin_token)).status_code in (404, 405), ruta


# ── Imputaciones ─────────────────────────────────────────────────────────────

def test_imputaciones_vista_previa_con_las_reglas_del_alta(client, seed_multitenant, dev_token, db):
    """Sin guardar: horas, proyecto que no existe, tarea de otra empresa, fecha futura y proyecto sin pertenencia."""
    from datetime import timedelta

    from app.models.imputation import Imputation
    futura = (timeutil.today() + timedelta(days=30)).isoformat()
    fichero = _xlsx(_IMP, [_hoy(db), "PRJ-TA", "TSK-TA001", 0, "x"],
                    [_hoy(db), "NO-EXISTE", None, 2, "x"],
                    [_hoy(db), "PRJ-TA", "TSK-TB001", 2, "x"],
                    [futura, "PRJ-TA", "TSK-TA001", 2, "x"],
                    [_hoy(db), "PRJ-TA", None, 2, "sin tarea: el empleado no es miembro ni PM"])
    r = _subir(client, dev_token, "imputaciones", "preview", fichero)
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert _estados(data) == ["error"] * 5
    assert ("horas", "importar_numero_no_valido") in _codigos(data, 2)
    assert ("proyecto", "importar_no_encontrado") in _codigos(data, 3)
    assert ("tarea", "importar_no_encontrado") in _codigos(data, 4)
    assert ("fecha", "imputar_fecha_futura") in _codigos(data, 5)
    assert ("proyecto", "imputar_proyecto_no_asignado") in _codigos(data, 6)
    db.expire_all()
    assert db.query(Imputation).filter(Imputation.user_id == "dev-test-id").count() == 0
    r = _subir(client, dev_token, "imputaciones", "confirm", fichero)
    assert r.status_code == 422 and r.json().get("code") == "importar_hay_errores", r.text
    # La importación que no entró queda en el historial con sus errores.
    fallidos = _trabajos(db, "imputaciones")
    assert len(fallidos) == 1 and str(fallidos[0].status.value) == "failed" and fallidos[0].failed_rows == 5
    assert "imputar_fecha_futura" in fallidos[0].errors


def test_imputaciones_confirmar_son_de_quien_importa_con_auditoria_e_historial(client, seed_multitenant, dev_token, db):
    from app.models.imputation import Imputation
    fichero = _xlsx(_IMP, [_hoy(db), "PRJ-TA", "TSK-TA001", 2.5, "Toma de requisitos"])
    r = _subir(client, dev_token, "imputaciones", "preview", fichero)
    assert r.status_code == 200, r.text
    assert _estados(r.json()["data"]) == ["nueva"]
    r = _subir(client, dev_token, "imputaciones", "confirm", fichero)
    assert r.status_code == 200, r.text
    assert r.json()["data"]["creados"] == {"imputaciones": 1}
    db.expire_all()
    imputacion = db.query(Imputation).filter(Imputation.task_id == "task-a-test").one()
    assert imputacion.user_id == "dev-test-id" and imputacion.hours == 2.5
    assert imputacion.hourly_rate_snapshot, "pasa por el alta común: tarifa congelada"
    assert any(a.resource_id == imputacion.id for a in _auditoria(db, "imputation"))
    assert _auditoria(db, "importacion", "IMPORT")
    hechos = _trabajos(db, "imputaciones")
    assert len(hechos) == 1 and hechos[0].succeeded == 1 and hechos[0].created_by == "dev-test-id"
    assert hechos[0].filename is None, "sin el nombre del fichero (RGPD)"
    # El mismo fichero otra vez: repetida, nada que importar, sin duplicar ni nuevo trabajo.
    r = _subir(client, dev_token, "imputaciones", "preview", fichero)
    assert _estados(r.json()["data"]) == ["repetida"]
    r = _subir(client, dev_token, "imputaciones", "confirm", fichero)
    assert r.status_code == 422 and r.json().get("code") == "importar_nada_que_importar", r.text
    db.expire_all()
    assert db.query(Imputation).filter(Imputation.task_id == "task-a-test").count() == 1
    assert len(_trabajos(db, "imputaciones")) == 1


def test_imputaciones_la_misma_dos_veces_en_el_fichero_es_error(client, seed_multitenant, dev_token, db):
    fichero = _xlsx(_IMP, [_hoy(db), "PRJ-TA", "TSK-TA001", 2, "a"], [_hoy(db), "PRJ-TA", "TSK-TA001", 3, "b"])
    r = _subir(client, dev_token, "imputaciones", "preview", fichero)
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert _estados(data) == ["nueva", "error"]
    assert ("fecha", "imputacion_duplicada") in _codigos(data, 3)


def test_imputaciones_aislamiento_proyecto_de_otra_empresa(client, seed_multitenant, admin_token, db):
    r = _subir(client, admin_token, "imputaciones", "preview", _xlsx(_IMP, [_hoy(db), "PRJ-TB", None, 2, "x"]))
    assert r.status_code == 200, r.text
    assert ("proyecto", "importar_no_encontrado") in _codigos(r.json()["data"], 2)


# ── Gastos ───────────────────────────────────────────────────────────────────

def test_gastos_vista_previa_con_errores_no_guarda(client, seed_multitenant, dev_token, db):
    from app.models.expenses import Expense
    fichero = _xlsx(_GAS, [_hoy(db), "travel", "Taxi", 0, None, None, None],
                    [_hoy(db), "categoría inventada", "Taxi", 10, "XXX", "NO-EXISTE", None],
                    [_hoy(db), "travel", None, 10, None, None, None])
    r = _subir(client, dev_token, "gastos", "preview", fichero)
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert _estados(data) == ["error"] * 3
    assert ("importe", "importar_numero_no_valido") in _codigos(data, 2)
    assert _codigos(data, 3) >= {("categoria", "importar_valor_no_permitido"),
                                 ("moneda", "importar_valor_no_permitido"),
                                 ("proyecto", "importar_no_encontrado")}
    assert ("descripcion", "importar_obligatorio") in _codigos(data, 4)
    db.expire_all()
    assert db.query(Expense).filter(Expense.user_id == "dev-test-id").count() == 0


def test_gastos_confirmar_en_borrador_con_auditoria_e_historial(client, seed_multitenant, dev_token, pm_token, db):
    from app.models.expenses import Expense, ExpenseStatus
    fichero = _xlsx(_GAS, [_hoy(db), "travel", "Tren a Barcelona", 45.5, "EUR", "PRJ-TA", "sí"])
    r = _subir(client, dev_token, "gastos", "preview", fichero)
    assert r.status_code == 200, r.text
    assert _estados(r.json()["data"]) == ["nueva"]
    r = _subir(client, dev_token, "gastos", "confirm", fichero)
    assert r.status_code == 200, r.text
    assert r.json()["data"]["creados"] == {"gastos": 1}
    db.expire_all()
    gasto = db.query(Expense).filter(Expense.description == "Tren a Barcelona").one()
    assert gasto.user_id == "dev-test-id" and gasto.status == ExpenseStatus.draft
    assert gasto.code.startswith("EXP") and gasto.project_id == "project-a-test" and gasto.is_billable
    assert any(a.resource_id == gasto.id for a in _auditoria(db, "expense"))
    r = _subir(client, dev_token, "gastos", "preview", fichero)
    assert _estados(r.json()["data"]) == ["repetida"]
    # El historial lo ve quien tiene `integraciones.importar`, con el nombre de quien importó (nunca su id).
    r = client.get("/api/v1/billing-reports/import/jobs", headers=auth(pm_token))
    assert r.status_code == 200, r.text
    trabajo = next(j for j in r.json()["items"] if j["entity_type"] == "gastos")
    assert trabajo["created_by_name"] == "Dev Test" and trabajo["creados"] == {"gastos": 1}
    assert trabajo["status"] == "completed" and trabajo["succeeded"] == 1


def test_gastos_proyecto_cerrado_lo_dice_la_vista_previa(client, seed_multitenant, dev_token, db):
    from app.models.project import Project, ProjectStatus
    proyecto = db.get(Project, "project-a-test")
    proyecto.status = ProjectStatus.closed
    db.commit()
    r = _subir(client, dev_token, "gastos", "preview",
               _xlsx(_GAS, [_hoy(db), "travel", "Taxi", 12, None, "PRJ-TA", None]))
    assert r.status_code == 200, r.text
    assert ("proyecto", "gasto_facturable_proyecto_cerrado") in _codigos(r.json()["data"], 2)


def test_gastos_aislamiento_proyecto_de_otra_empresa(client, seed_multitenant, dev_token, db):
    r = _subir(client, dev_token, "gastos", "preview", _xlsx(_GAS, [_hoy(db), "travel", "Taxi", 12, None, "PRJ-TB", None]))
    assert r.status_code == 200, r.text
    assert ("proyecto", "importar_no_encontrado") in _codigos(r.json()["data"], 2)


# ── Permisos: importar es exactamente dar de alta ────────────────────────────

def test_clientes_solo_quien_puede_darlos_de_alta(client, hr_token, pm_token):
    """RRHH tiene `clientes.gestionar` pero el alta de clientes es de admin y PM: antes veía el botón y cada fila
    fallaba; ahora la ruta le dice 403 desde la plantilla."""
    fichero = _xlsx(["nombre"], ["Cliente de RRHH"])
    assert client.get("/api/v1/clients/import/template", headers=auth(hr_token)).status_code == 403
    r = client.post("/api/v1/clients/import/preview", headers=auth(hr_token),
                    files={"file": ("datos.xlsx", fichero, _XLSX)})
    assert r.status_code == 403 and r.json()["params"] == {"capacidad": "clientes.dirigir"}, r.text
    assert client.get("/api/v1/clients/import/template", headers=auth(pm_token)).status_code == 200


def test_el_historial_es_de_quien_tiene_integraciones_importar(client, dev_token):
    r = client.get("/api/v1/billing-reports/import/jobs", headers=auth(dev_token))
    assert r.status_code == 403 and r.json()["params"] == {"capacidad": "integraciones.importar"}
