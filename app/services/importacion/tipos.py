"""Los tipos importables desde Excel (PENDIENTE 98 y 99) y la puerta de entrada que usan las rutas."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.descargas import Descarga
from app.services.importacion import clientes, cmdb, gastos, imputaciones, motor, personas, proyectos

#: tipo → definición. La capacidad de cada uno es la misma que la de dar de alta esa ficha a mano.
DEFINICIONES = {
    clientes.TIPO: clientes.DEFINICION,
    personas.TIPO: personas.DEFINICION,
    proyectos.TIPO: proyectos.DEFINICION,
    cmdb.TIPO: cmdb.DEFINICION,
    # PENDIENTE 99: los dos que solo tenía la importación CSV antigua (retirada).
    imputaciones.TIPO: imputaciones.DEFINICION,
    gastos.TIPO: gastos.DEFINICION,
}


def plantilla(tipo: str) -> Descarga:
    return motor.plantilla(DEFINICIONES[tipo])


def vista_previa(db: Session, usuario, tipo: str, contenido: bytes, nombre: str) -> dict:
    return motor.vista_previa(db, usuario, DEFINICIONES[tipo], contenido, nombre)


def confirmar(db: Session, usuario, tipo: str, contenido: bytes, nombre: str) -> dict:
    return motor.confirmar(db, usuario, DEFINICIONES[tipo], contenido, nombre)
