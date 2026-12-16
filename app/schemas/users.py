from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.common_enums import UserStatus
from app.core.config import settings
from app.core.topes_de_texto import TextoCodigo, TextoId, TextoNombre, TextoSecreto, largo_de_columna
from app.schemas._dinero import Tarifa
from app.schemas._fechas import MomentoOpcional


def _url_de_avatar(valor: Optional[str]) -> Optional[str]:
    """M-SCH1 (ronda 2 auditoria 2026-11-22): `avatar_url` solo http(s) o una
    ruta propia (`/uploads/...`). Antes cualquier texto: `javascript:` o
    `data:` acababan en un `<img src>` de toda la empresa."""
    if valor is None or valor == "":
        return valor
    v = valor.strip()
    if v.startswith("/") and not v.startswith("//"):
        return v
    if v.lower().startswith(("https://", "http://")):
        return v
    raise ValueError("avatar_url: solo http(s) o una ruta propia")


class UserBase(BaseModel):
    username: str = Field(..., description="Nombre de usuario único", max_length=largo_de_columna("users.username"))
    email: EmailStr = Field(..., description="Correo electrónico del usuario")
    full_name: str = Field(..., description="Nombre completo del usuario", max_length=largo_de_columna("users.full_name"))
    first_name: Optional[str] = Field(default=None, description="Nombre del usuario", max_length=largo_de_columna("users.first_name"))
    last_name: Optional[str] = Field(default=None, description="Apellidos del usuario", max_length=largo_de_columna("users.last_name"))
    department: Optional[str] = Field(default=None, description="Departamento al que pertenece el usuario", max_length=largo_de_columna("users.department"))
    job_title: Optional[str] = Field(default=None, description="Cargo o puesto del usuario", max_length=largo_de_columna("users.job_title"))
    grade: Optional[str] = Field(default=None, max_length=60, description="Grado o categoría profesional (políticas)")
    role: str = Field(default="employee", description="Rol del usuario en el sistema", max_length=largo_de_columna("users.role"))
    status: UserStatus = Field(default=UserStatus.active, description="Estado del usuario")
    weekly_capacity_hours: float = Field(default=settings.DEFAULT_WEEKLY_CAPACITY_HOURS, description="Capacidad semanal en horas")
    organization_id: Optional[str] = Field(default=None, description="ID de la organización principal del usuario", max_length=largo_de_columna("users.organization_id"))
    organization_ids: Optional[list[TextoId]] = Field(default=None, description="IDs de organizaciones a las que pertenece el usuario")


class UserCreate(UserBase):
    password: Optional[TextoSecreto] = Field(default=None, description="Contraseña del usuario (opcional para usuarios LDAP)")
    # Auditoria 2026-11: el formulario de alta los mandaba y pydantic los descartaba.
    # El alta es solo de administradores (`require_admin` en el endpoint).
    hourly_rate: Optional[Tarifa] = Field(default=None, ge=0, description="Tarifa horaria del usuario (solo admin)")
    timezone: Optional[str] = Field(default=None, max_length=50, description="Zona horaria del usuario")
    custom_role_id: Optional[str] = Field(default=None, description="Rol personalizado (restringe modulos)", max_length=largo_de_columna("users.custom_role_id"))


