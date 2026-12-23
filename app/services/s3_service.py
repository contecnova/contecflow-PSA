"""
Document storage service.

Uses AWS S3 when credentials are configured (AWS_ACCESS_KEY + AWS_SECRET_KEY),
otherwise falls back to local disk storage under ``<project_root>/uploads/``.

PENDIENTE 76 (docs/ALMACENAMIENTO.md §local): el respaldo local es solo para pruebas y demo, con límite por tipo
de fichero y cuota total (`app/services/almacen_local.py`); `scripts/migrar_almacen_a_s3.py` lo pasa al bucket.

Both backends expose the same interface so the rest of the codebase never
needs to know which backend is active.
"""
import re
import uuid
import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Optional, Tuple
from urllib.parse import quote

from app.core.config import settings
from app.core.security import create_access_token
from botocore.exceptions import ClientError
from app.core.codigos_de_error import ErrorConCodigo
import shutil
from app.services.cifrado.sobres import cifrar_bytes, descifrar_bytes

logger = logging.getLogger(__name__)

# Raíz de los ficheros en local: `UPLOAD_DIR` (relativa, desde la raíz del proyecto). 15-12-2026: estaba fija en
# `uploads/` y una instancia con su propia carpeta (la copia de las pruebas e2e) escribía en la de la otra.
_LOCAL_UPLOAD_ROOT = Path(__file__).resolve().parent.parent.parent / settings.UPLOAD_DIR

_EXTENSION_SEGURA = re.compile(r"[a-z0-9]{1,10}")
_SEGMENTO_SEGURO = re.compile(r"[A-Za-z0-9_.-]{1,80}")


def clave_de_documento(file_name: str, document_id: str, version_num: int,
                       organization_id: Optional[str] = None) -> str:
    """La clave de almacenamiento de un fichero: `documents/[<empresa>/]<doc>/v<n>/<uuid>.<ext>`.

    29-11-2026 (revisión multitenant):

    - La extensión salía del nombre del fichero sin limpiar: con el nombre
      `a./../../../../x` la validación de subida (que mira `splitext`) no veía
      extensión y la clave acababa en `/../../../../x`, escribiendo FUERA de
      `uploads/` (o sobre las carpetas de otra empresa). Ahora solo `[a-z0-9]{1,10}`.
    - El identificador era `uuid4()[:8]` (32 bits) en carpetas comunes a todas las
      empresas (`documents/pending/...`): dos subidas podían caer en la misma clave
      y la segunda pisaba el fichero de la primera, de otra empresa. Ahora el UUID
      completo y, si se conoce, la empresa en la ruta.
    """
    ext = file_name.rsplit(".", 1)[-1].lower() if file_name and "." in file_name else ""
    if not _EXTENSION_SEGURA.fullmatch(ext):
        ext = "bin"
    partes = ["documents"]
    for segmento in ([str(organization_id)] if organization_id else []) + [str(document_id), f"v{int(version_num)}"]:
        if not _SEGMENTO_SEGURO.fullmatch(segmento) or segmento in (".", ".."):
            raise ErrorConCodigo("valor_no_valido", detail=f"segmento de clave no válido: {segmento!r}", valor=segmento)
        partes.append(segmento)
    partes.append(f"{uuid.uuid4().hex}.{ext}")
    return "/".join(partes)


# ── Local storage backend ──────────────────────────────────────────────────────

def url_por_la_api(file_key: str, expiration_hours: Optional[int] = None) -> str:
    """Enlace corto de la API (`/documents/file/…?access=`) para un fichero de cualquier almacén.

    Mismo origen que la aplicación: la vista previa (iframe) y la descarga funcionan sin exponer el almacén, y cada
    entrega pasa por los permisos, la marca de agua y la auditoría de la ruta. Caduca en `expiration_hours` (1 h)."""
    ttl_minutes = max(1, int((expiration_hours or 1) * 60))
    token = create_access_token(
        subject="document-file",
        extra={"document_file_access": True, "file_key": file_key},
        expires_delta=timedelta(minutes=ttl_minutes),
    )
    return f"/api/v1/documents/file/{file_key}?access={token}"


# ── Borrar una carpeta entera (PENDIENTE 99: la baja de una empresa) ─────────────────────────────────────────────────

