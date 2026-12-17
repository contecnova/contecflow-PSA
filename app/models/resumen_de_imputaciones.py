"""Resumen mensual de imputaciones (PENDIENTE 79, pieza 2 de docs/propuestas/ESCALA_20_ANIOS.md; migración 371).

Datos DERIVADOS de `imputations`: se pueden borrar y rehacer en cualquier momento
(`python -m app.services.resumen_de_imputaciones reconstruir`). Lo mantiene
`app/services/resumen_de_imputaciones.py`; detalle en docs/RENDIMIENTO.md.

- `resumen_imputaciones_mes`: una fila por empresa, proyecto, persona, tarea y mes con las horas y el coste.
  Las columnas «activas» (`horas`, `coste`, `imputaciones`) cuentan solo las imputaciones activas, como el coste de
  personal y el panel; las «todas» (`horas_todas`, `importe_todas`, `imputaciones_todas`), también las borradas,
  como la lista de proyectos. `coste` es el bruto (`cost_amount` o horas × tarifa de la foto) en la moneda de
  origen; `coste_convertido`, el mismo coste en `moneda_destino` (la de la empresa) con el tipo de cada día, y
  `convertido` dice si está al día (un cambio de tipos o de imputación lo pone a falso hasta la tarea). Ambos en
  `Rate` (NUMERIC(18, 6)) desde la migración 375 (antes `Float`): son sumas intermedias que el panel vuelve a sumar;
  con 2 decimales (`Money`) cada fila redondeaba y, medido con la demo de 10 años, 15 de 366 proyectos se iban
  hasta 0,03 € de la cifra en vivo. Con 6 decimales, iguales al céntimo.
  `horas_facturables` y `horas_sin_tarifa` (sin coste ni tarifa en su foto) son parte de `horas` (migración 376).
- `resumen_imputaciones_total`: lo mismo sin mes, sumado hasta el `hasta` de la empresa (lo que leen el panel y
  la lista de proyectos: una fila por proyecto, persona y tarea, que no crece con los años).
- `resumen_imputaciones_estado`: por empresa, `hasta` = primer día del primer mes que NO está en el resumen
  (desde ahí se suma en vivo). Sin fila, la empresa se calcula entera en vivo, como antes.
"""
from sqlalchemy import Boolean, Column, Date, DateTime, Float, ForeignKey, Index, Integer, PrimaryKeyConstraint, String
from sqlalchemy.sql import func

from app.db.base import Base
from app.models.money import Money, Rate


class _Cifras:
    """Columnas comunes del resumen mensual y del acumulado (ver la cabecera). Clave primaria: proyecto, persona,
    tarea (y mes), en ese orden, la de las lecturas por proyecto."""

    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    #: La tarea de la imputación, o "" sin tarea (forma parte de la clave; sin clave ajena: el resumen es derivado
    #: y una tarea borrada deja sus imputaciones sin tarea, que tampoco cuentan en la eficiencia).
    task_id = Column(String(36), nullable=False, server_default="", default="")
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)

    horas = Column(Float, nullable=False, default=0.0, server_default="0")
    coste = Column(Rate, nullable=False, default=0.0, server_default="0")
    imputaciones = Column(Integer, nullable=False, default=0, server_default="0")
    horas_facturables = Column(Float, nullable=False, default=0.0, server_default="0")
    horas_sin_tarifa = Column(Float, nullable=False, default=0.0, server_default="0")
    horas_todas = Column(Float, nullable=False, default=0.0, server_default="0")
    importe_todas = Column(Money, nullable=True)
    imputaciones_todas = Column(Integer, nullable=False, default=0, server_default="0")

    moneda_origen = Column(String(3), nullable=True)
    moneda_destino = Column(String(3), nullable=True)
    coste_convertido = Column(Rate, nullable=True)
    convertido = Column(Boolean, nullable=False, default=False, server_default="0")
    actualizado_en = Column(DateTime(timezone=True), server_default=func.now(), nullable=True)


class ResumenImputacionMes(_Cifras, Base):
    __tablename__ = "resumen_imputaciones_mes"
    __table_args__ = (
        PrimaryKeyConstraint("project_id", "user_id", "task_id", "mes"),
        Index("ix_resumen_imputaciones_mes_empresa_mes", "organization_id", "mes"),
    )

    mes = Column(Date, nullable=False)


class ResumenImputacionTotal(_Cifras, Base):
    """La suma de `resumen_imputaciones_mes` de los meses anteriores al `hasta` de la empresa (sin mes): lo que lee
    el panel. Sus filas no crecen con los años (una por proyecto, persona y tarea)."""
    __tablename__ = "resumen_imputaciones_total"
    __table_args__ = (
        PrimaryKeyConstraint("project_id", "user_id", "task_id"),
        Index("ix_resumen_imputaciones_total_empresa", "organization_id"),
        Index("ix_resumen_imputaciones_total_tarea", "task_id"),
    )


class ResumenImputacionEstado(Base):
    __tablename__ = "resumen_imputaciones_estado"

    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), primary_key=True)
    #: Primer día del primer mes que no está en el resumen: lo anterior se lee de `resumen_imputaciones_mes`.
    hasta = Column(Date, nullable=False)
    actualizado_en = Column(DateTime(timezone=True), server_default=func.now(), nullable=True)
