"""Contecflow para FDE (forward deployed engineers) — PENDIENTE 75 (13-12-2026, migración 313), docs/FDE.md.

El eje de la **cuenta desplegada**: qué FDE lleva cada cliente, dónde está desplegado el producto y cómo, qué valor
se ha comprometido y medido, qué se devuelve al producto desde el campo, qué piezas se reutilizan entre clientes, cómo
van las fuentes de datos del cliente y dónde está cada FDE. Lo que ya existía se reutiliza (peticiones del portal,
despliegues de Git, salud del cliente, gastos, calendario, competencias, formación, evaluaciones):

- **Sin tablas de historial**: los cambios de versión de un despliegue, las fases de una incorporación y la foto
  mensual de la salud van a la cadena de auditoría (`audit_logs`), y los despliegues enlazados a un repositorio leen
  su historial de `git_deployments`.
- **Sin datos personales nuevos del cliente**: el «responsable del cliente» es un contacto del cliente
  (`client_contacts`), que ya tiene su retención, su bloqueo legal y su copia RGPD.
- **Sin secretos**: las credenciales de un despliegue son solo una referencia al gestor de accesos privilegiados
  (`credenciales_ref`), nunca el secreto.
- La salud de la cuenta es un cálculo (`app/services/fde/salud.py`), no una tabla.
"""
from __future__ import annotations

import uuid

from sqlalchemy import (JSON, Boolean, Column, Date, DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint,
                        func)

from app.db.base import Base
from app.models.fichas import Ficha
from app.models.money import Money

#: Valores de indicador (no dinero): 4 decimales.
Indicador = Numeric(18, 4, asdecimal=False)

PAPELES = ("lider", "fde", "apoyo")
ENTORNOS = ("dev", "pre", "pro", "otro")
ALOJAMIENTOS = ("nube_propia", "nube_cliente", "local")
ESTADOS_DE_DESPLIEGUE = ("activo", "degradado", "caido", "retirado")
ESTADOS_DE_RESULTADO = ("propuesto", "en_curso", "conseguido", "no_conseguido", "cancelado")
FUENTES_DE_MEDICION = ("manual", "bi", "integracion")
ESTADOS_DE_NECESIDAD = ("abierta", "aceptada", "descartada", "entregada")
URGENCIAS = ("baja", "media", "alta", "critica")
TIPOS_DE_ACTIVO = ("conector", "script", "transformacion", "plantilla_despliegue", "prompt", "cuadro_bi", "otro")
ESTADOS_DE_ACTIVO = ("borrador", "validado", "obsoleto")
FASES_DE_INCORPORACION = ("acceso_pedido", "acceso_concedido", "conectada", "calidad_revisada", "mapeo_hecho",
                          "validada_por")
RESULTADOS_DE_CALIDAD = ("ok", "con_reservas", "ko")
MODALIDADES = ("in_situ", "remoto")


def _id():
    return Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))


def _org():
    return Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)


def _cliente(obligatorio: bool = True):
    return Column(String(36), ForeignKey("clients.id", ondelete="CASCADE"), nullable=not obligatorio, index=True)


