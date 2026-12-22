"""Importar desde Excel (PENDIENTE 98): clientes y contactos, personas, proyectos y tareas, y activos de la CMDB.

Por tipo: plantilla, vista previa con errores (sin guardar), confirmar (todo o nada, con auditoría), repetidos,
permiso, aislamiento entre empresas y fichero dañado. Los Excel se construyen aquí con openpyxl; las cabeceras van por
su clave (el motor acepta la clave y el título en es/en/zh).
"""
from io import BytesIO

import pytest
from openpyxl import Workbook, load_workbook

from tests.conftest import auth

_ASSET_CORRUPTO = "tests/assets/corrupt_file.xlsx"
_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
_BASE = {"clientes": "/api/v1/clients/import", "personas": "/api/v1/users/import",
         "proyectos": "/api/v1/projects/import", "cmdb": "/api/v1/sd/cmdb/import"}


def _xlsx(cabecera: list[str], *filas: list) -> bytes:
    libro = Workbook()
    hoja = libro.active
    hoja.append(cabecera)
    for fila in filas:
        hoja.append(list(fila))
    salida = BytesIO()
    libro.save(salida)
    return salida.getvalue()


def _subir(client, token, tipo: str, paso: str, contenido: bytes, nombre: str = "datos.xlsx", tipo_mime: str = _XLSX):
    return client.post(f"{_BASE[tipo]}/{paso}", headers=auth(token), files={"file": (nombre, contenido, tipo_mime)})


def _estados(data: dict) -> list[str]:
    return [f["estado"] for f in data["filas"]]


def _codigos(data: dict, numero: int) -> list[tuple]:
    fila = next(f for f in data["filas"] if f["fila"] == numero)
    return [(e["columna"], e["code"]) for e in fila["errores"]]


def _auditoria(db, recurso: str, accion: str = "CREATE") -> list:
    from app.models.enterprise import AuditLog
    db.expire_all()
    return db.query(AuditLog).filter(AuditLog.resource == recurso, AuditLog.action == accion).all()


# ── Comunes a los cuatro tipos ───────────────────────────────────────────────

@pytest.mark.parametrize("tipo", list(_BASE))
def test_plantilla_trae_cabecera_ejemplo_y_valores_admitidos(client, admin_token, tipo):
    r = client.get(f"{_BASE[tipo]}/template", headers=auth(admin_token))
    assert r.status_code == 200, r.text
    libro = load_workbook(BytesIO(r.content), read_only=True)
    assert len(libro.worksheets) == 2
    filas = list(libro.worksheets[0].iter_rows(values_only=True))
    assert len(filas) == 2, "cabecera y una fila de ejemplo"
    assert all(filas[0]) and any(v not in (None, "") for v in filas[1])
    # Las cabeceras son títulos traducidos, nunca la clave técnica con guion bajo.
    assert not any("_" in str(c) for c in filas[0])


@pytest.mark.parametrize("tipo", list(_BASE))
def test_fichero_danado_es_422_fichero_ilegible(client, admin_token, tipo):
    with open(_ASSET_CORRUPTO, "rb") as f:
        r = _subir(client, admin_token, tipo, "preview", f.read())
    assert r.status_code == 422, r.text
    assert r.json().get("code") == "fichero_ilegible"


@pytest.mark.parametrize("tipo", list(_BASE))
def test_otro_formato_y_columnas_que_faltan(client, admin_token, tipo):
    r = _subir(client, admin_token, tipo, "preview", b"a;b\n1;2\n", nombre="datos.csv", tipo_mime="text/csv")
    assert r.status_code == 422 and r.json().get("code") == "formato_no_soportado", r.text
    r = _subir(client, admin_token, tipo, "preview", _xlsx(["columna_que_no_existe"], ["x"]))
    assert r.status_code == 422 and r.json().get("code") == "importar_faltan_columnas", r.text


@pytest.mark.parametrize("tipo", list(_BASE))
def test_sin_permiso_403_en_plantilla_vista_previa_y_confirmar(client, dev_token, tipo):
    fichero = _xlsx(["x"], ["y"])
    assert client.get(f"{_BASE[tipo]}/template", headers=auth(dev_token)).status_code == 403
    assert _subir(client, dev_token, tipo, "preview", fichero).status_code == 403
    assert _subir(client, dev_token, tipo, "confirm", fichero).status_code == 403


