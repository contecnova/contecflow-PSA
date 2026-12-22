"""Clientes y contactos desde Excel (PENDIENTE 98).

Una fila es un cliente y, si trae nombre de contacto, uno de sus contactos. Varias filas con el mismo cliente
añaden varios contactos (el cliente se da de alta una vez, con la primera). Un cliente es el mismo si coincide
el nombre o el NIF con uno activo de la empresa: no se duplica, pero sus contactos nuevos sí se añaden. Un
contacto ya está si el cliente tiene otro con el mismo correo (o, sin correo, el mismo nombre).

Altas con los servicios de siempre: `client_service.create_client_record` (permisos, estado válido, ficha del
portal) y `client_service.add_contact` (principal único, reflejo en la ficha y su rastro en la auditoría).
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.topes_de_texto import largo_de_columna
from app.models.clients import ClientStatus
from app.services.importacion import referencias as ref
from app.services.importacion.motor import Columna, Fila, auditar_alta, normalizar

TIPO = "clientes"
#: PENDIENTE 99: la misma regla que el alta (`create_client_record`: admin o PM), no `clientes.gestionar`.
CAPACIDAD = "clientes.dirigir"

#: Columna del Excel → campo del cliente.
_CAMPOS_CLIENTE = {"nombre": "name", "nombre_corto": "short_name", "nif": "tax_id", "estado": "status",
                   "correo": "email", "telefono": "phone", "web": "website", "direccion": "address",
                   "ciudad": "city", "pais": "country", "notas": "notes"}
#: Columna del Excel → campo del contacto.
_CAMPOS_CONTACTO = {"contacto_nombre": "full_name", "contacto_correo": "email", "contacto_telefono": "phone",
                    "contacto_cargo": "job_title", "contacto_principal": "is_primary"}


def _l(columna: str) -> int:
    return largo_de_columna(columna)


class Clientes:
    tipo = TIPO
    capacidad = CAPACIDAD
    columnas = (
        Columna("nombre", obligatoria=True, largo=_l("clients.name"), ejemplo="importar.ejemplo.clientes.nombre"),
        Columna("nombre_corto", largo=_l("clients.short_name"), ejemplo="ACME"),
        Columna("nif", largo=_l("clients.tax_id"), ejemplo="B12345678"),
        Columna("estado", tipo="opcion", opciones=tuple(e.value for e in ClientStatus),
                ejemplo="importar.opcion.clientes.estado.active"),
        Columna("correo", tipo="correo", largo=_l("clients.email"), ejemplo="info@acme.example"),
        Columna("telefono", largo=_l("clients.phone"), ejemplo="+34 910 000 000"),
        Columna("web", largo=_l("clients.website"), ejemplo="https://acme.example"),
        Columna("direccion", ejemplo="importar.ejemplo.clientes.direccion"),
        Columna("ciudad", largo=_l("clients.city"), ejemplo="importar.ejemplo.clientes.ciudad"),
        Columna("pais", largo=_l("clients.country"), ejemplo="ES"),
        Columna("notas"),
        Columna("contacto_nombre", largo=_l("client_contacts.full_name"),
                ejemplo="importar.ejemplo.clientes.contacto_nombre"),
        Columna("contacto_correo", tipo="correo", largo=_l("client_contacts.email"), ejemplo="ana@acme.example"),
        Columna("contacto_telefono", largo=_l("client_contacts.phone"), ejemplo="+34 600 000 000"),
        Columna("contacto_cargo", largo=_l("client_contacts.job_title"),
                ejemplo="importar.ejemplo.clientes.contacto_cargo"),
        Columna("contacto_principal", tipo="si_no", ejemplo="importar.si"),
    )

    # ── Vista previa ─────────────────────────────────────────────────────────

    def preparar(self, db: Session, usuario, filas: list[Fila]) -> None:
        indice, _ambiguos = ref.clientes_por_nombre_o_nif(db, ref.valores(filas, "nombre", "nif"))
        vistos = _contactos_existentes(db, {cid for cid, _ in indice.values()})
        nuevos: set[str] = set()
        for fila in filas:
            if fila.errores:
                continue
            _preparar_cliente(fila, indice, nuevos)
            _preparar_contacto(fila, vistos)

    # ── Alta ─────────────────────────────────────────────────────────────────

    def crear(self, db: Session, usuario, fila: Fila, memoria: dict) -> dict[str, int]:
        from app.services.client_service import add_contact, create_client_record
        creados: dict[str, int] = {}
        cid = fila.datos.get("cliente_id") or memoria.get(fila.datos["clave"])
        if "cliente" in fila.acciones:
            datos = {campo: fila.valores[col] for col, campo in _CAMPOS_CLIENTE.items()
                     if fila.valores.get(col) not in (None, "")}
            cliente = create_client_record(datos, usuario, db)
            cid = memoria[fila.datos["clave"]] = cliente["id"]
            auditar_alta(db, usuario, "client", cid, cliente["name"], fila.numero)
            creados["clientes"] = 1
        if "contacto" in fila.acciones:
            add_contact(cid, {campo: fila.valores[col] for col, campo in _CAMPOS_CONTACTO.items()
                              if fila.valores.get(col) not in (None, "")}, db, usuario)
            creados["contactos"] = 1
        return creados

    def finalizar(self, db: Session, usuario, memoria: dict) -> None:
        return None


def _contactos_existentes(db: Session, clientes: set[str]) -> set[tuple[str, str]]:
    """{(cliente, correo o nombre normalizado)} de los contactos activos de esos clientes (una consulta)."""
    if not clientes:
        return set()
    from app.models.clients import ClientContact
    filas = db.query(ClientContact.client_id, ClientContact.email, ClientContact.full_name).filter(
        ClientContact.client_id.in_(sorted(clientes)), ClientContact.is_active.is_(True)).all()
    return {(cid, normalizar(email or nombre)) for cid, email, nombre in filas}


def _preparar_cliente(fila: Fila, indice: dict, nuevos: set[str]) -> None:
    clave = normalizar(fila.valores["nombre"])
    existente = indice.get(clave) or indice.get(normalizar(fila.valores.get("nif")))
    fila.datos["clave"] = clave
    fila.datos["cliente_id"] = existente[0] if existente else None
    if existente is None and clave not in nuevos:
        nuevos.add(clave)
        fila.acciones.append("cliente")


def _preparar_contacto(fila: Fila, vistos: set[tuple[str, str]]) -> None:
    v = fila.valores
    if not any(v.get(c) not in (None, "") for c in _CAMPOS_CONTACTO if c != "contacto_principal"):
        return
    if not v.get("contacto_nombre"):
        fila.error("contacto_nombre", "importar_obligatorio")
        return
    clave = (fila.datos["cliente_id"] or f"nuevo:{fila.datos['clave']}",
             normalizar(v.get("contacto_correo") or v["contacto_nombre"]))
    if clave not in vistos:
        vistos.add(clave)
        fila.acciones.append("contacto")


DEFINICION = Clientes()