class UserUpdate(BaseModel):
    email: Optional[EmailStr] = Field(default=None, description="Correo electrónico del usuario")
    full_name: Optional[str] = Field(default=None, description="Nombre completo del usuario", max_length=largo_de_columna("users.full_name"))
    first_name: Optional[str] = Field(default=None, description="Nombre del usuario", max_length=largo_de_columna("users.first_name"))
    last_name: Optional[str] = Field(default=None, description="Apellidos del usuario", max_length=largo_de_columna("users.last_name"))
    department: Optional[str] = Field(default=None, description="Departamento al que pertenece el usuario", max_length=largo_de_columna("users.department"))
    job_title: Optional[str] = Field(default=None, description="Cargo o puesto del usuario", max_length=largo_de_columna("users.job_title"))
    grade: Optional[str] = Field(default=None, max_length=60, description="Grado o categoría profesional (políticas)")
    role: Optional[str] = Field(default=None, description="Rol del usuario en el sistema", max_length=largo_de_columna("users.role"))
    status: Optional[UserStatus] = Field(default=None, description="Estado del usuario")
    weekly_capacity_hours: Optional[float] = Field(default=None, description="Capacidad semanal en horas")
    hourly_rate: Optional[Tarifa] = Field(default=None, ge=0, description="Tarifa horaria del usuario (solo admin)")
    phone: Optional[str] = Field(default=None, max_length=40, description="Teléfono de contacto del usuario")
    avatar_url: Optional[str] = Field(default=None, max_length=largo_de_columna("users.avatar_url"), description="URL del avatar del usuario")
    manager_id: Optional[str] = Field(default=None, description="ID del manager del usuario", max_length=largo_de_columna("users.manager_id"))
    timezone: Optional[str] = Field(default=None, description="Zona horaria del usuario", max_length=largo_de_columna("users.timezone"))
    organization_id: Optional[str] = Field(default=None, description="ID de la organización principal del usuario", max_length=largo_de_columna("users.organization_id"))
    organization_ids: Optional[list[TextoId]] = Field(default=None, description="IDs de organizaciones a las que pertenece el usuario")
    custom_role_id: Optional[str] = Field(default=None, description="Rol personalizado (restringe modulos); vacio para quitarlo", max_length=largo_de_columna("users.custom_role_id"))

    @field_validator("avatar_url")
    @classmethod
    def _avatar(cls, v):
        return _url_de_avatar(v)


class UserSelfUpdate(BaseModel):
    """Campos que el propio usuario puede editar (sin privilegios)."""

    email: Optional[EmailStr] = Field(default=None, description="Correo electrónico del usuario")
    first_name: Optional[TextoNombre] = Field(default=None, description="Nombre del usuario")
    last_name: Optional[TextoNombre] = Field(default=None, description="Apellidos del usuario")
    full_name: Optional[TextoNombre] = Field(default=None, description="Nombre completo del usuario")
    phone: Optional[str] = Field(default=None, max_length=40, description="Teléfono de contacto del usuario")
    job_title: Optional[TextoNombre] = Field(default=None, description="Cargo o puesto del usuario")
    avatar_url: Optional[str] = Field(default=None, max_length=1000, description="URL del avatar del usuario")
    timezone: Optional[TextoCodigo] = Field(default=None, description="Zona horaria del usuario")

    @field_validator("avatar_url")
    @classmethod
    def _avatar(cls, v):
        return _url_de_avatar(v)


class UserOrganizationOut(BaseModel):
    id: str = Field(..., description="Identificador de la organización")
    name: Optional[str] = Field(default=None, description="Nombre de la organización")
    slug: Optional[str] = Field(default=None, description="Identificador corto único de la organización (slug)")

    class Config:
        from_attributes = True


