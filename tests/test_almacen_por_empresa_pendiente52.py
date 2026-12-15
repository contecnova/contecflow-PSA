"""PENDIENTE 52: almacenamiento S3 por empresa (docs/ALMACENAMIENTO.md).

Con un doble de S3 propio (moto no está en las dependencias): cada bucket es un diccionario y el doble anota el cifrado
pedido en cada escritura. Se comprueba el enrutador (`s3_service.file_storage`), la prueba de conexión, la activación,
la migración entre destinos (progreso, cursor, reanudar, bloqueo legal, renombrado con la empresa), el borrado en los dos
destinos, las guardas de la API, la cadena de auditoría y la migración 284 ida y vuelta.
"""
from __future__ import annotations

import importlib.util
import io
import re
from pathlib import Path

import pytest
from botocore.exceptions import ClientError

from app.services import almacen_migracion as mig
from app.services import almacen_por_empresa as alm
from app.services import s3_service
from tests.conftest import auth

RAIZ = Path(__file__).resolve().parent.parent
ORG = "1"
URL = "/api/v1/settings/almacen"


# ── Doble de S3 ───────────────────────────────────────────────────────────────

class ClienteS3Doble:
    """Lo que usa la aplicación de boto3, sobre diccionarios (`BUCKETS[bucket][clave] = (bytes, cifrado)`)."""

    def __init__(self, buckets: dict, bucket: str):
        self.buckets, self.bucket = buckets, bucket
        self.fallar_put = False

    def _b(self, Bucket):  # noqa: N803 — firma de boto3
        if Bucket not in self.buckets:
            raise ClientError({"Error": {"Code": "NoSuchBucket"}}, "HeadBucket")
        return self.buckets[Bucket]

    def head_bucket(self, Bucket):  # noqa: N803
        self._b(Bucket)
        return {}

    def put_object(self, Bucket, Key, Body, ContentType=None, Metadata=None, **cifrado):  # noqa: N803
        if self.fallar_put:
            raise ClientError({"Error": {"Code": "InternalError"}}, "PutObject")
        self._b(Bucket)[Key] = (bytes(Body), cifrado.get("ServerSideEncryption"))
        return {}

    def get_object(self, Bucket, Key):  # noqa: N803
        if Key not in self._b(Bucket):
            raise ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject")
        return {"Body": io.BytesIO(self._b(Bucket)[Key][0])}

    def head_object(self, Bucket, Key):  # noqa: N803
        if Key not in self._b(Bucket):
            raise ClientError({"Error": {"Code": "404"}}, "HeadObject")
        datos, cifrado = self._b(Bucket)[Key]
        return {"ContentLength": len(datos), **({"ServerSideEncryption": cifrado} if cifrado else {})}

    def delete_object(self, Bucket, Key):  # noqa: N803
        self._b(Bucket).pop(Key, None)
        return {}

    def generate_presigned_url(self, operacion, Params, ExpiresIn):  # noqa: N803
        return f"https://{Params['Bucket']}.s3.test/{Params['Key']}"


@pytest.fixture
def s3(monkeypatch, db):
    """Plataforma en el bucket `plataforma`; el destino propio de la empresa en `empresa`. Todo en el doble."""
    from tests.conftest import TestSession

    buckets: dict = {"plataforma": {}, "empresa": {}}
    clientes: dict = {}

    def _cliente(self):
        clientes[self.bucket] = ClienteS3Doble(buckets, self.bucket)
        return clientes[self.bucket]

    monkeypatch.setattr(s3_service.S3Service, "_build_client", _cliente)
    from app.core.config import settings
    monkeypatch.setattr(settings, "AWS_S3_BUCKET", "plataforma")
    monkeypatch.setattr(settings, "AWS_ACCESS_KEY", "k-plataforma")
    monkeypatch.setattr(settings, "AWS_SECRET_KEY", "s-plataforma")
    monkeypatch.setattr(settings, "AWS_S3_ENDPOINT_URL", None)
    plataforma = s3_service.S3Service()
    monkeypatch.setattr(s3_service, "almacen_de_plataforma", plataforma)
    monkeypatch.setattr(s3_service.file_storage, "plataforma", plataforma)
    def _sesion(org):
        from app.db.contexto_de_tenant import fijar_contexto
        return fijar_contexto(TestSession(), org, "prueba del almacén por empresa")

    monkeypatch.setattr(alm, "_abrir_sesion", _sesion)
    from app.services.integration_credentials_service import invalidate_cache
    invalidate_cache()                    # la caché de credenciales sobrevive a la base entre tests
    alm.olvidar()
    alm._clientes.clear()
    yield {"buckets": buckets, "clientes": clientes, "plataforma": plataforma}
    invalidate_cache()
    alm.olvidar()
    alm._clientes.clear()


