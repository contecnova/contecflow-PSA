"""Resúmenes precalculados de cumplimiento, presupuestos y rentabilidad (PENDIENTE 147, 22-12-2026; migración 385).

Datos DERIVADOS: la respuesta ya calculada de una pantalla pesada, por empresa, tipo y parámetros. Se pueden borrar en
cualquier momento (la pantalla vuelve a calcular en vivo y guarda otra vez). Los mantiene
`app/services/resumenes_precalculados.py`; detalle en docs/RENDIMIENTO.md §11.

- `tipo`: qué se guarda (`presupuestos.lista`, `presupuestos.resumen`, `presupuestos.cuadro`, `rentabilidad.cartera`,
  `cumplimiento.informe`).
- `clave`: huella de los parámetros (año, filtros, periodo); `parametros` los lleva enteros para que la tarea pueda
  recalcular sin la petición.
- `datos`: el resultado tal como lo devuelve la ruta (JSON).
- `tablas`: las tablas que leyó el cálculo (sin las que se escriben sin parar): si alguna se escribe en la empresa
  después de `calculado_en`, el resumen deja de valer (marcas de `app/core/cache_hasta_que_cambie.py`).
- `dia`: el día de la empresa para el que se calculó (las cifras «hasta hoy» cambian al cambiar de día).
- `version`: la del cálculo; al cambiar el código del cálculo se sube y lo guardado deja de valer.
- `calculado_en`: cuándo EMPEZÓ el cálculo (lo que enseña la pantalla); `duracion_ms`, lo que tardó.
- `leido_en`: el último día que una pantalla lo leyó; sin lecturas en `RESUMENES_PRECALCULADOS_SIN_USO_DIAS`, la tarea
  lo borra (salvo los de por defecto).

Sin datos personales propios: ninguna columna de persona. `datos` puede llevar nombres de proyectos, presupuestos y
responsables tal como los enseña la pantalla a quien tiene el permiso (ver docs/INVENTARIO_GRC_BPM.md §7.69).
"""
from sqlalchemy import JSON, Column, Date, DateTime, ForeignKey, Integer, PrimaryKeyConstraint, String

from app.db.base import Base


class ResumenPrecalculado(Base):
    __tablename__ = "resumenes_precalculados"
    __table_args__ = (PrimaryKeyConstraint("organization_id", "tipo", "clave"),)

    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    tipo = Column(String(60), nullable=False)
    clave = Column(String(64), nullable=False)
    parametros = Column(JSON, nullable=False)
    datos = Column(JSON, nullable=False)
    tablas = Column(JSON, nullable=False)
    dia = Column(Date, nullable=False)
    version = Column(Integer, nullable=False)
    calculado_en = Column(DateTime(timezone=True), nullable=False)
    duracion_ms = Column(Integer, nullable=True)
    leido_en = Column(DateTime(timezone=True), nullable=True)
