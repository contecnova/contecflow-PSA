"""Personas (empleados) desde Excel (PENDIENTE 98).

Una fila es una persona: correo, nombre, usuario (sin él, el correo), rol, departamento, puesto, responsable (por
su correo: una persona ya dada de alta o una del mismo fichero) y horas semanales. Ya está si su correo o su
usuario existen en la empresa: no se duplica ni se cambia.

Altas con los servicios de siempre: `user_service.create_user_record` (correo y usuario libres —un correo de
otra empresa es 409 sin decir de quién—, cupo de usuarios del plan, kit de alta de ALM) y, cuando todas están
dadas de alta, `user_service.set_manager_record` (misma empresa, sin ciclos, con su rastro en la auditoría).
Los externos no se importan: se dan de alta desde su proveedor. Sin contraseña: entran con el inicio de sesión
de la empresa (SSO) o con «He olvidado mi contraseña».

RGPD: el fichero lleva datos personales; no se guarda (solo vive en la memoria de la petición).
"""
from __future__ import annotations

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.topes_de_texto import largo_de_columna
from app.services.importacion import referencias as ref
from app.services.importacion.motor import Columna, Fila, auditar_alta, en_la_fila, normalizar

TIPO = "personas"
CAPACIDAD = "personas.administrar"
#: Roles que se pueden importar (el externo va por su proveedor).
ROLES = ("employee", "team_lead", "pm", "hr", "admin")


def _l(columna: str) -> int:
    return largo_de_columna(columna)


class Personas:
    tipo = TIPO
    capacidad = CAPACIDAD
    columnas = (
        Columna("correo", obligatoria=True, tipo="correo", largo=_l("users.email"), ejemplo="ana.garcia@empresa.example"),
        Columna("nombre_completo", obligatoria=True, largo=_l("users.full_name"),
                ejemplo="importar.ejemplo.personas.nombre_completo"),
        Columna("usuario", largo=_l("users.username"), ejemplo="ana.garcia"),
        Columna("rol", tipo="opcion", opciones=ROLES, ejemplo="importar.opcion.personas.rol.employee"),
        Columna("departamento", largo=_l("users.department"), ejemplo="importar.ejemplo.personas.departamento"),
        Columna("puesto", largo=_l("users.job_title"), ejemplo="importar.ejemplo.personas.puesto"),
        Columna("responsable", tipo="correo", largo=_l("users.email"), ejemplo="jefa@empresa.example"),
        Columna("horas_semana", tipo="numero", ejemplo=40),
    )

    # ── Vista previa ─────────────────────────────────────────────────────────

    def preparar(self, db: Session, usuario, filas: list[Fila]) -> None:
        correos, usuarios = _existentes(db, filas)
        nuevas: set[str] = set()
        for fila in filas:
            if not fila.errores:
                _preparar_persona(fila, correos, usuarios, nuevas)
        for fila in filas:
            if "persona" in fila.acciones:
                _preparar_responsable(fila, correos, nuevas)
            elif _es_su_propio_responsable(fila):  # también con otros errores: se dicen todos a la vez
                fila.error("responsable", "importar_responsable_propio")
            if fila.valores.get("horas_semana") is not None and fila.valores["horas_semana"] <= 0:
                fila.error("horas_semana", "importar_numero_no_valido", valor=fila.vistos.get("horas_semana", ""))

    # ── Alta ─────────────────────────────────────────────────────────────────

    def crear(self, db: Session, usuario, fila: Fila, memoria: dict) -> dict[str, int]:
        from app.schemas.users import UserCreate
        from app.services.user_service import create_user_record
        v = fila.valores
        datos = {"email": v["correo"], "username": fila.datos["usuario"], "full_name": v["nombre_completo"],
                 "role": v.get("rol") or "employee", "department": v.get("departamento"),
                 "job_title": v.get("puesto")}
        if v.get("horas_semana") is not None:
            datos["weekly_capacity_hours"] = v["horas_semana"]
        persona = create_user_record(UserCreate(**datos), usuario, db)
        memoria.setdefault("ids", {})[normalizar(v["correo"])] = persona.id
        if fila.datos.get("responsable"):
            memoria.setdefault("responsables", []).append((fila.numero, persona.id, fila.datos["responsable"]))
        auditar_alta(db, usuario, "user", persona.id, persona.full_name, fila.numero)
        return {"personas": 1}

    def finalizar(self, db: Session, usuario, memoria: dict) -> None:
        """Los responsables, cuando ya están todas: uno puede ser otra persona del mismo fichero."""
        from app.services.user_service import set_manager_record
        ids = memoria.get("ids", {})
        for numero, persona_id, (existente, correo) in memoria.get("responsables", []):
            with en_la_fila(numero):
                set_manager_record(persona_id, existente or ids[correo], usuario, db)


def _existentes(db: Session, filas: list[Fila]) -> tuple[dict[str, str], set[str]]:
    """({correo: id} de las personas de la empresa con esos correos o responsables, {usuarios ya usados})."""
    from app.models.user import User
    correos = ref.valores(filas, "correo", "responsable")
    usuarios = ref.valores(filas, "usuario", "correo")
    if not correos:
        return {}, set()
    encontradas = db.query(User.id, User.email, User.username).filter(or_(
        func.lower(User.email).in_(sorted(c.lower() for c in correos)),
        func.lower(User.username).in_(sorted(u.lower() for u in usuarios)),
    )).all()
    return ({normalizar(email): uid for uid, email, _ in encontradas},
            {normalizar(nombre) for _, _, nombre in encontradas})


def _preparar_persona(fila: Fila, correos: dict[str, str], usuarios: set[str], nuevas: set[str]) -> None:
    correo = normalizar(fila.valores["correo"])
    nombre_de_usuario = fila.valores.get("usuario") or fila.valores["correo"]
    fila.datos["usuario"] = nombre_de_usuario
    if correo in correos or normalizar(nombre_de_usuario) in usuarios or correo in nuevas:
        return
    nuevas.add(correo)
    usuarios.add(normalizar(nombre_de_usuario))
    fila.acciones.append("persona")


def _es_su_propio_responsable(fila: Fila) -> bool:
    correo, responsable = fila.valores.get("correo"), fila.valores.get("responsable")
    return bool(correo and responsable) and normalizar(responsable) == normalizar(correo)


def _preparar_responsable(fila: Fila, correos: dict[str, str], nuevas: set[str]) -> None:
    responsable = fila.valores.get("responsable")
    if not responsable:
        return
    clave = normalizar(responsable)
    if clave == normalizar(fila.valores["correo"]):
        fila.error("responsable", "importar_responsable_propio")
    elif clave in correos:
        fila.datos["responsable"] = (correos[clave], clave)
    elif clave in nuevas:
        fila.datos["responsable"] = (None, clave)
    else:
        fila.error("responsable", "importar_no_encontrado", valor=responsable)


DEFINICION = Personas()
