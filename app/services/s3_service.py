"""
Document storage service.

Uses AWS S3 when credentials are configured (AWS_ACCESS_KEY + AWS_SECRET_KEY),
otherwise falls back to local disk storage under ``<project_root>/uploads/``.

Both backends expose the same interface so the rest of the codebase never
needs to know which backend is active.
"""
import re
import uuid
import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Optional, Tuple

from app.core.config import settings
from app.core.security import create_access_token
from botocore.exceptions import ClientError
from app.core.codigos_de_error import ErrorConCodigo

logger = logging.getLogger(__name__)

# Root for local file uploads (sibling of app/)
_LOCAL_UPLOAD_ROOT = Path(__file__).resolve().parent.parent.parent / "uploads"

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
        # Key mirrors the S3 path convention so switching backends is painless
        relative_key = clave_de_documento(file_name, document_id, version_num, organization_id)
        raiz = _LOCAL_UPLOAD_ROOT.resolve()
        full_path = (raiz / relative_key).resolve()
        if not full_path.is_relative_to(raiz):   # 29-11-2026: nunca fuera de uploads/
            raise PermissionError("Access denied: path outside upload root")
        full_path.parent.mkdir(parents=True, exist_ok=True)
        with open(full_path, "xb") as destino:   # 29-11-2026: nunca pisa un fichero existente
            destino.write(file_content)
        logger.info(f"File saved locally: {full_path}")
        return relative_key, len(file_content)

    def generate_presigned_url(self, file_key: str, expiration_hours: Optional[int] = None) -> str:
        """Return a short-lived API URL with a scoped access token for local files."""
        ttl_minutes = max(1, int((expiration_hours or 1) * 60))
        token = create_access_token(
            subject="document-file",
            extra={"document_file_access": True, "file_key": file_key},
            expires_delta=timedelta(minutes=ttl_minutes),
        )
        return f"/api/v1/documents/file/{file_key}?access={token}"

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
        return path.read_bytes()

    def delete_file(self, file_key: str) -> bool:
        path = _LOCAL_UPLOAD_ROOT / file_key
        if path.exists():
            path.unlink()
            logger.info(f"Local file deleted: {file_key}")
            return True
        return False

    def get_file_size(self, file_key: str) -> Optional[int]:
        path = _LOCAL_UPLOAD_ROOT / file_key
        return path.stat().st_size if path.exists() else None


# ── S3 backend ─────────────────────────────────────────────────────────────────

class S3Service:
    """AWS S3 file storage service.

    La configuracion sale del entorno (`AWS_*`): un unico almacen para todas
    las empresas. Ronda 2 auditoria 2026-11-22: se retira `reload_from_db`, que
    no tenia llamantes y, de llamarse, cambiaba el cliente del objeto GLOBAL
    (`file_storage`) para todas las peticiones en curso de otras empresas. El
    S3 por empresa queda pendiente: exige guardar en cada fichero en que
    almacen se escribio (columna nueva, migracion) para poder seguir leyendo
    los ya subidos, y una instancia por empresa en vez de mutar la global.
    """

    def __init__(self):
        self.bucket = settings.AWS_S3_BUCKET
        self.region = settings.AWS_REGION
        self.url_expiration_hours = settings.S3_URL_EXPIRATION_HOURS
        self.client = None
        self._access_key = settings.AWS_ACCESS_KEY
        self._secret_key = settings.AWS_SECRET_KEY

        self._endpoint_url = settings.AWS_S3_ENDPOINT_URL
        try:
            self.client = self._build_client()
            logger.info(
                "S3Service initialized: bucket=%s, region=%s, endpoint=%s",
                self.bucket, self.region, self._endpoint_url or "AWS",
            )
        except Exception as e:
            logger.warning(f"S3 client could not be initialised: {e}")

    def _build_client(self):
        """Construye el cliente boto3. ÚNICO sitio donde se hace.

        Antes había dos bloques idénticos (aquí y en el antiguo `reload_from_db`) y añadir
        un parámetro en uno y olvidarlo en el otro dejaba el cliente recargado
        con una configuración distinta a la inicial — el tipo de divergencia que
        sólo se manifiesta después de cambiar credenciales en caliente.
        """
        import boto3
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
        forzar_ruta = settings.AWS_S3_FORCE_PATH_STYLE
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
                Metadata={
                    "original_filename": file_name,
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

        expiration_seconds = (expiration_hours or self.url_expiration_hours) * 3600
        try:
            return self.client.generate_presigned_url(
                "get_object",
                Params={"Bucket": self.bucket, "Key": s3_key},
                ExpiresIn=expiration_seconds,
            )
        except ClientError as e:
            raise ErrorConCodigo("servicio_externo_fallo", detail=f"Failed to generate presigned URL: {str(e)}", servicio="S3")

    def delete_file(self, s3_key: str) -> bool:
        if not self.is_available():
            return False
        try:
            from botocore.exceptions import ClientError
            self.client.delete_object(Bucket=self.bucket, Key=s3_key)
            return True
        except ClientError as e:
            logger.error(f"Failed to delete S3 file: {e}")
            return False

    def get_file_bytes(self, s3_key: str) -> bytes:
        """Los bytes del objeto, con el mismo contrato que `LocalFileStorage.get_file_bytes` (03-12-2026).

        Faltaba: con S3 (el stack Docker y producción) el índice de conocimiento, la descarga con marca de agua, las
        evidencias de auditoría y los documentos del portal fallaban con AttributeError. Sin el objeto,
        FileNotFoundError, como el de disco.
        """
        if not self.is_available():
            raise FileNotFoundError(f"Almacén S3 no disponible para {s3_key}")
        from botocore.exceptions import ClientError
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
        except Exception:
            logger.warning("Error obteniendo tamaño de archivo S3 key=%s", s3_key, exc_info=True)
            return None


# ── Active backend — auto-selected at startup ──────────────────────────────────

def _build_storage():
    """Return S3 backend if credentials are present, otherwise local disk."""
    s3 = S3Service()
    if s3.is_available():
        logger.info("Document storage: AWS S3")
        return s3
    logger.info("Document storage: local filesystem (uploads/)")
    return LocalFileStorage()


s3_service = _build_storage()  # legacy name kept for import compatibility
file_storage = s3_service       # preferred alias