def _configurar(db, bucket="empresa"):
    from app.services.integration_credentials_service import set_credential
    for campo, valor in (("bucket", bucket), ("region", "eu-south-2"), ("access_key", "AK-empresa"),
                         ("secret_key", "SK-empresa")):
        set_credential(db, alm.PROVEEDOR, campo, valor, ORG, updated_by="admin-test-id")
    alm.olvidar()


def _documento(db, clave: str, contenido: bytes = b"%PDF", titulo="Contrato"):
    from app.models.documents import Document, DocumentVersion
    doc = Document(organization_id=ORG, title=titulo, created_by="admin-test-id")
    db.add(doc)
    db.flush()
    v = DocumentVersion(organization_id=ORG, document_id=doc.id, version_num=1, file_key=clave,
                        file_name="c.pdf", file_size=len(contenido), file_mime_type="application/pdf")
    db.add(v)
    db.commit()
    return doc, v


def _auditoria(db, recurso: str) -> list:
    from app.models.enterprise import AuditLog
    return db.query(AuditLog).filter(AuditLog.resource == recurso).all()


# ── Enrutador ─────────────────────────────────────────────────────────────────

def test_la_empresa_sale_de_la_clave():
    assert s3_service.empresa_de_la_clave("documents/org-a/doc-1/v3/x.pdf") == "org-a"
    assert s3_service.empresa_de_la_clave("documents/doc-1/v3/x.pdf") is None          # clave antigua
    assert s3_service.empresa_de_la_clave("documents/org-a/doc-1/vX/x.pdf") is None
    assert s3_service.empresa_de_la_clave(None) is None
    assert mig.clave_con_empresa("documents/doc-1/v1/x.pdf", "o") == "documents/o/doc-1/v1/x.pdf"
    assert mig.clave_con_empresa("documents/o/doc-1/v1/x.pdf", "otra") == "documents/o/doc-1/v1/x.pdf"


def test_sin_destino_propio_todo_va_a_la_plataforma(s3, db):
    clave, tam = s3_service.file_storage.upload_file(b"hola", "a.txt", "doc", 1, "text/plain", organization_id=ORG)
    assert clave.startswith(f"documents/{ORG}/") and tam == 4
    assert clave in s3["buckets"]["plataforma"] and not s3["buckets"]["empresa"]
    assert s3_service.file_storage.get_file_bytes(clave) == b"hola"


def test_el_destino_propio_no_hereda_el_entorno_ni_la_fila_global(s3, db):
    from app.services.integration_credentials_service import get_provider_config
    cfg = get_provider_config(db, alm.PROVEEDOR, ORG)
    assert not any(cfg.values()), cfg
    assert not alm.completo(alm.leer(db, ORG))


# ── Prueba de conexión y activación ───────────────────────────────────────────

def test_activar_exige_destino_probado_y_escribe_cifrado_en_el_propio(s3, db, monkeypatch):
    from app.core.codigos_de_error import ErrorDeDominio
    admin = db.get(__import__("app.models.user", fromlist=["User"]).User, "admin-test-id")
    with pytest.raises(ErrorDeDominio) as e:
        alm.guardar(db, admin, ORG, modo="propio")
    assert e.value.code == "almacen_sin_configurar"
    _configurar(db)
    with pytest.raises(ErrorDeDominio) as e:
        alm.guardar(db, admin, ORG, modo="propio")
    assert e.value.code == "almacen_sin_verificar"

    r = alm.probar(db, admin, ORG)
    assert r["ok"] and r["cifrado_aplicado"] == "AES256", r
    assert [p["paso"] for p in r["pasos"]] == ["bucket", "escribir", "leer", "borrar"]
    assert not s3["buckets"]["empresa"]                                  # la prueba no deja nada
    estado = alm.guardar(db, admin, ORG, modo="propio")
    assert estado["modo"] == "propio" and estado["completo"]
    assert all(it["value"] is None for it in estado["destino"] if it["is_secret"])   # secretos nunca de vuelta

    clave, _ = s3_service.file_storage.upload_file(b"secreto", "b.pdf", "doc", 1, organization_id=ORG)
    assert s3["buckets"]["empresa"][clave] == (b"secreto", "AES256")       # cifrado en reposo
    assert clave not in s3["buckets"]["plataforma"]
    assert s3_service.file_storage.get_file_bytes(clave) == b"secreto"
    # 15-12-2026: por defecto el enlace pasa por la API; con la descarga directa, el firmado del destino propio.
    assert s3_service.file_storage.generate_presigned_url(clave).startswith("/api/v1/documents/file/")
    monkeypatch.setattr(s3_service.settings, "AWS_S3_DESCARGA_DIRECTA", True)
    assert s3_service.file_storage.generate_presigned_url(clave).startswith("https://empresa.")
    assert [a.action for a in _auditoria(db, "almacen_de_empresa")] == ["TEST", "UPDATE"]