def test_demasiadas_filas_segun_el_ajuste(client, admin_token, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "IMPORTAR_MAX_FILAS", 2)
    r = _subir(client, admin_token, "clientes", "preview", _xlsx(["nombre"], ["A"], ["B"], ["C"]))
    assert r.status_code == 422 and r.json().get("code") == "importacion_demasiadas_filas", r.text



def test_las_filas_vacias_se_saltan_y_el_numero_es_el_de_excel(client, admin_token):
    r = _subir(client, admin_token, "clientes", "preview", _xlsx(["nombre", "estado"], [None, None], ["X", "nada"]))
    assert r.status_code == 200, r.text
    assert [f["fila"] for f in r.json()["data"]["filas"]] == [3]

# ── Clientes y contactos ─────────────────────────────────────────────────────

_CLI = ["nombre", "nif", "estado", "contacto_nombre", "contacto_correo", "contacto_principal"]


def test_clientes_vista_previa_con_errores_no_guarda(client, admin_token, db):
    from app.models.clients import Client
    # La fila 2 no tiene nombre; la 3 trae tres errores.
    fichero = _xlsx(_CLI, [None, "B1", None, "Eva", None, None],
                    ["Importada SL", None, "durmiendo", "Eva", "eva@", "quizá"])
    r = _subir(client, admin_token, "clientes", "preview", fichero)
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert _estados(data) == ["error", "error"]
    assert ("nombre", "importar_obligatorio") in _codigos(data, 2)
    assert set(_codigos(data, 3)) >= {("estado", "importar_valor_no_permitido"),
                                      ("contacto_correo", "importar_correo_no_valido"),
                                      ("contacto_principal", "importar_valor_no_permitido")}
    assert data["totales"]["con_errores"] == 2
    db.expire_all()
    assert db.query(Client).filter(Client.name == "Importada SL").count() == 0
    r = _subir(client, admin_token, "clientes", "confirm", fichero)
    assert r.status_code == 422 and r.json().get("code") == "importar_hay_errores", r.text


def test_clientes_confirmar_crea_clientes_y_contactos_y_marca_repetidos(client, admin_token, db):
    from app.models.clients import Client, ClientContact
    fichero = _xlsx(_CLI, ["Nórdica Logística", "B11111111", "active", "Eva Ruiz", "eva@nordica.example", "sí"],
                    ["Nórdica Logística", None, None, "Pablo Sanz", "pablo@nordica.example", None])
    r = _subir(client, admin_token, "clientes", "preview", fichero)
    assert r.status_code == 200, r.text
    assert _estados(r.json()["data"]) == ["nueva", "nueva"]
    r = _subir(client, admin_token, "clientes", "confirm", fichero)
    assert r.status_code == 200, r.text
    assert r.json()["data"]["creados"] == {"clientes": 1, "contactos": 2}
    db.expire_all()
    cliente = db.query(Client).filter(Client.name == "Nórdica Logística").one()
    assert db.query(ClientContact).filter(ClientContact.client_id == cliente.id).count() == 2
    assert any((a.resource_id == cliente.id) for a in _auditoria(db, "client"))
    assert _auditoria(db, "importacion", "IMPORT")
    # Mismo fichero otra vez: todo repetido, nada que importar, nada duplicado.
    r = _subir(client, admin_token, "clientes", "preview", fichero)
    assert _estados(r.json()["data"]) == ["repetida", "repetida"]
    r = _subir(client, admin_token, "clientes", "confirm", fichero)
    assert r.status_code == 422 and r.json().get("code") == "importar_nada_que_importar", r.text
    db.expire_all()
    assert db.query(Client).filter(Client.name == "Nórdica Logística").count() == 1


def test_clientes_aislamiento_entre_empresas(client, seed_multitenant, admin_token, db):
    """Un cliente con el mismo nombre en otra empresa no cuenta como repetido aquí."""
    from app.models.clients import Client
    db.add(Client(organization_id="org-b-test", name="Solo De B SA"))
    db.commit()
    r = _subir(client, admin_token, "clientes", "preview", _xlsx(["nombre"], ["Solo De B SA"]))
    assert r.status_code == 200, r.text
    assert _estados(r.json()["data"]) == ["nueva"]


# ── Personas ─────────────────────────────────────────────────────────────────

