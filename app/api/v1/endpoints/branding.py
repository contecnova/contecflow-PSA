# Auditoría 2026-08 (hallazgo 22). Este módulo estaba en
# `app/api/v1/endpoints/v239/`, un directorio nombrado por número de versión. El
# fichero ya se llamaba por su dominio; lo que agrupaba por versión era la
# carpeta. Las rutas no han cambiado: el prefijo lo pone el registro en
# `routers/`, no la ruta del fichero.
from __future__ import annotations

from app.schemas._enlaces import EnlaceSeguro
import json
from typing import Dict, Optional

from fastapi import APIRouter, Depends, File, UploadFile
from pydantic import BaseModel, field_validator
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user, get_db, requiere_capacidad
from app.core.responses import APIResponse
from app.models.user import User
from app.core.abac_enforce import enforce_abac
from app.services import branding_service as svc
from app.services import logotipo_de_empresa as logotipo
from app.api.descargas import respuesta_entera
from app.core.codigos_de_error import ErrorConCodigo
from app.core.topes_de_texto import TextoCodigo, TextoEmail, TextoLargo, TextoNombre
from app.core.async_db import run_db
from app.core.tenancy import assert_org_id_is_own
from app.core.uploads import read_upload_within_limit
from app.models.white_label import OrgBranding

router = APIRouter()