class AsignacionFde(Base):
    """Qué FDE lleva qué cliente, con qué papel y desde/hasta cuándo (`hasta` nulo = vigente)."""
    __tablename__ = "fde_asignaciones"
    __table_args__ = (UniqueConstraint("organization_id", "user_id", "client_id", "desde", name="uq_fde_asignaciones"),)

    id = _id()
    organization_id = _org()
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    client_id = _cliente()
    papel = Column(String(10), nullable=False, default="fde")
    desde = Column(Date, nullable=False)
    hasta = Column(Date, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class ClienteDespliegue(Base):
    """Un despliegue del producto en un cliente (un entorno). El documento de arquitectura es un documento del gestor
    enlazado a esta ficha; el runbook, markdown aquí o un artículo de la base de conocimiento."""
    __tablename__ = "cliente_despliegues"
    __ficha__ = Ficha("fde_despliegue", "fde.trabajo", ruta="/fde?pestana=despliegues&despliegue={id}", codigo="codigo", nombre="nombre")
    __table_args__ = (UniqueConstraint("organization_id", "codigo", name="uq_cliente_despliegues_codigo"),)

    id = _id()
    organization_id = _org()
    client_id = _cliente()
    codigo = Column(String(30), nullable=False)
    nombre = Column(String(255), nullable=False)
    entorno = Column(String(10), nullable=False, default="pro")
    alojamiento = Column(String(20), nullable=False, default="nube_propia")
    region = Column(String(60), nullable=True)
    version = Column(String(60), nullable=True)
    url = Column(String(500), nullable=True)                 # URL pública, sin secretos
    estado = Column(String(12), nullable=False, default="activo", index=True)
    responsable_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    configuracion = Column(JSON, nullable=True)              # ajustes NO secretos
    credenciales_ref = Column(String(200), nullable=True)    # referencia al gestor de accesos (PAM), nunca el secreto
    repositorio = Column(String(256), nullable=True)         # «org/repo»: enlaza el historial de `git_deployments`
    entorno_git = Column(String(128), nullable=True)         # `git_deployments.environment` (por defecto, el entorno)
    integraciones = Column(JSON, nullable=True)              # ids de `integration_instances` (hub), no se duplican
    runbook = Column(Text, nullable=True)                    # markdown
    runbook_kb_id = Column(String(36), ForeignKey("sd_kb_articles.id", ondelete="SET NULL"), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class ValorResultado(Base):
    """Resultado de negocio comprometido con el cliente (indicador, partida, objetivo, fecha). La evidencia es un
    documento enlazado a esta ficha; el responsable del cliente, un contacto del cliente."""
    __tablename__ = "valor_resultados"
    __ficha__ = Ficha("fde_valor", "fde.trabajo", ruta="/fde?pestana=valor", codigo="codigo", nombre="indicador")
    __table_args__ = (UniqueConstraint("organization_id", "codigo", name="uq_valor_resultados_codigo"),)

    id = _id()
    organization_id = _org()
    codigo = Column(String(30), nullable=False)
    client_id = _cliente()
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    indicador = Column(String(255), nullable=False)
    unidad = Column(String(30), nullable=True)
    valor_partida = Column(Indicador, nullable=False)
    objetivo = Column(Indicador, nullable=False)
    fecha_comprometida = Column(Date, nullable=True)
    estado = Column(String(15), nullable=False, default="en_curso", index=True)
    responsable_contacto_id = Column(String(36), ForeignKey("client_contacts.id", ondelete="SET NULL"), nullable=True,
                                     index=True)
    ahorro_anual = Column(Money, nullable=True)              # ahorro estimado al año si se consigue (ROI)
    publicado_en_portal = Column(Boolean, nullable=False, default=False)
    created_by_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class ValorMedicion(Base):
    """Una medición del indicador de un resultado (`fuente`: manual, BI o integración)."""
    __tablename__ = "valor_mediciones"

    id = _id()
    organization_id = _org()
    resultado_id = Column(String(36), ForeignKey("valor_resultados.id", ondelete="CASCADE"), nullable=False, index=True)
    fecha = Column(Date, nullable=False)
    valor = Column(Indicador, nullable=False)
    fuente = Column(String(12), nullable=False, default="manual")
    nota = Column(String(500), nullable=True)
    registrada_por_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class NecesidadDeProducto(Base):
    """Peticiones equivalentes de varios clientes agrupadas en una necesidad, con su peso calculado; al aceptarla se
    enlaza a la épica que la construye."""
    __tablename__ = "necesidades_de_producto"
    __ficha__ = Ficha("fde_necesidad", "fde.trabajo", ruta="/fde?pestana=campo", codigo="codigo", nombre="titulo")
    __table_args__ = (UniqueConstraint("organization_id", "codigo", name="uq_necesidades_de_producto_codigo"),)

    id = _id()
    organization_id = _org()
    codigo = Column(String(30), nullable=False)
    titulo = Column(String(255), nullable=False)
    descripcion = Column(Text, nullable=True)
    estado = Column(String(12), nullable=False, default="abierta", index=True)
    urgencia = Column(String(10), nullable=False, default="media")
    epic_id = Column(String(36), ForeignKey("epics.id", ondelete="SET NULL"), nullable=True, index=True)
    created_by_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class NecesidadPeticion(Base):
    """N:M necesidad ↔ petición (`feature_requests`)."""
    __tablename__ = "necesidad_peticiones"
    __table_args__ = (UniqueConstraint("necesidad_id", "feature_request_id", name="uq_necesidad_peticiones"),)

    id = _id()
    organization_id = _org()
    necesidad_id = Column(String(36), ForeignKey("necesidades_de_producto.id", ondelete="CASCADE"), nullable=False,
                          index=True)
    feature_request_id = Column(String(36), ForeignKey("feature_requests.id", ondelete="CASCADE"), nullable=False,
                                index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class ActivoReutilizable(Base):
    """Pieza reutilizable entre clientes (conector, script, plantilla de despliegue, prompt, cuadro de BI…)."""
    __tablename__ = "activos_reutilizables"
    __ficha__ = Ficha("fde_activo", "fde.trabajo", ruta="/fde?pestana=activos", codigo="codigo", nombre="nombre")
    __table_args__ = (UniqueConstraint("organization_id", "codigo", name="uq_activos_reutilizables_codigo"),)

    id = _id()
    organization_id = _org()
    codigo = Column(String(30), nullable=False)
    nombre = Column(String(255), nullable=False)
    tipo = Column(String(25), nullable=False, default="otro")
    descripcion = Column(Text, nullable=True)
    repositorio = Column(String(500), nullable=True)         # repositorio o ruta
    version = Column(String(60), nullable=True)
    autor_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    estado = Column(String(10), nullable=False, default="borrador", index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class ActivoUso(Base):
    """Uso de un activo en un cliente (y, si se sabe, en un despliegue), con la versión usada."""
    __tablename__ = "activo_usos"
    __table_args__ = (UniqueConstraint("activo_id", "client_id", "despliegue_id", name="uq_activo_usos"),)

    id = _id()
    organization_id = _org()
    activo_id = Column(String(36), ForeignKey("activos_reutilizables.id", ondelete="CASCADE"), nullable=False,
                       index=True)
    client_id = _cliente()
    despliegue_id = Column(String(36), ForeignKey("cliente_despliegues.id", ondelete="SET NULL"), nullable=True,
                           index=True)
    version_usada = Column(String(60), nullable=True)
    desde = Column(Date, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class IncorporacionFuente(Base):
    """Una fuente de datos del cliente en incorporación. `fases`: {fase: {fecha, por, resultado?, notas?, contacto?}}
    (la fase `validada_por` la firma un contacto del cliente). El historial de cada fase va a la cadena."""
    __tablename__ = "incorporacion_fuentes"
    __ficha__ = Ficha("fde_incorporacion", "fde.trabajo", ruta="/fde?pestana=datos", codigo="codigo", nombre="nombre")
    __table_args__ = (UniqueConstraint("organization_id", "codigo", name="uq_incorporacion_fuentes_codigo"),)

    id = _id()
    organization_id = _org()
    codigo = Column(String(30), nullable=False)
    client_id = _cliente()
    despliegue_id = Column(String(36), ForeignKey("cliente_despliegues.id", ondelete="SET NULL"), nullable=True,
                           index=True)
    nombre = Column(String(255), nullable=False)             # fuente o sistema («SAP FI», «CRM»…)
    responsable_contacto_id = Column(String(36), ForeignKey("client_contacts.id", ondelete="SET NULL"), nullable=True,
                                     index=True)
    fases = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class EstanciaEnCliente(Base):
    """Dónde está un FDE: estancia en un cliente (in situ o en remoto). Los gastos del viaje se enlazan por
    `expenses.trip` = código de la estancia."""
    __tablename__ = "estancias_en_cliente"
    __table_args__ = (UniqueConstraint("organization_id", "codigo", name="uq_estancias_en_cliente_codigo"),)

    id = _id()
    organization_id = _org()
    codigo = Column(String(30), nullable=False)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    client_id = _cliente()
    desde = Column(Date, nullable=False, index=True)
    hasta = Column(Date, nullable=False)
    modalidad = Column(String(10), nullable=False, default="in_situ")
    ubicacion = Column(String(255), nullable=True)
    notas = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