def validar_prefijo(prefijo: str) -> str:
    """Un prefijo que se puede borrar entero: acaba en `/` y sus segmentos son seguros (nunca la raíz ni `..`)."""
    segmentos = (prefijo or "").split("/")
    if (not prefijo or not prefijo.endswith("/") or len(segmentos) < 2
            or any(not _SEGMENTO_SEGURO.fullmatch(s) or s in (".", "..") for s in segmentos[:-1])):
        raise ErrorConCodigo("valor_no_valido", detail=f"prefijo no válido: {prefijo!r}", valor=prefijo)
    return prefijo


def borrar_carpeta_local(raiz: Path, prefijo: str) -> int:
    """Borra la carpeta `raiz/prefijo` con todo lo suyo; devuelve cuántos ficheros había (0 si no existía)."""
    base = raiz.resolve()
    carpeta = (base / validar_prefijo(prefijo)).resolve()
    if carpeta == base or not carpeta.is_relative_to(base):
        raise PermissionError("Access denied: prefix outside upload root")
    if not carpeta.is_dir():
        return 0
    ficheros = sum(1 for p in carpeta.rglob("*") if p.is_file())
    shutil.rmtree(carpeta)
    return ficheros


def borrar_prefijo_s3(client, bucket: str, prefijo: str) -> int:
    """Borra los objetos de `bucket` bajo `prefijo`: `list_objects_v2` paginado y `delete_objects` por página (las dos
    van de 1.000 en 1.000). Sigue aunque falle alguno y al final, si alguno falló, lo dice con una excepción."""
    validar_prefijo(prefijo)
    borrados, errores = 0, []
    for pagina in client.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefijo):
        objetos = [{"Key": o["Key"]} for o in pagina.get("Contents") or []]
        if not objetos:
            continue
        respuesta = client.delete_objects(Bucket=bucket, Delete={"Objects": objetos, "Quiet": True})
        fallidos = respuesta.get("Errors") or []
        errores.extend(fallidos)
        borrados += len(objetos) - len(fallidos)
    if errores:
        raise RuntimeError(f"S3 no borró {len(errores)} objetos bajo {prefijo} ({borrados} sí); "
                           f"primer error: {errores[0].get('Code')}")
    return borrados


class LocalFileStorage:
    """Stores files on the local filesystem under <project_root>/uploads/."""

    def is_available(self) -> bool:
        return True

    def upload_file(
        self,
        file_content: bytes,
        file_name: str,
        document_id: str,
        version_num: int,
        content_type: str = "application/octet-stream",
        organization_id: Optional[str] = None,
    ) -> Tuple[str, int]:
        # PENDIENTE 76 (docs/ALMACENAMIENTO.md §local): el respaldo local tiene límite por tipo y cuota total.
        from app.services import almacen_local
        almacen_local.comprobar(len(file_content), file_name)
        # Key mirrors the S3 path convention so switching backends is painless
        relative_key = clave_de_documento(file_name, document_id, version_num, organization_id)
        raiz = _LOCAL_UPLOAD_ROOT.resolve()
        full_path = (raiz / relative_key).resolve()
        if not full_path.is_relative_to(raiz):   # 29-11-2026: nunca fuera de uploads/
            raise PermissionError("Access denied: path outside upload root")
        full_path.parent.mkdir(parents=True, exist_ok=True)
        # PENDIENTE 54 (docs/seguridad/cifrado_en_reposo.md §4): con la clave de la empresa si la tiene.
        with open(full_path, "xb") as destino:   # 29-11-2026: nunca pisa un fichero existente
            destino.write(cifrar_bytes(organization_id, file_content))
        almacen_local.sumar(len(file_content))
        logger.info(f"File saved locally: {full_path}")
        return relative_key, len(file_content)

    def generate_presigned_url(self, file_key: str, expiration_hours: Optional[int] = None) -> str:
        """Return a short-lived API URL with a scoped access token for local files."""
        return url_por_la_api(file_key, expiration_hours)

    def get_file_bytes(self, file_key: str) -> bytes:
        # Audit #C4: previous check used `startswith(str(upload_root)+"/")`
        # which is broken on Windows (Path.resolve() returns `\` separators).
        # `is_relative_to` performs the comparison on Path components, OS-agnostic.
        upload_root = _LOCAL_UPLOAD_ROOT.resolve()
        path = (upload_root / file_key).resolve()
        if not path.is_relative_to(upload_root):
            raise PermissionError("Access denied: path outside upload root")
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_key}")
        return descifrar_bytes(path.read_bytes())

    def delete_file(self, file_key: str, estricto: bool = False) -> bool:
        """`estricto` (PENDIENTE 99): mismo contrato que `S3Service`; en disco un fallo ya es una excepción."""
        path = _LOCAL_UPLOAD_ROOT / file_key
        if path.exists():
            path.unlink()
            logger.info(f"Local file deleted: {file_key}")
            return True
        return False

    def delete_prefix(self, prefijo: str) -> int:
        """Borra todo lo que cuelga de `prefijo` (`documents/<empresa>/`). PENDIENTE 99: la baja de una empresa."""
        return borrar_carpeta_local(_LOCAL_UPLOAD_ROOT, prefijo)

    def get_file_size(self, file_key: str) -> Optional[int]:
        path = _LOCAL_UPLOAD_ROOT / file_key
        return path.stat().st_size if path.exists() else None

    def put_bytes(self, file_key: str, contenido: bytes, content_type: str = "application/octet-stream") -> int:
        """Escribe `contenido` en esa clave exacta (PENDIENTE 52: la migración entre destinos conserva la clave)."""
        from app.services import almacen_local   # PENDIENTE 76: límite por tipo y cuota total
        almacen_local.comprobar(len(contenido), file_key)
        raiz = _LOCAL_UPLOAD_ROOT.resolve()
        ruta = (raiz / file_key).resolve()
        if not ruta.is_relative_to(raiz):
            raise PermissionError("Access denied: path outside upload root")
        ruta.parent.mkdir(parents=True, exist_ok=True)
        # PENDIENTE 54: lo que llega de otro destino se guarda cifrado con la clave de la empresa de la clave.
        ruta.write_bytes(cifrar_bytes(empresa_de_la_clave(file_key), contenido))
        almacen_local.sumar(len(contenido))
        return len(contenido)