_PER = ["correo", "nombre_completo", "rol", "departamento", "responsable"]


def test_personas_vista_previa_con_errores(client, admin_token):
    fichero = _xlsx(_PER, ["mal@", "Sin Correo", "employee", None, None],
                    ["yo.mismo@empresa.example", "Yo Mismo", "becario", None, "yo.mismo@empresa.example"],
                    ["otra@empresa.example", "Otra", None, None, "nadie@empresa.example"])
    r = _subir(client, admin_token, "personas", "preview", fichero)
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert _estados(data) == ["error", "error", "error"]
    assert ("correo", "importar_correo_no_valido") in _codigos(data, 2)
    assert set(_codigos(data, 3)) >= {("rol", "importar_valor_no_permitido"),
                                      ("responsable", "importar_responsable_propio")}
    assert ("responsable", "importar_no_encontrado") in _codigos(data, 4)


def test_personas_confirmar_con_responsable_del_mismo_fichero_y_repetidos(client, admin_token, db):
    from app.models.user import User
    fichero = _xlsx(_PER, ["jefa.imp@empresa.example", "Jefa Importada", "pm", "Consultoría", None],
                    ["persona.imp@empresa.example", "Persona Importada", None, "Consultoría",
                     "jefa.imp@empresa.example"],
                    ["admin@contecflow.com", "Ya Existe", None, None, None])
    r = _subir(client, admin_token, "personas", "preview", fichero)
    assert r.status_code == 200, r.text
    assert _estados(r.json()["data"]) == ["nueva", "nueva", "repetida"]
    r = _subir(client, admin_token, "personas", "confirm", fichero)
    assert r.status_code == 200, r.text
    assert r.json()["data"]["creados"] == {"personas": 2}
    db.expire_all()
    jefa = db.query(User).filter(User.email == "jefa.imp@empresa.example").one()
    persona = db.query(User).filter(User.email == "persona.imp@empresa.example").one()
    assert persona.manager_id == jefa.id and persona.department == "Consultoría"
    assert {a.resource_id for a in _auditoria(db, "user")} >= {jefa.id, persona.id}


def test_personas_aislamiento_responsable_de_otra_empresa(client, seed_multitenant, admin_token):
    fichero = _xlsx(_PER, ["nueva.a@empresa.example", "Nueva A", None, None, "outsider@example.com"])
    r = _subir(client, admin_token, "personas", "preview", fichero)
    assert r.status_code == 200, r.text
    assert ("responsable", "importar_no_encontrado") in _codigos(r.json()["data"], 2)


def test_personas_hr_no_puede_importar(client, hr_token):
    assert client.get(f"{_BASE['personas']}/template", headers=auth(hr_token)).status_code == 403


# ── Proyectos y tareas ───────────────────────────────────────────────────────

_PRY = ["proyecto_codigo", "proyecto_nombre", "responsable", "inicio", "fin", "tarea_titulo", "tarea_responsable"]


def test_proyectos_vista_previa_con_errores(client, admin_token):
    fichero = _xlsx(_PRY, ["IMP-ERR", None, "pm@contecflow.com", "2027-02-01", "2027-01-01", None, None],
                    ["IMP-ERR2", "Con fecha mala", None, "ayer", None, None, "nadie@empresa.example"])
    r = _subir(client, admin_token, "proyectos", "preview", fichero)
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert _estados(data) == ["error", "error"]
    codigos2 = {c for _, c in _codigos(data, 2)}
    assert {"importar_obligatorio", "fecha_fin_anterior_a_inicio"} <= codigos2
    assert ("inicio", "importar_fecha_no_valida") in _codigos(data, 3)


def test_proyectos_confirmar_crea_proyecto_y_tareas_y_marca_repetidas(client, admin_token, db):
    from app.models.project import Project
    from app.models.task import Task
    fichero = _xlsx(_PRY, ["IMP-01", "Implantación del ERP", "pm@contecflow.com", "2027-01-11", "2027-06-30",
                           "Toma de requisitos", "dev@contecflow.com"],
                    ["IMP-01", None, None, None, None, "Diseño", None])
    r = _subir(client, admin_token, "proyectos", "preview", fichero)
    assert r.status_code == 200, r.text
    assert _estados(r.json()["data"]) == ["nueva", "nueva"]
    r = _subir(client, admin_token, "proyectos", "confirm", fichero)
    assert r.status_code == 200, r.text
    assert r.json()["data"]["creados"] == {"proyectos": 1, "tareas": 2}
    db.expire_all()
    proyecto = db.query(Project).filter(Project.code == "IMP-01").one()
    assert db.query(Task).filter(Task.project_id == proyecto.id).count() == 2
    assert any(a.resource_id == proyecto.id for a in _auditoria(db, "project"))
    r = _subir(client, admin_token, "proyectos", "preview", fichero)
    assert _estados(r.json()["data"]) == ["repetida", "repetida"]


