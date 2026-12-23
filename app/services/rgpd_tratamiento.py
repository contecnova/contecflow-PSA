"""¿Se puede tratar a esta persona para esta finalidad? — un solo punto de decisión (PENDIENTE 7b, 09-12-2026).

Antes, el consentimiento de BI y la limitación del tratamiento (art. 18 RGPD) se registraban pero ningún tratamiento
los consultaba. Ahora todos preguntan aquí:

- **Limitación vigente** (`rgpd_limitaciones`, migración 263): la persona queda fuera de TODAS las finalidades (los
  datos se conservan; solo se tratan para conservarlos o para reclamaciones).
- **Consentimiento** (registro de `bi_gdpr_service`, por propósito): quien lo **retira** queda fuera de esa finalidad.
  Si la empresa exige consentimiento expreso para la finalidad (ajuste `RGPD_CONSENT_REQUIRED_*`, por defecto no: la
  base es el contrato o el interés legítimo), queda fuera también quien no lo ha dado.

Las finalidades son un catálogo (no se repiten cadenas por el código). La decisión se calcula una vez por sesión de
base de datos y empresa (una petición o una tarea): dos consultas, sin caché entre peticiones, así que un cambio de
consentimiento o una limitación se aplican en la siguiente petición.

Multitenant: todo va por la empresa que se pasa (y el filtro de la sesión). Auditoría: `registrar_exclusion` deja en la
cadena cuántas personas se excluyeron y dónde, nunca quiénes (minimización).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional

from sqlalchemy.orm import Session
from app.models.cab import RgpdLimitacion
from app.models.user import User
from app.services.settings_service.runtime import get_runtime_bool
from sqlalchemy import func


@dataclass(frozen=True)
class Finalidad:
    clave: str
    #: propósito con el que se registra el consentimiento (`bi_gdpr_service.record_consent(purpose=...)`).
    proposito: Optional[str]
    #: ajuste por empresa que exige consentimiento expreso (None: no hay consentimiento propio de la finalidad).
    ajuste_consentimiento: Optional[str]


ANALITICA = Finalidad("analitica", "analytics", "RGPD_CONSENT_REQUIRED_ANALYTICS")
IA = Finalidad("ia", "ai", "RGPD_CONSENT_REQUIRED_AI")
#: Grabación y transcripción: el consentimiento es el de cada reunión o llamada (sus propios flujos); aquí solo pesa la
#: limitación.
GRABACION = Finalidad("grabacion", None, None)

FINALIDADES = {f.clave: f for f in (ANALITICA, IA, GRABACION)}
RECURSO_AUDITORIA = "rgpd.tratamiento"


@dataclass(frozen=True)
class Exclusion:
    """Quién queda fuera de una finalidad en una empresa."""
    usuarios: frozenset
    correos: frozenset
    #: True si la empresa exige consentimiento expreso: solo valen los que lo dieron (`consentidos`).
    exige_consentimiento: bool = False
    consentidos: frozenset = frozenset()

    def fuera(self, *, user_id: Optional[str] = None, email: Optional[str] = None) -> bool:
        correo = (email or "").strip().lower() or None
        if (user_id and str(user_id) in self.usuarios) or (correo and correo in self.correos):
            return True
        if self.exige_consentimiento:
            return not ((user_id and str(user_id) in self.consentidos) or (correo and correo in self.consentidos))
        return False

    @property
    def vacia(self) -> bool:
        return not self.usuarios and not self.correos and not self.exige_consentimiento


def _finalidad(finalidad) -> Finalidad:
    return finalidad if isinstance(finalidad, Finalidad) else FINALIDADES[str(finalidad)]


def _exige(db: Session, f: Finalidad, org: str) -> bool:
    if not f.ajuste_consentimiento:
        return False
    return bool(get_runtime_bool(db, f.ajuste_consentimiento, org, default=False))


def _calcular(db: Session, org: str, f: Finalidad) -> Exclusion:
    usuarios, correos = set(), set()
    for uid, correo in db.query(RgpdLimitacion.subject_user_id, RgpdLimitacion.subject_email).filter(
            RgpdLimitacion.organization_id == org, RgpdLimitacion.levantada_at.is_(None)):
        if uid:
            usuarios.add(str(uid))
        if correo:
            correos.add(correo.strip().lower())
    consentidos: set = set()
    if f.proposito:
        # import tardío: ciclo con app.services.bi_gdpr_service
        from app.services.bi_gdpr_service import _consentimientos
        for sujeto, por_proposito in _consentimientos(db, org).items():
            registro = (por_proposito or {}).get(f.proposito)
            if not registro:
                continue
            clave = str(sujeto).strip()
            destino = correos if "@" in clave else usuarios
            if registro.get("consented") is False:
                destino.add(clave.lower() if "@" in clave else clave)
            elif registro.get("consented") is True:
                consentidos.add(clave.lower() if "@" in clave else clave)
    if correos:
        # Una persona interna limitada (o que retiró el consentimiento) por su correo queda fuera también por su id.
        usuarios |= {str(u) for (u,) in db.query(User.id).filter(
            User.organization_id == org, func.lower(User.email).in_(sorted(correos)))}
    return Exclusion(frozenset(usuarios), frozenset(correos), _exige(db, f, org), frozenset(consentidos))


def exclusion(db: Session, org: Optional[str], finalidad) -> Exclusion:
    """Quién queda fuera de `finalidad` en la empresa `org` (calculado una vez por sesión y empresa)."""
    f = _finalidad(finalidad)
    if not org:
        return Exclusion(frozenset(), frozenset())
    cache = db.info.setdefault("rgpd_exclusion", {})
    clave = (str(org), f.clave)
    if clave not in cache:
        cache[clave] = _calcular(db, str(org), f)
    return cache[clave]


def ids_excluidos(db: Session, org: Optional[str], finalidad) -> tuple[str, ...]:
    """Los ids de las personas INTERNAS fuera de `finalidad` (para filtrar consultas por id, p. ej. el motor analítico).

    Con consentimiento expreso exigido, todas las de la empresa que no lo han dado."""
    ex = exclusion(db, org, finalidad)
    ids = set(ex.usuarios)
    if ex.exige_consentimiento and org:
        ids |= {str(u) for (u,) in db.query(User.id).filter(User.organization_id == str(org))} - set(ex.consentidos)
    return tuple(sorted(ids))


def olvidar(db: Session) -> None:
    """Tras registrar un consentimiento o una limitación en la misma sesión, que la decisión se recalcule."""
    db.info.pop("rgpd_exclusion", None)


def puede_tratar(db: Session, org: Optional[str], finalidad, *, user_id: Optional[str] = None,
                 email: Optional[str] = None) -> bool:
    return not exclusion(db, org, finalidad).fuera(user_id=user_id, email=email)


def filtrar(db: Session, org: Optional[str], finalidad, filas: Iterable, *, clave_usuario: str = "user_id",
            clave_correo: Optional[str] = None) -> tuple[list, int]:
    """Las filas (dicts) de personas que se pueden tratar, y cuántas se quitaron. Las filas sin persona se quedan."""
    ex = exclusion(db, org, finalidad)
    filas = list(filas)
    if ex.vacia:
        return filas, 0
    quedan = [r for r in filas
              if not ((r.get(clave_usuario) or (clave_correo and r.get(clave_correo)))
                      and ex.fuera(user_id=r.get(clave_usuario), email=r.get(clave_correo) if clave_correo else None))]
    return quedan, len(filas) - len(quedan)


def registrar_exclusion(db: Session, org: Optional[str], finalidad, donde: str, cuantas: int, actor=None, *,
                        unidad: str = "personas") -> None:
    """Deja en la cadena de auditoría que se excluyeron `cuantas` personas (o filas) de `finalidad` en `donde`
    (sin quiénes)."""
    if not cuantas or not org:
        return
    f = _finalidad(finalidad)
    # Una vez por sesión (petición o tarea), finalidad y sitio: una herramienta que consulta varias veces no repite.
    hechas = db.info.setdefault("rgpd_exclusion_registrada", set())
    if (str(org), f.clave, donde) in hechas:
        return
    hechas.add((str(org), f.clave, donde))
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    audit_log(db, actor, "RGPD_TRATAMIENTO_EXCLUIDO", RECURSO_AUDITORIA, f.clave, donde,
              metadata={"finalidad": f.clave, "donde": donde, unidad: int(cuantas)},
              organization_id=str(org))


def registrar_exclusion_y_confirmar(db: Session, org: Optional[str], finalidad, donde: str, cuantas: int, *,
                                    unidad: str = "personas") -> None:
    """`registrar_exclusion` con su propia transacción: para el filtro de respuestas de `ruta_rgpd`, que usa una
    sesión aparte de la de la ruta (10-12-2026, PENDIENTE 62: el commit iba en la capa API)."""
    registrar_exclusion(db, org, finalidad, donde, cuantas, unidad=unidad)
    db.commit()


def quitar_personas(db: Session, org: Optional[str], finalidad, objetos: Iterable, donde: str, actor=None, *,
                    id_de=lambda o: getattr(o, "id", None), correo_de=None, unidad: str = "personas") -> list:
    """Los objetos (personas o filas de una persona) que se pueden tratar; deja en la auditoría cuántos se quitaron.

    Sin `org`, la empresa de la sesión. Para filtrar en origen (antes de calcular totales) en los servicios."""
    org = org or db.info.get("organization_id")
    ex = exclusion(db, org, finalidad)
    objetos = list(objetos)
    if ex.vacia:
        return objetos
    quedan = [o for o in objetos
              if not ex.fuera(user_id=id_de(o), email=correo_de(o) if correo_de else None)]
    registrar_exclusion(db, org, finalidad, donde, len(objetos) - len(quedan), actor, unidad=unidad)
    return quedan


def acotar_consulta(q, db: Session, org: Optional[str], finalidad, columna, donde: str, actor=None, *,
                    propio: Optional[str] = None):
    """La consulta sin las personas fuera de `finalidad` (por `columna`, el id de la persona).

    `propio`: el id de quien pregunta, que siempre ve lo suyo (tratar los datos propios a petición propia no es la
    finalidad que se limitó). Deja en la auditoría cuántas personas se dejaron fuera."""
    org = org or db.info.get("organization_id")
    ids = [i for i in ids_excluidos(db, org, finalidad) if i != propio]
    if not ids:
        return q
    registrar_exclusion(db, org, finalidad, donde, len(ids), actor)
    return q.filter(~columna.in_(ids))


def bloqueado(db: Session, org: Optional[str], finalidad, donde: str, actor=None, *, user_id: Optional[str] = None,
              email: Optional[str] = None) -> bool:
    """True si el contenido trata de una persona fuera de `finalidad` (p. ej. el solicitante de un ticket antes de
    mandarlo a la IA). Si lo está, lo deja en la auditoría (una persona, sin decir cuál)."""
    org = org or db.info.get("organization_id")
    if not (user_id or email) or puede_tratar(db, org, finalidad, user_id=user_id, email=email):
        return False
    registrar_exclusion(db, org, finalidad, donde, 1, actor)
    return True


def bloqueado_ticket(db: Session, ticket, finalidad, donde: str, actor=None) -> bool:
    """`bloqueado` para el solicitante de un ticket (interno por su id; externo o cliente por su correo)."""
    return bloqueado(db, getattr(ticket, "organization_id", None), finalidad, donde, actor,
                     user_id=getattr(ticket, "requester_user_id", None),
                     email=getattr(ticket, "requester_email", None))