def test_cambiar_el_destino_tras_la_prueba_la_invalida(s3, db, monkeypatch):
    from datetime import timedelta
    from app.core import timeutil
    from app.core.codigos_de_error import ErrorDeDominio
    from app.services.integration_credentials_service import set_credential
    _configurar(db)
    # Reloj falso (PENDIENTE 55): la prueba queda fechada un minuto antes en vez de dormir el test.
    real = timeutil.utcnow_aware
    monkeypatch.setattr(timeutil, "utcnow_aware", lambda: real() - timedelta(minutes=1))
    assert alm.probar(db, None, ORG)["ok"]
    monkeypatch.setattr(timeutil, "utcnow_aware", real)
    set_credential(db, alm.PROVEEDOR, "region", "eu-west-3", ORG)
    with pytest.raises(ErrorDeDominio) as e:
        alm.guardar(db, None, ORG, modo="propio")
    assert e.value.code == "almacen_sin_verificar"


def test_el_mismo_bucket_que_la_plataforma_se_rechaza(s3, db):
    from app.core.codigos_de_error import ErrorDeDominio
    _configurar(db, bucket="plataforma")
    r = alm.probar(db, None, ORG)
    assert not r["ok"] and r["codigo"] == "almacen_mismo_destino"
    with pytest.raises(ErrorDeDominio) as e:
        mig.iniciar(db, None, ORG, "propio")
    assert e.value.code == "almacen_mismo_destino"


def test_prueba_fallida_dice_el_paso(s3, db):
    _configurar(db, bucket="no-existe")
    r = alm.probar(db, None, ORG)
    assert not r["ok"] and r["codigo"] == "almacen_prueba_fallida"
    assert r["pasos"][0]["paso"] == "bucket" and not r["pasos"][0]["ok"]


# ── Borrado (RGPD, retención, papelera) ───────────────────────────────────────

def test_el_borrado_alcanza_a_los_dos_destinos(s3, db):
    _configurar(db)
    alm.probar(db, None, ORG)
    clave = f"documents/{ORG}/doc/v1/x.pdf"
    s3["buckets"]["plataforma"][clave] = (b"a", None)
    s3["buckets"]["empresa"][clave] = (b"a", "AES256")
    from app.services.documentos.adjuntos import ALMACEN_DOCUMENTOS, borrar_fichero
    borrar_fichero(ALMACEN_DOCUMENTOS, clave)
    assert clave not in s3["buckets"]["plataforma"] and clave not in s3["buckets"]["empresa"]


# ── Migración entre destinos ──────────────────────────────────────────────────