class UserPublic(UserBase):
    id: str = Field(..., description="Identificador del usuario")
    # PENDIENTE 78 (13-12-2026): de salida el correo es el ya validado al guardarlo; `EmailStr` lo volvía a validar
    # (`email_validator`) en cada persona de cada respuesta: 250 ms de 350 en una página de 500 tareas.
    email: str = Field(..., description="Correo electrónico del usuario")
    external_company: Optional[str] = Field(default=None, description="Proveedor, si es externo (marca «Externo · proveedor»)")
    is_active: bool = Field(default=True, description="Indica si el usuario está activo")
    avatar_url: Optional[str] = Field(default=None, description="URL del avatar del usuario")
    last_login: MomentoOpcional = Field(default=None, description="Fecha y hora del último inicio de sesión")
    created_at: datetime = Field(..., description="Fecha y hora de creación del usuario")
    manager_id: Optional[str] = Field(default=None, description="ID del manager del usuario")
    manager_name: Optional[str] = Field(default=None, description="Nombre del manager del usuario")
    phone: Optional[str] = Field(default=None, description="Teléfono de contacto del usuario")
    organizations: Optional[list[UserOrganizationOut]] = Field(default=None, description="Organizaciones a las que pertenece el usuario")
    custom_role_id: Optional[str] = Field(default=None, description="Rol personalizado asignado")
    # Auditoria 2026-11: la ficha de Ajustes > Usuarios la edita y el listado no la mandaba.
    timezone: Optional[str] = Field(default=None, description="Zona horaria del usuario")
    # Auditoria 2026-11: el panel de perfil lo leia para ocultar el cambio de
    # contrasena a quien entra por SSO, y no venia nunca.
    sso_provider: Optional[str] = Field(default=None, description="Proveedor SSO con el que entra, si lo hay")
    blocked_routes: list[str] = Field(default_factory=list, description="Rutas de pantalla cerradas por el rol (solo en /auth/me y el login)")
    capacidades: list[str] = Field(default_factory=list, description="Capacidades efectivas (app.core.capacidades; solo en /auth/me y el login)")
    impersonated_by: Optional[str] = Field(default=None, description="Correo del superadmin que ha entrado como este usuario («entrar como»)")
    account_security: Optional[dict] = Field(default=None, description="Políticas de cuenta: cambio de contraseña obligatorio, caducidad, MFA pendiente (solo en /auth/me y el login)")
    correo_pendiente: Optional[str] = Field(default=None, description="Correo nuevo pendiente de confirmar por enlace (solo en PATCH /users/me)")

    class Config:
        from_attributes = True


class UserWithRate(UserPublic):
    """Extended view for admin/hr — includes confidential rate."""

    hourly_rate: Optional[Tarifa] = Field(default=None, description="Tarifa horaria del usuario (confidencial)")
    ldap_dn: Optional[str] = Field(default=None, description="Distinguished Name (DN) del usuario en LDAP")


class PersonaVisible(BaseModel):
    """Ficha mínima de otra persona (`politica_de_visibilidad.CAMPOS_DE_FICHA_MINIMA`).

    Lo que ve un subcontratado de la gente de sus proyectos, y lo que lleva el
    selector de personas (`GET /users/directory`): quién es, su cara y qué hace.
    """

    id: str = Field(..., description="Identificador del usuario")
    full_name: str = Field(..., description="Nombre completo")
    first_name: Optional[str] = Field(default=None, description="Nombre")
    last_name: Optional[str] = Field(default=None, description="Apellidos")
    avatar_url: Optional[str] = Field(default=None, description="URL del avatar")
    role: Optional[str] = Field(default=None, description="Rol base en el sistema")
    job_title: Optional[str] = Field(default=None, description="Puesto")
    external_company: Optional[str] = Field(default=None, description="Proveedor, si es externo")


class PersonaInterna(PersonaVisible):
    """Fila de `GET /users` para quien no ve la ficha ajena (el empleado):
    `politica_de_visibilidad.CAMPOS_DE_FICHA_INTERNA`. Sin correo, teléfono,
    manager ni datos de acceso (segunda auditoría 2026-11)."""

    department: Optional[str] = Field(default=None, description="Departamento")
    is_active: bool = Field(default=True, description="Indica si la persona está activa")


class UserLoad(BaseModel):
    user: UserPublic = Field(..., description="Información pública del usuario")
    current_load_pct: float = Field(..., description="Porcentaje de carga actual del usuario")
    hours_this_week: float = Field(..., description="Horas registradas en la semana actual")
    hours_this_month: float = Field(..., description="Horas registradas en el mes actual")
    active_tasks: int = Field(..., description="Número de tareas activas del usuario")
    active_projects: int = Field(..., description="Número de proyectos activos del usuario")
    hourly_rate: Optional[Tarifa] = Field(default=None, description="Tarifa horaria del usuario (solo admin/hr)")