class BrandingUpdate(BaseModel):
    app_name: Optional[TextoNombre] = None
    tagline: Optional[TextoNombre] = None
    logo_url: EnlaceSeguro = None
    favicon_url: EnlaceSeguro = None
    primary_color: Optional[TextoCodigo] = None
    secondary_color: Optional[TextoCodigo] = None
    accent_color: Optional[TextoCodigo] = None
    background_color: Optional[TextoCodigo] = None
    text_color: Optional[TextoCodigo] = None
    custom_domain: Optional[TextoNombre] = None
    support_email: Optional[TextoEmail] = None
    privacy_url: EnlaceSeguro = None
    terms_url: EnlaceSeguro = None
    welcome_message: Optional[TextoLargo] = None
    login_background_url: EnlaceSeguro = None
    footer_text: Optional[TextoLargo] = None
    help_url: EnlaceSeguro = None
    hide_powered_by: Optional[bool] = None
    enable_portal: Optional[bool] = None
    enable_ai: Optional[bool] = None
    custom_css_vars: Optional[Dict[str, str]] = None

    @field_validator(
        "primary_color",
        "secondary_color",
        "accent_color",
        "background_color",
        "text_color",
        mode="before",
    )
    @classmethod
    def validate_color(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not (v.startswith("#") and len(v) in (4, 7, 9)):
            raise ErrorConCodigo("color_hex_no_valido", detail="Color must be a valid hex value like #RRGGBB")
        return v

    @field_validator("custom_domain", mode="before")
    @classmethod
    def validate_domain(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            if "/" in v or " " in v:
                raise ErrorConCodigo("dominio_no_valido", detail="custom_domain must be a bare hostname, e.g. pm.company.com")
        return v


def _branding_out(b) -> dict:
    return {
        "id": b.id,
        "organization_id": b.organization_id,
        "app_name": b.app_name,
        "tagline": b.tagline,
        "logo_url": b.logo_url,
        "favicon_url": b.favicon_url,
        "primary_color": b.primary_color,
        "secondary_color": b.secondary_color,
        "accent_color": b.accent_color,
        "background_color": b.background_color,
        "text_color": b.text_color,
        "custom_domain": b.custom_domain,
        "support_email": b.support_email,
        "privacy_url": b.privacy_url,
        "terms_url": b.terms_url,
        "welcome_message": b.welcome_message,
        "login_background_url": b.login_background_url,
        "footer_text": b.footer_text,
        "help_url": b.help_url,
        "hide_powered_by": b.hide_powered_by,
        "enable_portal": b.enable_portal,
        "enable_ai": b.enable_ai,
        "custom_css_vars": _variables_css(b.custom_css_vars),
        "updated_at": str(b.updated_at) if b.updated_at else None,
        # PENDIENTE 96: el logotipo subido, por la API (nunca la clave del almacén). Sin él, None: todo como antes.
        "tiene_logotipo": bool(getattr(b, "logo_clave", None)),
        "logotipo_url": logotipo.url_interna(b.organization_id, getattr(b, "logo_clave", None)),
    }


def _con_limites_del_logotipo(db: Session, org_id: str, datos: dict) -> dict:
    """Lo que la pantalla de Marca enseña junto al botón de subir: tamaño máximo (ajuste de la empresa, ya en la foto
    de ajustes en memoria: sin consulta nueva) y tipos admitidos."""
    datos["logotipo_max_mb"] = logotipo.tope_en_bytes(db, org_id) // (1024 * 1024)
    datos["logotipo_tipos"] = logotipo.ACEPTA
    return datos


def _variables_css(crudo: Optional[str]) -> dict:
    """13-12-2026: el JSON de variables guardado; si no es un objeto JSON válido, ninguna (antes un 500 en cada
    pantalla, porque la marca se pide al entrar)."""
    try:
        valor = json.loads(crudo) if crudo else {}
    except ValueError:
        return {}
    return valor if isinstance(valor, dict) else {}


# ── Los valores por defecto de la marca: una sola fuente ─────────────────────
#
# Auditoria 2026-08 (hallazgo 32). Este endpoint devolvia, para una organizacion
# sin marca configurada, un diccionario de literales escritos a mano que
# duplicaba los `default=` del modelo. Ya habia divergido en dos sentidos:
#
#   · `app_name` devolvia **"NexusPM"** —un nombre de producto anterior, que
#     todavia aparece en los docstrings de esign, jira y m365— mientras el
#     modelo declara `default="Contecflow"`. Cualquier organizacion que no
#     hubiera tocado su marca veia ese nombre EN SU INTERFAZ;
#   · faltaban `background_color` y `text_color`, o sea 2 de los 5 colores, asi
#     que quien leia la API para una organizacion sin configurar recibia un
#     payload incompleto.
#
# Ahora los defectos se leen de los `default=` declarados en el modelo, que es
# donde ya estaban. Duplicar valores por defecto no es un problema de estilo: es
# garantizar que un dia divergen, y aqui ya lo habian hecho.
#
# `app_name` es la excepcion deliberada: el nombre por defecto no es un valor de
# marca del cliente sino el de la plataforma, asi que sale de la configuracion y
# no de una constante del modelo — asi un despliegue con otro `PROJECT_NAME` no
# ensena un nombre que no es el suyo.


def _defecto_declarado(nombre_de_columna: str):
    """El `default=` que el modelo declara para esa columna.

    Se lee de los metadatos de la tabla y no del modelo instanciado a proposito:
    los `default=` de SQLAlchemy se aplican en el INSERT, no al acceder al
    atributo, asi que un `OrgBranding()` recien construido los tiene todos a
    `None` y no sirve para esto.
    """

    columna = OrgBranding.__table__.columns.get(nombre_de_columna)
    defecto = getattr(columna, "default", None) if columna is not None else None
    return getattr(defecto, "arg", None) if defecto is not None else None


#: Los campos cuyo valor por defecto sale del modelo. `app_name` no esta aqui:
#: ver la nota de arriba.
_CAMPOS_CON_DEFECTO_DEL_MODELO = (
    "primary_color", "secondary_color", "accent_color",
    "background_color", "text_color",
    "hide_powered_by", "enable_portal", "enable_ai",
)


def _marca_por_defecto(org_id: str) -> dict:
    """La marca de una organización que nunca la ha configurado."""
    datos = {
        "organization_id": org_id,
        "app_name": settings.PROJECT_NAME,
        "custom_css_vars": {},
        "is_default": True,
        "tiene_logotipo": False,
        "logotipo_url": None,
    }
    for campo in _CAMPOS_CON_DEFECTO_DEL_MODELO:
        datos[campo] = _defecto_declarado(campo)
    return datos


@router.get("/orgs/{org_id}/branding", summary="Get tenant branding config")
def get_branding(
    org_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    branding = svc.marca_de_la_organizacion(db, current_user, org_id)
    if not branding:
        return APIResponse.ok(data=_con_limites_del_logotipo(db, org_id, _marca_por_defecto(org_id)))
    return APIResponse.ok(data=_con_limites_del_logotipo(db, org_id, _branding_out(branding)))


@router.put("/orgs/{org_id}/branding", summary="Update tenant branding (admin)")
def update_branding(
    org_id: str,
    payload: BrandingUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("org.administrar")),
):
    branding = svc.guardar_marca(
        db, current_user, org_id, payload.dict(exclude_none=True))
    return APIResponse.ok(data=_branding_out(branding))


@router.delete("/orgs/{org_id}/branding", summary="Reset branding to defaults (admin)", status_code=204)
def reset_branding(
    org_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("org.administrar")),
):
    enforce_abac(db, current_user, "org_branding", org_id, action="delete")
    svc.restablecer_marca(db, current_user, org_id)
    return None


# ── Logotipo de la empresa (PENDIENTE 96, `app/services/logotipo_de_empresa.py`) ─────────────────────────────────

@router.get("/orgs/{org_id}/branding/logotipo", summary="Logotipo de la empresa (imagen; solo su gente)")
def ver_logotipo(
    org_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Con sesión de la empresa (`assert_org_id_is_own` dentro): otra empresa recibe 404, igual que sin logotipo.
    return respuesta_entera(logotipo.descarga(logotipo.de_mi_empresa(db, current_user, org_id)))


@router.post("/orgs/{org_id}/branding/logotipo", summary="Subir el logotipo de la empresa (admin)")
async def subir_logotipo(
    org_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("org.administrar")),
):
    # La empresa antes de leer el fichero: a otra empresa ni se le lee la subida.
    assert_org_id_is_own(current_user, org_id, detail="Organization not found")
    tope = await run_db(logotipo.tope_en_bytes, db, org_id)
    contenido = await read_upload_within_limit(file, tope)
    fila = await run_db(logotipo.subir, db, current_user, org_id, contenido, file.filename or "", file.content_type)
    return APIResponse.ok(data=await run_db(lambda: _con_limites_del_logotipo(db, org_id, _branding_out(fila))))


@router.delete("/orgs/{org_id}/branding/logotipo", summary="Quitar el logotipo de la empresa (admin)",
               status_code=204)
def quitar_logotipo(
    org_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("org.administrar")),
):
    logotipo.quitar(db, current_user, org_id)
    return None