# ── S3 backend ─────────────────────────────────────────────────────────────────

class S3Service:
    """Almacén de ficheros en S3 o compatible (MinIO, versitygw, Ceph...).

    Sin argumentos, el de la plataforma: la configuración sale del entorno (`AWS_*`). PENDIENTE 52 (09-12-2026):
    con argumentos, el destino propio de una empresa (`app/services/almacen_por_empresa.py`), con sus credenciales del
    registro cifrado (`integration_credentials`, proveedor `almacen_empresa`), nunca del entorno. Cada instancia tiene
    su propio cliente: nunca se muta la global (`file_storage`) para otra empresa.

    `cifrado`: cifrado en reposo de cada objeto escrito (`AES256` = SSE-S3, `aws:kms` = SSE-KMS con `kms_key_id`;
    vacío = sin cabecera, manda el cifrado por defecto del bucket).
    """

    def __init__(self, *, bucket: Optional[str] = None, region: Optional[str] = None,
                 access_key: Optional[str] = None, secret_key: Optional[str] = None,
                 endpoint_url: Optional[str] = None, force_path_style: Optional[bool] = None,
                 cifrado: Optional[str] = None, kms_key_id: Optional[str] = None, propio: bool = False):
        de_plataforma = not propio
        self.bucket = bucket if propio else settings.AWS_S3_BUCKET
        self.region = (region or settings.AWS_REGION) if propio else settings.AWS_REGION
        self.url_expiration_hours = settings.S3_URL_EXPIRATION_HOURS
        self.client = None
        self._access_key = settings.AWS_ACCESS_KEY if de_plataforma else access_key
        self._secret_key = settings.AWS_SECRET_KEY if de_plataforma else secret_key
        self._endpoint_url = settings.AWS_S3_ENDPOINT_URL if de_plataforma else (endpoint_url or None)
        self._force_path_style = settings.AWS_S3_FORCE_PATH_STYLE if de_plataforma else force_path_style
        self.cifrado = (settings.AWS_S3_SSE if de_plataforma else cifrado) or ""
        self._kms_key_id = (settings.AWS_S3_SSE_KMS_KEY_ID if de_plataforma else kms_key_id) or None
        try:
            self.client = self._build_client()
            logger.info(
                "S3Service initialized: bucket=%s, region=%s, endpoint=%s",
                self.bucket, self.region, self._endpoint_url or "AWS",
            )
        except Exception as e:
            logger.warning(f"S3 client could not be initialised: {e}")

    def cabeceras_de_cifrado(self) -> dict:
        """Los parámetros de cifrado en reposo de `put_object` / `copy_object` (vacío: el del bucket)."""
        if not self.cifrado:
            return {}
        cabeceras = {"ServerSideEncryption": self.cifrado}
        if self.cifrado == "aws:kms" and self._kms_key_id:
            cabeceras["SSEKMSKeyId"] = self._kms_key_id
        return cabeceras

    def _build_client(self):
        """Construye el cliente boto3. ÚNICO sitio donde se hace.

        Antes había dos bloques idénticos (aquí y en el antiguo `reload_from_db`) y añadir
        un parámetro en uno y olvidarlo en el otro dejaba el cliente recargado
        con una configuración distinta a la inicial — el tipo de divergencia que
        sólo se manifiesta después de cambiar credenciales en caliente.
        """
        # import tardío: boto3 no se carga al arrancar
        import boto3
        # import tardío: botocore.config no se carga al arrancar
        from botocore.config import Config as BotoConfig

        kwargs = {
            "region_name": self.region,
            "aws_access_key_id": self._access_key,
            "aws_secret_access_key": self._secret_key,
        }
        endpoint = getattr(self, "_endpoint_url", None)
        if endpoint:
            kwargs["endpoint_url"] = endpoint

        # Direccionamiento por ruta: obligatorio en MinIO y compatibles, que no
        # resuelven `bucket.host`. Si no se fuerza explícitamente, se deduce:
        # con endpoint propio, por ruta; contra AWS, el suyo por defecto.
        forzar_ruta = getattr(self, "_force_path_style", None)
        if forzar_ruta is None:
            forzar_ruta = bool(endpoint)

        # Firma v4 SIEMPRE, también en las URLs firmadas. Sin pedirla, boto3
        # presigna con la v2 heredada (`AWSAccessKeyId=…&Signature=…`) aunque las
        # peticiones normales vayan en v4. MinIO la aceptaba y lo tapaba;
        # versitygw la rechaza («Please use AWS4-HMAC-SHA256») y AWS también en
        # las regiones y buckets nuevos. El síntoma era un 400 al descargar un
        # documento que se había subido bien.
        kwargs["config"] = BotoConfig(
            signature_version="s3v4",
            s3={"addressing_style": "path"} if forzar_ruta else {},
        )

        return boto3.client("s3", **kwargs)

    def is_available(self) -> bool:
        return (
            self.client is not None
            and bool(self.bucket)
            and bool(self._access_key)
            and bool(self._secret_key)
        )

    def upload_file(
        self,
        file_content: bytes,
        file_name: str,
        document_id: str,
        version_num: int,
        content_type: str = "application/octet-stream",
        organization_id: Optional[str] = None,
    ) -> Tuple[str, int]:
        if not self.is_available():
            raise ErrorConCodigo("integracion_no_configurada", detail="S3 not configured. Check AWS credentials in settings.", nombre="S3")

        # 29-11-2026 (revisión multitenant): misma clave segura que en local.
        s3_key = clave_de_documento(file_name, document_id, version_num, organization_id)

        try:
            self.client.put_object(
                Bucket=self.bucket,
                Key=s3_key,
                Body=file_content,
                ContentType=content_type,
                **self.cabeceras_de_cifrado(),
                Metadata={
                    # 15-12-2026: los metadatos de S3 solo admiten ASCII; con tildes («Acta_de_constitución.md»)
                    # botocore rechazaba la subida (ParamValidationError). Codificado (urllib.parse.unquote lo deshace).
                    "original_filename": quote(file_name, safe=""),
                    "document_id": document_id,
                    "version_num": str(version_num),
                    "uploaded_at": datetime.now(timezone.utc).isoformat(),
                },
            )
            logger.info(f"File uploaded to S3: {s3_key}")
            return s3_key, len(file_content)
        except ClientError as e:
            logger.error(f"Failed to upload to S3: {e}")
            raise ErrorConCodigo("servicio_externo_fallo", detail=f"S3 upload failed: {str(e)}", servicio="S3")

    def generate_presigned_url(self, s3_key: str, expiration_hours: Optional[int] = None) -> str:
        if not self.is_available():
            raise ErrorConCodigo("integracion_no_configurada", detail="S3 not configured", nombre="S3")
        # 15-12-2026: por la API salvo que el endpoint S3 sea alcanzable desde el navegador (ajuste).
        if not settings.AWS_S3_DESCARGA_DIRECTA:
            return url_por_la_api(s3_key, expiration_hours)

        expiration_seconds = (expiration_hours or self.url_expiration_hours) * 3600
        try:
            return self.client.generate_presigned_url(
                "get_object",
                Params={"Bucket": self.bucket, "Key": s3_key},
                ExpiresIn=expiration_seconds,
            )
        except ClientError as e:
            raise ErrorConCodigo("servicio_externo_fallo", detail=f"Failed to generate presigned URL: {str(e)}", servicio="S3")

    def delete_file(self, s3_key: str, estricto: bool = False) -> bool:
        """`estricto` (PENDIENTE 99): el fallo de S3 sube como excepción en vez de un `False` (la purga lo cuenta)."""
        if not self.is_available():
            return False
        try:
            from botocore.exceptions import ClientError
            self.client.delete_object(Bucket=self.bucket, Key=s3_key)
            return True
        except ClientError as e:
            logger.error(f"Failed to delete S3 file: {e}")
            if estricto:
                raise
            return False

    def delete_prefix(self, prefijo: str) -> int:
        """Borra todos los objetos bajo `prefijo` (`documents/<empresa>/`), página a página. PENDIENTE 99."""
        if not self.is_available():
            return 0
        return borrar_prefijo_s3(self.client, self.bucket, prefijo)

    def get_file_bytes(self, s3_key: str) -> bytes:
        """Los bytes del objeto, con el mismo contrato que `LocalFileStorage.get_file_bytes` (03-12-2026).

        Faltaba: con S3 (el stack Docker y producción) el índice de conocimiento, la descarga con marca de agua, las
        evidencias de auditoría y los documentos del portal fallaban con AttributeError. Sin el objeto,
        FileNotFoundError, como el de disco.
        """
        if not self.is_available():
            raise FileNotFoundError(f"Almacén S3 no disponible para {s3_key}")
        try:
            respuesta = self.client.get_object(Bucket=self.bucket, Key=s3_key)
        except ClientError as e:
            codigo = (e.response or {}).get("Error", {}).get("Code", "")
            if codigo in ("NoSuchKey", "404", "NotFound"):
                raise FileNotFoundError(f"File not found: {s3_key}") from e
            raise
        cuerpo = respuesta["Body"]
        try:
            return cuerpo.read()
        finally:
            cuerpo.close()

    def get_file_size(self, s3_key: str) -> Optional[int]:
        if not self.is_available():
            return None
        try:
            response = self.client.head_object(Bucket=self.bucket, Key=s3_key)
            return response.get("ContentLength")
        except ClientError as e:
            # PENDIENTE 52: «no está» es una respuesta normal (el enrutador pregunta a los dos destinos), no un aviso.
            if (e.response or {}).get("Error", {}).get("Code", "") in ("NoSuchKey", "404", "NotFound"):
                return None
            logger.warning("Error obteniendo tamaño de archivo S3 key=%s", s3_key, exc_info=True)
            return None
        except Exception:
            logger.warning("Error obteniendo tamaño de archivo S3 key=%s", s3_key, exc_info=True)
            return None

    def put_bytes(self, s3_key: str, contenido: bytes, content_type: str = "application/octet-stream") -> int:
        """Escribe `contenido` en esa clave exacta, cifrado en reposo (PENDIENTE 52: migración entre destinos)."""
        if not self.is_available():
            raise ErrorConCodigo("integracion_no_configurada", detail="S3 not configured", nombre="S3")
        self.client.put_object(Bucket=self.bucket, Key=s3_key, Body=contenido, ContentType=content_type,
                               **self.cabeceras_de_cifrado())
        return len(contenido)


