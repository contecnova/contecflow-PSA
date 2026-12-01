"""UNA forma de decidir un paso de aprobación (FLUJOS_EN_BPM.md, fase P3; D-01 y D-18).

Antes había cinco caminos para aprobar: el motor de aprobaciones (M2), la tarea o acción de
aprobación de BPMN (M1, que ya usa M2), la acción `create_approval` de las reglas (M3, que ya usa
M2), el nodo `approval` del diseñador del Service Desk (M5) y los votos propios de la demanda
(M6), más DOS comités de cambio (CAB de proyecto y CAB ITIL) con reglas de quórum distintas y sin
segregación de funciones en el de proyecto.

Lo que comparten ahora todos los que no son M2 (M2 ya lo hacía y sigue igual):

- **Segregación de funciones** (`exigir_segregacion`): quien pidió no decide. Es el registrador
  único del motor de aprobaciones (`approval_engine._base.exigir_que_no_sea_suyo`: 403 y la
  infracción en `grc_sod` con la regla de la empresa).
- **Quórum** (`necesarias`, `recuento`): «cualquiera» (1), «todos» (n), «mayoría» (n // 2 + 1) o un
  número; se aprueba al llegar y se rechaza en cuanto ya no se puede llegar (contando las
  abstenciones como votos que no suman). Mismas cuentas en el CAB ITIL, el CAB de proyecto y la
  demanda.
- **Votos de comité en una sola tabla** (`votos_de_comite`, modelo `VotoDeComite`, migración
  `238_flujos_motor_comun`): los dos CAB guardaban la misma fila (quién, qué, nota, cuándo) en
  `cab_votes` y `sd_change_approvals`.

Lo que **no** se ha movido al motor de aprobaciones (medido; FLUJOS_EN_BPM.md §6.3): la decisión
del nodo del diseñador y los votos de la demanda siguen guardándose en su motor (el paso del run
y `demand_step_states.votes`, que entra en el registro con hash de la demanda): moverlos a
`approval_requests` cambiaría la bandeja de aprobaciones, sus correos y la decisión final sobre
la entidad sin ganar nada que no den ya estas reglas comunes.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional, Union

#: Decisiones de un voto (vocabulario común de `votos_de_comite`).
PENDIENTE, APROBADO, RECHAZADO, ABSTENCION = "pending", "approved", "rejected", "abstained"
DECISIONES = (PENDIENTE, APROBADO, RECHAZADO, ABSTENCION)

#: Sinónimos que traen los motores (CAB de proyecto: approve/reject/abstain; demanda: approve/reject).
_SINONIMOS = {"approve": APROBADO, "approved": APROBADO, "reject": RECHAZADO, "rejected": RECHAZADO,
              "abstain": ABSTENCION, "abstained": ABSTENCION, "pending": PENDIENTE, None: PENDIENTE}

#: Reglas de quórum con nombre.
REGLAS = ("any", "all", "majority")


def normalizar(decision: Optional[str]) -> str:
    """La decisión en el vocabulario común (lo desconocido cuenta como pendiente)."""
    return _SINONIMOS.get(decision, PENDIENTE)


def necesarias(regla: Union[str, int, None], miembros: int) -> int:
    """Votos a favor que hacen falta: «any» 1, «all» todos, un número tal cual, si no mayoría."""
    n = max(int(miembros or 0), 1)
    if isinstance(regla, int) and not isinstance(regla, bool):
        return max(regla, 1)
    if regla == "any":
        return 1
    if regla == "all":
        return n
    return n // 2 + 1


@dataclass(frozen=True)
class Recuento:
    a_favor: int
    en_contra: int
    abstenciones: int
    pendientes: int
    necesarias: int
    miembros: int

    @property
    def estado(self) -> str:
        """`approved` al llegar al quórum; `rejected` si ya no se puede llegar; si no, `pending`."""
        if self.a_favor >= self.necesarias:
            return APROBADO
        if self.a_favor + self.pendientes < self.necesarias:
            return RECHAZADO
        return PENDIENTE

    def como_dict(self) -> dict:
        return {"a_favor": self.a_favor, "en_contra": self.en_contra, "abstenciones": self.abstenciones,
                "pendientes": self.pendientes, "necesarias": self.necesarias, "miembros": self.miembros,
                "estado": self.estado}


def recuento(decisiones: Iterable[Optional[str]], *, necesarias: int, miembros: Optional[int] = None) -> Recuento:
    """Cuenta los votos. `miembros`: cuántos pueden votar (si no se sabe, los que han votado)."""
    lista = [normalizar(d) for d in decisiones]
    a_favor = lista.count(APROBADO)
    en_contra = lista.count(RECHAZADO)
    abst = lista.count(ABSTENCION)
    emitidos = a_favor + en_contra + abst
    total = max(int(miembros if miembros is not None else len(lista)), emitidos)
    return Recuento(a_favor=a_favor, en_contra=en_contra, abstenciones=abst, pendientes=total - emitidos,
                    necesarias=max(int(necesarias), 1), miembros=total)


def mayoria(a_favor: int, en_contra: int) -> Optional[str]:
    """La decisión que da la votación por mayoría simple (None si empatan)."""
    if a_favor > en_contra:
        return APROBADO
    if en_contra > a_favor:
        return RECHAZADO
    return None


def exigir_segregacion(db, solicitante_id: Optional[str], usuario, modulo: str, entidad_id) -> None:
    """Quien pidió no decide (403 y la infracción registrada). Un solo registrador para todos."""
    from app.services.approval_engine._base import exigir_que_no_sea_suyo
    exigir_que_no_sea_suyo(db, solicitante_id, usuario, modulo, entidad_id)


#: Comités que guardan sus votos en `votos_de_comite`.
COMITE_PROYECTO = "proyecto"   # CAB de las peticiones de cambio de proyecto (`change_requests`)
COMITE_ITIL = "itil"           # CAB de los cambios ITIL del Service Desk (`sd_change_requests`)
COMITES = (COMITE_PROYECTO, COMITE_ITIL)
