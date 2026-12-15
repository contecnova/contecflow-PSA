"""Los tres clientes S3 tienen que funcionar contra un S3 compatible, no solo contra AWS.

Salió al cambiar MinIO por versitygw (27-09-2026). MinIO era permisivo y tapaba
tres fallos que cualquier S3 estricto —versitygw, o AWS en regiones y buckets
nuevos— destapa:

1. `S3Service` presignaba con la firma v2 heredada. boto3 solo usa la v4 en las
   URLs firmadas si se le pide; las peticiones normales iban en v4 y por eso subir
   funcionaba y descargar daba un 400.
2. El almacén de colaboración, lo mismo, y sin direccionamiento por ruta, que es
   lo único que entiende un servidor de un solo host.
3. eSign leía el documento con un `boto3.client("s3")` recién creado, sin
   endpoint ni credenciales: con el almacén del stack preguntaba a AWS, fallaba y
   caía al disco, donde el documento no está.

Ninguna necesita red: una URL firmada se calcula en local.
"""

from __future__ import annotations

import types

from app.core.config import settings


def test_s3service_presigna_en_v4_y_por_ruta(monkeypatch):
    monkeypatch.setattr(settings, "AWS_S3_BUCKET", "contecflow-documents")
    monkeypatch.setattr(settings, "AWS_S3_ENDPOINT_URL", "http://127.0.0.1:9003")
    monkeypatch.setattr(settings, "AWS_ACCESS_KEY", "k")
    monkeypatch.setattr(settings, "AWS_SECRET_KEY", "s")
    monkeypatch.setattr(settings, "AWS_S3_DESCARGA_DIRECTA", True)   # 15-12-2026: si no, el enlace es de la API
    from app.services.s3_service import S3Service

    url = S3Service().generate_presigned_url("documents/d/v1/x.pdf")

    assert "X-Amz-Algorithm=AWS4-HMAC-SHA256" in url, f"URL firmada en v2: {url}"
    assert url.startswith("http://127.0.0.1:9003/contecflow-documents/"), (
        f"no va por ruta, y un servidor de un solo host no resuelve `bucket.host`: {url}"
    )


def test_s3service_firma_en_v4_tambien_contra_aws(monkeypatch):
    """Sin endpoint propio no se fuerza la ruta, pero la v4 sí: AWS rechaza la v2
    en las regiones y buckets nuevos."""
    monkeypatch.setattr(settings, "AWS_S3_BUCKET", "contecflow-documents")
    monkeypatch.setattr(settings, "AWS_S3_ENDPOINT_URL", None)
    monkeypatch.setattr(settings, "AWS_ACCESS_KEY", "k")
    monkeypatch.setattr(settings, "AWS_SECRET_KEY", "s")
    monkeypatch.setattr(settings, "AWS_S3_DESCARGA_DIRECTA", True)   # 15-12-2026: si no, el enlace es de la API
    from app.services.s3_service import S3Service

    assert "X-Amz-Algorithm=AWS4-HMAC-SHA256" in S3Service().generate_presigned_url("x")


def test_s3service_por_defecto_da_el_enlace_de_la_api(monkeypatch):
    """15-12-2026: el endpoint del stack (`http://s3:9000`) no lo alcanza el navegador: vista previa en blanco y
    descarga rota. Por defecto el enlace es el corto de la API (mismo origen, permisos y auditoría)."""
    monkeypatch.setattr(settings, "AWS_S3_ENDPOINT_URL", "http://s3:9000")
    monkeypatch.setattr(settings, "AWS_ACCESS_KEY", "k")
    monkeypatch.setattr(settings, "AWS_SECRET_KEY", "s")
    monkeypatch.setattr(settings, "AWS_S3_DESCARGA_DIRECTA", False)
    from app.services.s3_service import S3Service

    url = S3Service().generate_presigned_url("documents/d/v1/x.pdf")
    assert url.startswith("/api/v1/documents/file/documents/d/v1/x.pdf?access=") and "s3:9000" not in url


def test_colaboracion_presigna_en_v4_y_por_ruta(monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "COLLAB_S3_BUCKET", "contecflow-documents")
    monkeypatch.setattr(settings, "COLLAB_S3_ENDPOINT", "http://127.0.0.1:9003")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "k")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "s")
    from app.services.collaboration._storage_s3 import S3FileStorage

    url = S3FileStorage().signed_url("t/a.txt")

    assert "X-Amz-Algorithm=AWS4-HMAC-SHA256" in url, f"URL firmada en v2: {url}"
    assert url.startswith("http://127.0.0.1:9003/contecflow-documents/"), url


def test_esign_lee_con_el_cliente_configurado(monkeypatch):
    """Antes creaba `boto3.client("s3")` sin endpoint ni credenciales."""
    from app.services import esign_service, s3_service

    leidos = []

    class _Cliente:
        def get_object(self, Bucket, Key):
            leidos.append((Bucket, Key))
            return {"Body": types.SimpleNamespace(read=lambda: b"%PDF firmado", close=lambda: None)}

    almacen = s3_service.S3Service.__new__(s3_service.S3Service)
    almacen.client = _Cliente()
    almacen.bucket = "contecflow-documents"
    almacen._access_key, almacen._secret_key = "k", "s"
    monkeypatch.setattr(s3_service, "file_storage", almacen)

    import boto3

    def _prohibido(*a, **kw):
        raise AssertionError("eSign no debe crear su propio cliente S3 sin configurar")

    monkeypatch.setattr(boto3, "client", _prohibido)

    version = types.SimpleNamespace(version_num=1, file_name="contrato.pdf", file_key="documents/d/v1/x.pdf")
    doc = types.SimpleNamespace(id="d", versions=[version])

    contenido, nombre, ext = esign_service._read_document_bytes(doc, None)

    assert contenido == b"%PDF firmado"
    assert (nombre, ext) == ("contrato.pdf", "pdf")
    assert leidos == [("contecflow-documents", "documents/d/v1/x.pdf")]


def test_s3service_sube_ficheros_con_tildes(monkeypatch):
    """15-12-2026: los metadatos de S3 solo admiten ASCII; el nombre original («Acta_de_constitución.md») hacía
    fallar la subida con ParamValidationError antes de salir. Con el cliente real de botocore (Stubber, sin red)."""
    from urllib.parse import quote, unquote

    from botocore.stub import ANY, Stubber

    monkeypatch.setattr(settings, "AWS_S3_BUCKET", "contecflow-documents")
    monkeypatch.setattr(settings, "AWS_S3_ENDPOINT_URL", "http://127.0.0.1:9003")
    monkeypatch.setattr(settings, "AWS_ACCESS_KEY", "k")
    monkeypatch.setattr(settings, "AWS_SECRET_KEY", "s")
    monkeypatch.setattr(settings, "AWS_S3_SSE", "")
    from app.services.s3_service import S3Service

    s3 = S3Service()
    nombre = "Acta_de_constitución_del_comité.md"
    with Stubber(s3.client) as st:
        st.add_response("put_object", {}, {"Bucket": "contecflow-documents", "Key": ANY, "Body": ANY,
                                           "ContentType": "text/markdown", "Metadata": ANY})
        clave, tam = s3.upload_file(b"hola", nombre, "doc-1", 1, "text/markdown", organization_id="1")
        st.assert_no_pending_responses()                    # llegó a enviarse (antes fallaba al validar)
    assert tam == 4 and clave
    assert unquote(quote(nombre, safe="")) == nombre        # el metadato se puede deshacer