# ── Enrutador por empresa (PENDIENTE 52, 09-12-2026) ───────────────────────────

_VERSION_EN_CLAVE = re.compile(r"v\d+")


def empresa_de_la_clave(clave: Optional[str]) -> Optional[str]:
    """La empresa de una clave `documents/<empresa>/<carpeta>/v<n>/<fichero>` (`clave_de_documento`), o None.

    Las claves antiguas sin empresa (`documents/<carpeta>/v<n>/<fichero>`) no la llevan: quien las lee pasa
    `organization_id`; la migración a un destino propio las renombra con la empresa.
    """
    partes = (clave or "").split("/")
    if len(partes) == 5 and partes[0] == "documents" and _VERSION_EN_CLAVE.fullmatch(partes[3]):
        return partes[1] or None
    return None


class AlmacenPorEmpresa:
    """`file_storage`: el mismo contrato que `S3Service`/`LocalFileStorage`, con el destino de cada empresa.

    - Escribe en el destino ACTIVO de la empresa (`app/services/almacen_por_empresa.destinos`): el propio si su
      modo es `propio`, si no el de la plataforma (`plataforma`, este objeto envuelto).
    - Lee, firma y mide en el activo y, si el fichero no está, en el otro (lo aún no migrado sigue leyéndose).
    - Borra en TODOS (borrado RGPD, retención, papelera): ninguna copia queda en el destino de la empresa.

    La empresa sale de `organization_id` o de la propia clave (`empresa_de_la_clave`); sin ninguna, la plataforma.
    """

    def __init__(self, plataforma):
        self.plataforma = plataforma

    # Compatibilidad: quien preguntaba por el bucket o el cliente de la plataforma.
    @property
    def bucket(self):
        return getattr(self.plataforma, "bucket", None)

    def _destinos(self, clave: Optional[str], organization_id: Optional[str]) -> list:
        org = organization_id or empresa_de_la_clave(clave)
        if not org:
            return [self.plataforma]
        # import tardío: ciclo con app.services.almacen_por_empresa
        from app.services.almacen_por_empresa import destinos
        return destinos(org, self.plataforma)

    def is_available(self) -> bool:
        return self.plataforma.is_available()

    def upload_file(self, file_content: bytes, file_name: str, document_id: str, version_num: int,
                    content_type: str = "application/octet-stream",
                    organization_id: Optional[str] = None) -> Tuple[str, int]:
        destino = self._destinos(None, organization_id)[0]
        return destino.upload_file(file_content, file_name, document_id, version_num, content_type,
                                   organization_id=organization_id)

    def _donde_esta(self, clave: str, organization_id: Optional[str]):
        candidatos = self._destinos(clave, organization_id)
        if len(candidatos) > 1:
            for destino in candidatos:
                if destino.get_file_size(clave) is not None:
                    return destino
        return candidatos[0]

    def get_file_bytes(self, file_key: str, organization_id: Optional[str] = None) -> bytes:
        candidatos = self._destinos(file_key, organization_id)
        for destino in candidatos[:-1]:
            try:
                return destino.get_file_bytes(file_key)
            except FileNotFoundError:
                continue
        return candidatos[-1].get_file_bytes(file_key)

    def generate_presigned_url(self, file_key: str, expiration_hours: Optional[int] = None,
                               organization_id: Optional[str] = None) -> str:
        return self._donde_esta(file_key, organization_id).generate_presigned_url(file_key, expiration_hours)

    def get_file_size(self, file_key: str, organization_id: Optional[str] = None) -> Optional[int]:
        for destino in self._destinos(file_key, organization_id):
            tam = destino.get_file_size(file_key)
            if tam is not None:
                return tam
        return None

    def delete_file(self, file_key: str, organization_id: Optional[str] = None) -> bool:
        borrado = False
        for destino in self._destinos(file_key, organization_id):
            borrado = destino.delete_file(file_key) or borrado
        return borrado

    def put_bytes(self, file_key: str, contenido: bytes, content_type: str = "application/octet-stream",
                  organization_id: Optional[str] = None) -> int:
        return self._destinos(file_key, organization_id)[0].put_bytes(file_key, contenido, content_type)

    def destinos_de_empresa(self, organization_id: str, db=None) -> list:
        """Todos los destinos de la empresa (PENDIENTE 99). Con `db`, su configuración se lee con esa sesión: la
        purga los fija ANTES de borrar las filas (después ya no sabría que tenía un destino propio)."""
        if db is None:
            return self._destinos(None, organization_id)
        # import tardío: ciclo con app.services.almacen_por_empresa
        from app.services.almacen_por_empresa import destinos_con_sesion
        return destinos_con_sesion(db, organization_id, self.plataforma)

    def delete_prefix(self, prefijo: str, organization_id: Optional[str] = None) -> int:
        """Borra el prefijo en todos los destinos de la empresa (PENDIENTE 99). Devuelve los ficheros borrados."""
        return sum(int(d.delete_prefix(prefijo) or 0) for d in self._destinos(None, organization_id)
                   if hasattr(d, "delete_prefix"))


# ── Active backend — auto-selected at startup ──────────────────────────────────

def _build_storage():
    """Return S3 backend if credentials are present, otherwise local disk."""
    s3 = S3Service()
    if s3.is_available():
        logger.info("Document storage: AWS S3")
        return s3
    logger.info("Document storage: local filesystem (uploads/)")
    return LocalFileStorage()


#: El destino de la plataforma (S3 del entorno o disco). PENDIENTE 52: `file_storage` lo envuelve por empresa.
almacen_de_plataforma = _build_storage()
file_storage = AlmacenPorEmpresa(almacen_de_plataforma)
s3_service = file_storage  # legacy name kept for import compatibility