def test_migracion_mueve_renombra_respeta_el_bloqueo_legal_y_se_audita(s3, db, monkeypatch):
    from app.core.config import settings
    from app.models.governance import LegalHold
    monkeypatch.setattr(settings, "ALMACEN_MIGRACION_LOTE", 2)
    _configurar(db)
    antigua = "documents/doc-viejo/v1/a.pdf"                              # sin empresa en la clave
    nueva = f"documents/{ORG}/doc-nuevo/v1/b.pdf"
    retenida = f"documents/{ORG}/doc-ret/v1/c.pdf"
    for clave in (antigua, nueva, retenida):
        s3["buckets"]["plataforma"][clave] = (b"%PDF", None)
    _d1, v1 = _documento(db, antigua)
    _d2, v2 = _documento(db, nueva)
    d3, v3 = _documento(db, retenida)
    db.add(LegalHold(organization_id=ORG, case_reference="CASO-1", entity="documents",
                     field="id", value=d3.id, is_active=True, created_by="admin-test-id"))
    db.commit()

    r = mig.iniciar(db, None, ORG, "propio")
    assert r["codigo"] == "MIG-0001" and r["estado"] == "terminada" and r["total"] == 3
    assert (r["copiados"], r["omitidos"], r["retenidos"], r["fallidos"]) == (2, 0, 1, 0) and r["porcentaje"] == 100
    db.expire_all()
    renombrada = f"documents/{ORG}/doc-viejo/v1/a.pdf"
    assert db.get(type(v1), v1.id).file_key == renombrada
    assert set(s3["buckets"]["empresa"]) == {renombrada, nueva}
    assert all(c == "AES256" for _b, c in s3["buckets"]["empresa"].values())
    assert set(s3["buckets"]["plataforma"]) == {retenida}                # solo lo retenido sigue en el origen
    assert s3_service.file_storage.get_file_bytes(renombrada) == b"%PDF"
    assert s3_service.file_storage.get_file_bytes(retenida) == b"%PDF"   # legible donde está
    eventos = _auditoria(db, "almacen_migracion")
    assert len(eventos) == 1 + 2 + 1                                     # crear, dos lotes, resultado
    assert any("versiones_renombradas" in (e.metadata_ or "") and v1.id in e.metadata_ for e in eventos)

    # Repetirla no duplica nada: lo que ya está sale como omitido.
    db.query(LegalHold).update({"is_active": False})
    db.commit()
    r = mig.iniciar(db, None, ORG, "propio")
    assert r["codigo"] == "MIG-0002" and (r["copiados"], r["omitidos"], r["retenidos"]) == (1, 2, 0)
    assert not s3["buckets"]["plataforma"]


def test_migracion_interrumpida_se_reanuda_desde_su_cursor(s3, db, monkeypatch):
    from app.core.config import settings
    from app.core.codigos_de_error import ErrorDeDominio
    monkeypatch.setattr(settings, "ALMACEN_MIGRACION_LOTE", 1)
    _configurar(db)
    claves = [f"documents/{ORG}/d{i}/v1/f.pdf" for i in range(3)]
    for clave in claves:
        s3["buckets"]["plataforma"][clave] = (b"x" * 5, None)
        _documento(db, clave)
    original = mig._lote
    llamadas = {"n": 0}

    def _corta(*a, **k):
        llamadas["n"] += 1
        if llamadas["n"] == 2:
            raise RuntimeError("se cayó el worker")
        return original(*a, **k)

    monkeypatch.setattr(mig, "_lote", _corta)
    r = mig.iniciar(db, None, ORG, "propio")
    assert r["estado"] == "interrumpida" and r["copiados"] == 1 and "worker" in r["error"]
    with pytest.raises(ErrorDeDominio):
        mig.reanudar(db, None, ORG, "MIG-0009")                          # no existe
    r = mig.reanudar(db, None, ORG, "MIG-0001")
    assert r["estado"] == "terminada" and (r["copiados"], r["omitidos"], r["fallidos"]) == (3, 0, 0)
    assert set(s3["buckets"]["empresa"]) == set(claves) and not s3["buckets"]["plataforma"]
    with pytest.raises(ErrorDeDominio) as e:
        mig.reanudar(db, None, ORG, "MIG-0001")
    assert e.value.code == "almacen_migracion_no_reanudable"


def test_un_fichero_que_falla_no_borra_el_origen(s3, db):
    _configurar(db)
    clave = f"documents/{ORG}/d/v1/f.pdf"
    s3["buckets"]["plataforma"][clave] = (b"x", None)
    _documento(db, clave)
    alm.destino_propio(alm.leer(db, ORG)).client.fallar_put = True
    r = mig.iniciar(db, None, ORG, "propio")
    assert r["estado"] == "fallida" and r["fallidos"] == 1
    assert clave in s3["buckets"]["plataforma"] and not s3["buckets"]["empresa"]


def test_vuelta_a_la_plataforma(s3, db):
    _configurar(db)
    clave = f"documents/{ORG}/d/v1/f.pdf"
    s3["buckets"]["empresa"][clave] = (b"x", "AES256")
    _documento(db, clave)
    r = mig.iniciar(db, None, ORG, "plataforma")
    assert (r["origen"], r["destino"], r["copiados"]) == ("propio", "plataforma", 1)
    assert clave in s3["buckets"]["plataforma"] and not s3["buckets"]["empresa"]


# ── API y guardas ─────────────────────────────────────────────────────────────

