"""Las credenciales de e-firma de un cliente eran el valor global del despliegue.

Auditoría 2026-08 (P3-22). `endpoints/esign.py` tenía dos ayudantes locales que
buscaban `AppSetting` así:

    db.query(AppSetting).filter(AppSetting.key == key).first()

**Sin organización.** Y lo que guardan son las credenciales de DocuSign y de
Adobe Sign de cada cliente: su `integration_key`, su `secret_key`, su
`account_id` y —lo más grave— los **tokens de acceso y de refresco** que
devuelve el OAuth.

Tres consecuencias, en orden de gravedad:

1. La escritura creaba la fila con `organization_id` a NULL, que en
   `AppSetting` significa «valor global del despliegue». El primer cliente que
   configurara su DocuSign lo dejaba como valor de **todos**.
2. La lectura devolvía la primera fila con esa clave, sin mirar de quién es. Un
   cliente firmaba con la cuenta de DocuSign de otro.
3. Al completar el OAuth, el token de acceso de un cliente quedaba guardado
   como global: cualquier otro enviaba sobres con su token.

## La señal que explica por qué la comprobación nunca se escribió

Las **nueve** funciones que usaban esos ayudantes recibían el sujeto y lo
descartaban con `_: User = Depends(...)`. Nueve de nueve. No había a quién
preguntarle la organización porque el parámetro no tenía nombre — es el mismo
descarte que dejó sin comprobar el coste activo de un usuario.

## La regla

La que ya usa el resto del repositorio para `AppSetting`: **lo propio si
existe, y si no el global**, que es el valor que trae el despliegue. La
escritura, siempre en lo propio. Así las filas globales que ya existen siguen
sirviendo de respaldo y no se rompe ningún despliegue en marcha.
"""
from __future__ import annotations

import ast
import io

import pytest

ORG = "org-firma-mia"
OTRA = "org-firma-ajena"

CLAVE = "esign.docusign_integration_key"
CLAVE_TOKEN = "esign.docusign_access_token"


@pytest.fixture(autouse=True)
def _empresas(db):
    """Las dos organizaciones y la persona que guarda existen (claves ajenas, como en PostgreSQL)."""
    from tests.conftest import organizaciones, usuario_de_prueba
    organizaciones(db, ORG, OTRA)
    usuario_de_prueba(db, "u-firma", ORG)
    db.commit()


class _Usuario:
    def __init__(self, organization_id, uid="u-firma"):
        self.id = uid
        self.organization_id = organization_id
        self.is_superadmin = False


# -- Dónde vive -----------------------------------------------------------------
#
# D-16 resto completo (01-12-2026, migración 258): las credenciales de e-firma ya no son filas
# de `app_settings`; son la credencial `docusign`/`adobe_sign` del almacén común (y los tokens
# OAuth, `interno.docusign`/`interno.adobe_sign`). La regla no cambia: lo propio y, si no, lo global.

def _credencial(db, org, valor):
    """La credencial `docusign.integration_key` de `org` (o la global), cifrada, como la guarda el almacén."""
    from app.core.encryption import encrypt_value
    from app.models.settings import IntegrationCredential
    fila = IntegrationCredential(provider="docusign", key="integration_key", organization_id=org, is_secret=True,
                                 value_encrypted=encrypt_value(valor) if valor else "")
    if org is not None:
        db.add(fila)
        return
    # `integration_credentials` no es de las tablas con `_tenant_filter_include_global` (como era
    # `app_settings`): sin declararla, el sellado del flush le pone la empresa de la sesión.
    from tests.conftest import fila_global
    with fila_global(db):
        db.add(fila)
        db.flush()


def _filas(db):
    from app.models.settings import IntegrationCredential
    return db.query(IntegrationCredential).filter_by(provider="docusign", key="integration_key").all()


# -- La lectura --------------------------------------------------------------

def test_EL_HALLAZGO_no_se_lee_la_credencial_de_otro_cliente(db):
    from app.services import esign_service as svc

    _credencial(db, OTRA, "LA-DE-OTRO")
    db.commit()

    assert svc.ajuste_de_firma(db, _Usuario(ORG), CLAVE) is None, (
        "se está leyendo la credencial de DocuSign de otro cliente")

    svc.guardar_ajuste_de_firma(db, _Usuario(ORG), CLAVE, "LA-MIA")
    db.commit()
    assert svc.ajuste_de_firma(db, _Usuario(ORG), CLAVE) == "LA-MIA"
    # Y la del otro sigue intacta.
    assert svc.ajuste_de_firma(db, _Usuario(OTRA), CLAVE) == "LA-DE-OTRO"


