from app.schemas._enlaces import EnlaceSeguro
from typing import Optional

from pydantic import BaseModel, Field

from app.models.training import CourseStatus
from app.core.topes_de_texto import TextoLargo, largo_de_columna
from app.schemas._dinero import Dinero
from app.schemas._fechas import FechaOpcional


class CourseIn(BaseModel):
    title: str = Field(..., description="Título del curso de formación", max_length=largo_de_columna("training_courses.title"))
    description: Optional[TextoLargo] = Field(None, description="Descripción del contenido del curso")
    provider: Optional[str] = Field(None, description="Proveedor o plataforma que imparte el curso", max_length=largo_de_columna("training_courses.provider"))
    category: Optional[str] = Field(None, description="Categoría temática del curso", max_length=largo_de_columna("training_courses.category"))
    duration_h: Optional[float] = Field(None, description="Duración del curso en horas")
    url: EnlaceSeguro = Field(None, description="URL de acceso al curso", max_length=largo_de_columna("training_courses.url"))
    cost: Optional[Dinero] = Field(None, description="Coste del curso")


class EnrollmentIn(BaseModel):
    course_id: str = Field(..., description="ID del curso al que se inscribe", max_length=largo_de_columna("training_enrollments.course_id"))
    user_id: str = Field(..., description="ID del usuario inscrito", max_length=largo_de_columna("training_enrollments.user_id"))
    # Segunda auditoria 2026-11: la descripcion decia `dropped`, que no existe;
    # los valores son los de `CourseStatus` y se validan contra el enum.
    status: CourseStatus = Field(CourseStatus.planned, description="Estado de la inscripción (planned, in_progress, completed, cancelled)")
    start_date: FechaOpcional = Field(None, description="Fecha de inicio del curso")
    end_date: FechaOpcional = Field(None, description="Fecha de fin del curso")
    score: Optional[float] = Field(None, description="Puntuación obtenida")
    notes: Optional[TextoLargo] = Field(None, description="Notas sobre la inscripción")


class CertificationIn(BaseModel):
    user_id: str = Field(..., description="ID del usuario certificado", max_length=largo_de_columna("user_certifications.user_id"))
    name: str = Field(..., description="Nombre de la certificación", max_length=largo_de_columna("user_certifications.name"))
    issuer: Optional[str] = Field(None, description="Entidad emisora de la certificación", max_length=largo_de_columna("user_certifications.issuer"))
    cert_id: Optional[str] = Field(None, description="Identificador único de la certificación", max_length=largo_de_columna("user_certifications.cert_id"))
    obtained_at: FechaOpcional = Field(None, description="Fecha de obtención de la certificación")
    expires_at: FechaOpcional = Field(None, description="Fecha de expiración de la certificación")
    url: EnlaceSeguro = Field(None, description="URL de verificación de la certificación", max_length=largo_de_columna("user_certifications.url"))
    notes: Optional[TextoLargo] = Field(None, description="Notas adicionales sobre la certificación")