def test_api_de_la_administracion_y_nada_para_los_demas(s3, client, db, admin_token):
    r = client.get(URL, headers=auth(admin_token))
    assert r.status_code == 200 and r.json()["data"]["modo"] == "plataforma"
    assert r.json()["data"]["cifrado"] == "AES256" and r.json()["data"]["migraciones"] == []
    r = client.put(URL, json={"modo": "nube"}, headers=auth(admin_token))
    assert r.status_code == 422
    r = client.post(f"{URL}/migraciones", json={"destino": "propio"}, headers=auth(admin_token))
    assert r.status_code == 409 and r.json()["code"] == "almacen_sin_configurar"
    for campo, valor in (("bucket", "empresa"), ("access_key", "AK"), ("secret_key", "SK")):
        assert client.put(f"/api/v1/settings/integrations/almacen_empresa/{campo}", json={"value": valor},
                          headers=auth(admin_token)).status_code == 200
    alm.olvidar()
    r = client.post(f"{URL}/probar", headers=auth(admin_token))
    assert r.status_code == 200 and r.json()["data"]["ok"], r.text
    r = client.put(URL, json={"modo": "propio"}, headers=auth(admin_token))
    assert r.status_code == 200 and r.json()["data"]["modo"] == "propio"
    r = client.post(f"{URL}/migraciones", json={"destino": "propio"}, headers=auth(admin_token))
    assert r.status_code == 200 and r.json()["data"]["codigo"] == "MIG-0001"
    assert "id" not in r.json()["data"]                                   # nunca ids en pantalla
    r = client.post(f"{URL}/migraciones/MIG-0001/reanudar", headers=auth(admin_token))
    assert r.status_code == 409


def test_guardas_deniegan_sin_administracion(client, db):
    from tests.conftest import _TEST_PASSWORD
    tok = client.post("/api/v1/auth/login", json={"username": "dev_test", "password": _TEST_PASSWORD}).cookies.get(
        "access_token")
    for metodo, ruta in (("get", URL), ("put", URL), ("post", f"{URL}/probar"), ("post", f"{URL}/migraciones"),
                         ("post", f"{URL}/migraciones/MIG-0001/reanudar")):
        extra = {} if metodo == "get" else {"json": {"destino": "propio"}}
        r = getattr(client, metodo)(ruta, headers=auth(tok), **extra)
        assert r.status_code == 403, (metodo, ruta, r.status_code)


# ── Migración 284 ─────────────────────────────────────────────────────────────

def _m284():
    ruta = RAIZ / "alembic/versions/284_almacen_s3_por_empresa.py"
    spec = importlib.util.spec_from_file_location("m284", ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m, ruta


def test_migracion_284_autonoma_cabeza_unica_e_igual_que_los_modelos():
    from app.db.base import Base
    import app.models  # noqa: F401
    m, ruta = _m284()
    src = ruta.read_text(encoding="utf-8")
    assert "app.services" not in src and "app.models" not in src
    hijas = [p.name for p in (RAIZ / "alembic/versions").glob("*.py")
             if re.search(rf'^down_revision\s*=\s*"{m.down_revision}"', p.read_text(encoding="utf-8"), re.M)]
    assert hijas == [ruta.name]
    for tabla in ("almacenes_de_empresa", "almacen_migraciones"):
        assert "organization_id" in Base.metadata.tables[tabla].c
        assert not Base.metadata.tables[tabla].c["organization_id"].nullable


def test_migracion_284_sube_y_baja_en_sqlite():
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    m, _ = _m284()
    motor = sa.create_engine("sqlite://")
    with motor.begin() as conn:
        md = sa.MetaData()
        sa.Table("organizations", md, sa.Column("id", sa.String(36), primary_key=True))
        sa.Table("users", md, sa.Column("id", sa.String(36), primary_key=True))
        md.create_all(conn)
        m.op = Operations(MigrationContext.configure(conn))
        m.upgrade()
        m.upgrade()                                                       # idempotente
        tablas = set(sa.inspect(conn).get_table_names())
        assert {"almacenes_de_empresa", "almacen_migraciones"} <= tablas
        conn.execute(sa.text("INSERT INTO organizations (id) VALUES ('o')"))
        conn.execute(sa.text("INSERT INTO almacen_migraciones (id, organization_id, codigo, origen, destino) "
                             "VALUES ('m', 'o', 'MIG-0001', 'plataforma', 'propio')"))
        assert conn.execute(sa.text("SELECT estado, total FROM almacen_migraciones")).one() == ("pendiente", 0)
        m.downgrade()
        m.downgrade()                                                     # idempotente
        assert not {"almacenes_de_empresa", "almacen_migraciones"} & set(sa.inspect(conn).get_table_names())