def test_ya_no_hay_credenciales_de_firma_en_app_settings(db):
    """D-16 (migración 258): guardar no escribe en `app_settings`; leer no lo mira."""
    from app.models.settings import AppSetting
    from app.services import esign_service as svc

    db.add(AppSetting(key=CLAVE, value="UNA-FILA-VIEJA", organization_id=ORG))
    db.commit()
    assert svc.ajuste_de_firma(db, _Usuario(ORG), CLAVE) is None
    svc.guardar_ajuste_de_firma(db, _Usuario(ORG), CLAVE, "LA-MIA")
    db.commit()
    assert [f.value for f in db.query(AppSetting).filter(AppSetting.key == CLAVE)] == ["UNA-FILA-VIEJA"]
    assert svc.ajuste_de_firma(db, _Usuario(ORG), CLAVE) == "LA-MIA"


def test_el_valor_global_sirve_de_respaldo(db):
    """NULL es el valor del despliegue.

    Importa porque las filas que ya existen en un despliegue en marcha son
    globales, y tienen que seguir funcionando.
    """
    from app.services import esign_service as svc

    _credencial(db, None, "LA-DEL-DESPLIEGUE")
    db.commit()

    assert svc.ajuste_de_firma(db, _Usuario(ORG), CLAVE) == "LA-DEL-DESPLIEGUE"

    # Y lo propio manda sobre el global.
    svc.guardar_ajuste_de_firma(db, _Usuario(ORG), CLAVE, "LA-MIA")
    db.commit()
    assert svc.ajuste_de_firma(db, _Usuario(ORG), CLAVE) == "LA-MIA"
    # Sin tocar el global, que sigue sirviendo a los demás.
    assert svc.ajuste_de_firma(db, _Usuario(OTRA), CLAVE) == "LA-DEL-DESPLIEGUE"


def test_un_valor_vacio_no_cuenta_como_configurado(db):
    """Se conserva del original: vacío no cuenta y cae al global."""
    from app.services import esign_service as svc

    _credencial(db, ORG, "")
    _credencial(db, None, "LA-DEL-DESPLIEGUE")
    db.commit()

    # La propia está vacía, así que cae al global.
    assert svc.ajuste_de_firma(db, _Usuario(ORG), CLAVE) == "LA-DEL-DESPLIEGUE"


# -- La escritura ------------------------------------------------------------

def test_EL_HALLAZGO_guardar_no_deja_la_credencial_como_global(db):
    """Era el defecto de raíz: la fila nueva salía con la organización a NULL."""
    from app.services import esign_service as svc

    svc.guardar_ajuste_de_firma(db, _Usuario(ORG), CLAVE, "LA-MIA")
    db.commit()

    (fila,) = _filas(db)
    assert fila.organization_id == ORG, (
        "la credencial se ha guardado como valor global del despliegue")

    # Y otro cliente no la ve.
    assert svc.ajuste_de_firma(db, _Usuario(OTRA), CLAVE) is None


def test_EL_HALLAZGO_el_token_de_oauth_tampoco_es_global(db):
    """El peor de los tres: enviar sobres con el token de otro cliente."""
    from app.models.settings import IntegrationCredential
    from app.services import esign_service as svc

    svc.guardar_ajuste_de_firma(db, _Usuario(ORG), CLAVE_TOKEN, "tok-mio")
    svc.guardar_ajuste_de_firma(db, _Usuario(OTRA), CLAVE_TOKEN, "tok-suyo")
    db.commit()

    assert svc.ajuste_de_firma(db, _Usuario(ORG), CLAVE_TOKEN) == "tok-mio"
    assert svc.ajuste_de_firma(db, _Usuario(OTRA), CLAVE_TOKEN) == "tok-suyo"
    # D-16: secreto interno de la empresa, cifrado, en el almacén común.
    filas = db.query(IntegrationCredential).filter_by(provider="interno.docusign", key="access_token").all()
    assert {f.organization_id for f in filas} == {ORG, OTRA}
    assert all(f.value_encrypted.startswith(("v2:", "kmsv1:")) and not f.value for f in filas)