def test_proyectos_todo_o_nada(client, admin_token, db, monkeypatch):
    """Si una fila falla al confirmar, no queda nada de las anteriores."""
    from app.models.project import Project
    from app.services import project_service as mod  # el motor lo importa al usarlo
    original = mod.save_new_project
    llamadas = []

    def _falla_la_segunda(db_, datos, usuario):
        llamadas.append(datos.code)
        if len(llamadas) == 2:
            raise ValueError("fallo simulado")
        return original(db_, datos, usuario)

    monkeypatch.setattr(mod, "save_new_project", _falla_la_segunda)
    fichero = _xlsx(_PRY, ["IMP-TN1", "Uno", None, None, None, None, None],
                    ["IMP-TN2", "Dos", None, None, None, None, None])
    r = _subir(client, admin_token, "proyectos", "confirm", fichero)
    assert r.status_code == 422, r.text
    assert r.json().get("code") == "importar_fila_fallida"
    db.expire_all()
    assert db.query(Project).filter(Project.code.in_(["IMP-TN1", "IMP-TN2"])).count() == 0


def test_proyectos_aislamiento_tarea_de_proyecto_de_otra_empresa(client, seed_multitenant, admin_token):
    """PRJ-TB es de la otra empresa: aquí no existe, así que pide el nombre para crearlo (no le añade tareas)."""
    fichero = _xlsx(_PRY, ["PRJ-TB", None, None, None, None, "Tarea colada", None])
    r = _subir(client, admin_token, "proyectos", "preview", fichero)
    assert r.status_code == 200, r.text
    assert ("proyecto_nombre", "importar_obligatorio") in _codigos(r.json()["data"], 2)


# ── Activos de la CMDB ───────────────────────────────────────────────────────

_CMDB = ["nombre", "tipo", "criticidad", "proyecto", "responsable"]


def test_cmdb_vista_previa_con_errores(client, admin_token):
    fichero = _xlsx(_CMDB, ["Router planta 2", "tostadora", None, None, None],
                    [None, "server", "altísima", "NO-EXISTE", "nadie@empresa.example"])
    r = _subir(client, admin_token, "cmdb", "preview", fichero)
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert ("tipo", "importar_valor_no_permitido") in _codigos(data, 2)
    assert set(_codigos(data, 3)) >= {("nombre", "importar_obligatorio"),
                                      ("criticidad", "importar_valor_no_permitido"),
                                      ("proyecto", "importar_no_encontrado"),
                                      ("responsable", "importar_no_encontrado")}


def test_cmdb_confirmar_y_repetidos(client, admin_token, db):
    from app.models.service_desk.cmdb import ConfigurationItem
    fichero = _xlsx(_CMDB, ["BD de facturación", "database", "high", None, "pm@contecflow.com"])
    r = _subir(client, admin_token, "cmdb", "confirm", fichero)
    assert r.status_code == 200, r.text
    assert r.json()["data"]["creados"] == {"activos": 1}
    db.expire_all()
    ci = db.query(ConfigurationItem).filter(ConfigurationItem.name == "BD de facturación").one()
    assert ci.code, "recibe su código de la numeración"
    r = _subir(client, admin_token, "cmdb", "preview", fichero)
    assert _estados(r.json()["data"]) == ["repetida"]


def test_cmdb_aislamiento_proyecto_de_otra_empresa(client, seed_multitenant, admin_token):
    fichero = _xlsx(_CMDB, ["Servidor B", "server", None, "PRJ-TB", None])
    r = _subir(client, admin_token, "cmdb", "preview", fichero)
    assert r.status_code == 200, r.text
    assert ("proyecto", "importar_no_encontrado") in _codigos(r.json()["data"], 2)