def test_guardar_dos_veces_actualiza_y_no_duplica(db):
    from app.core.encryption import decrypt_value
    from app.services import esign_service as svc

    svc.guardar_ajuste_de_firma(db, _Usuario(ORG), CLAVE, "primera")
    db.commit()
    svc.guardar_ajuste_de_firma(db, _Usuario(ORG), CLAVE, "segunda")
    db.commit()

    filas = _filas(db)
    assert len(filas) == 1
    # Los secretos se guardan cifrados; se compara descifrado.
    assert decrypt_value(filas[0].value_encrypted) == "segunda"


def test_guardar_no_confirma(db):
    """No confirma: la frontera de transacción es `guardar_ajustes_de_firma`."""
    from app.services import esign_service as svc

    svc.guardar_ajuste_de_firma(db, _Usuario(ORG), CLAVE, "sin-confirmar")
    db.rollback()

    assert _filas(db) == []


def test_un_sujeto_sin_organizacion_escribe_el_global(db):
    """El único sitio donde puede escribir, y coincide con lo de antes."""
    from app.services import esign_service as svc

    svc.guardar_ajuste_de_firma(db, _Usuario(None), CLAVE, "sin-org")
    db.commit()

    (fila,) = _filas(db)
    assert fila.organization_id is None
    assert svc.ajuste_de_firma(db, _Usuario(None), CLAVE) == "sin-org"


def test_guardar_una_credencial_de_firma_queda_auditado(db):
    """D-16: el cambio deja rastro en la auditoría común de credenciales (sin el valor)."""
    from app.models.enterprise import AuditLog
    from app.services import esign_service as svc

    svc.guardar_ajuste_de_firma(db, _Usuario(ORG), "esign.docusign_secret_key", "valor-que-no-se-ve")
    svc.guardar_ajuste_de_firma(db, _Usuario(ORG), CLAVE_TOKEN, "tok-que-no-se-ve")
    db.commit()
    filas = db.query(AuditLog).filter(AuditLog.resource.like("%integration%")).all()
    assert len(filas) >= 2
    assert not any("no-se-ve" in str(f.new_values) for f in filas)


# -- El estructural: ninguna de las nueve descarta ya el sujeto -------------

def test_EL_ESTRUCTURAL_ninguna_funcion_de_ajustes_descarta_el_sujeto():
    """Nueve de nueve lo recibían y lo tiraban con `_: User = Depends(...)`.

    Si alguien escribe una décima con el sujeto sin nombre, esto se pone en
    rojo — y esa es la forma exacta en la que se perdió la comprobación.
    """
    ruta = "app/api/v1/endpoints/esign.py"
    arbol = ast.parse(io.open(ruta, encoding="utf-8").read())

    AYUDANTES = {"_get_esign_setting", "_set_esign_setting"}
    culpables = []
    for f in arbol.body:
        if not isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if f.name in AYUDANTES:
            continue
        usa = any(
            isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
            and n.func.id in AYUDANTES
            for n in ast.walk(f)
        )
        if not usa:
            continue
        nombres = {a.arg for a in f.args.args}
        if "current_user" not in nombres:
            culpables.append(f"{f.name} (linea {f.lineno}): {sorted(nombres)}")

    assert not culpables, (
        "estas funciones leen o escriben ajustes de e-firma sin recibir el "
        "sujeto con nombre, así que no pueden acotar por organización:\n  "
        + "\n  ".join(culpables))


def test_las_claves_viven_en_un_solo_sitio():
    """Estaban duplicadas como literales en el endpoint."""
    from app.api.v1.endpoints import esign
    from app.services import esign_service as svc

    assert esign._ESIGN_KEYS is svc.CLAVES_DE_FIRMA
    assert esign._SECRET_KEYS is svc.CLAVES_SECRETAS
    # Las dos secretas están entre las siete que se exponen.
    assert svc.CLAVES_SECRETAS <= set(svc.CLAVES_DE_FIRMA)


@pytest.mark.parametrize("clave", [
    "esign.docusign_secret_key",
    "esign.adobe_sign_client_secret",
])
def test_las_secretas_son_las_dos_que_no_se_devuelven_en_claro(clave):
    from app.services import esign_service as svc

    assert clave in svc.CLAVES_SECRETAS
