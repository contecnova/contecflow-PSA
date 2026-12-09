"""Interfaz común de los conectores del marketplace (09-12-2026, PENDIENTE 42).

Un proveedor es un módulo de `proveedores/` con:

- `CAMPOS`: lo que pide su pantalla de configuración (`Campo`), los secretos marcados;
- `ENTIDADES`: lo que sabe leer (`persona`, `ausencia`, `cliente`…), en el orden en que se sincroniza;
- `probar(ctx) -> dict`: prueba real de solo lectura (`ok`, `verificado`, y lo que haya comprobado);
- `leer(ctx, entidad) -> Iterable[Registro]`: lo leído, traducido a `Registro` neutro.

El proveedor NO escribe en la base: `sincronizacion` guarda lo leído (espejo `registros_de_conector`)
y concilia con contecflow (personas por correo, clientes por NIF o nombre). Así cada conector se prueba
con un doble de HTTP y la conciliación una vez para todos. Es el mismo reparto que `alm_uso`.

Los errores de la fuente son `ErrorDeConector` (el de `alm_uso`): código estable que la pantalla
traduce (`AUTH_FAILED`, `FORBIDDEN`, `NOT_FOUND`, `RATE_LIMITED`, `TIMEOUT`, `NETWORK`, `BAD_RESPONSE`,
`BAD_CREDENTIALS`, `SERVER_ERROR`, `BAD_REQUEST`, `URL_NOT_ALLOWED`).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Callable, Optional

from app.services.alm_uso.proveedores.base import ErrorDeConector  # noqa: F401 (API del paquete)

#: Entidades que guardan datos de una persona (correo y nombre): RGPD.
ENTIDADES_DE_PERSONA = frozenset({"persona", "ausencia", "candidato", "usuario"})


@dataclass(frozen=True)
class Campo:
    clave: str
    obligatorio: bool = True
    secreto: bool = False
    tipo: str = "texto"            # texto | url | numero | opcion | json
    opciones: tuple = ()
    defecto: Any = None


@dataclass
class Registro:
    entidad: str
    id_externo: str
    codigo: Optional[str] = None
    nombre: Optional[str] = None
    correo: Optional[str] = None
    inicio: Optional[date] = None
    fin: Optional[date] = None
    importe: Optional[float] = None
    moneda: Optional[str] = None
    estado: Optional[str] = None
    #: Cliente: NIF/CIF para conciliar con `clients.tax_id` (si no, por nombre).
    nif: Optional[str] = None
    datos: dict = field(default_factory=dict)


@dataclass
class Contexto:
    config: dict
    http: Any
    #: Guarda en la configuración cifrada de la instalación lo que cambie (tokens renovados).
    guardar: Callable[[dict], None]
    max_paginas: int = 50
    tam_pagina: int = 100
    dias_atras: int = 90
    dias_adelante: int = 180
    max_personas_ausencias: int = 500
    hoy: date = field(default_factory=date.today)
    #: Avisos de la lectura (`TRUNCATED`: cortada por el tope de páginas): la entidad no se da por completa.
    avisos: list = field(default_factory=list)
    #: Lo leído una vez en la misma sincronización (p. ej. el directorio para casar ausencias con correos).
    cache: dict = field(default_factory=dict)

    def obligatorio(self, clave: str) -> str:
        valor = str(self.config.get(clave) or "").strip()
        if not valor:
            raise ErrorDeConector("BAD_CREDENTIALS", f"Falta «{clave}» en la configuración")
        return valor

    def opcional(self, clave: str, defecto: Any = None) -> Any:
        valor = self.config.get(clave)
        return defecto if valor in (None, "") else valor

    def avisar(self, codigo: str, **datos) -> None:
        """Aviso con código y datos (la pantalla lo traduce), nunca una frase: `TRUNCATED` = lectura cortada."""
        self.avisos.append({"codigo": codigo, **datos})

    @property
    def desde(self) -> date:
        return self.hoy - timedelta(days=self.dias_atras)

    @property
    def hasta(self) -> date:
        return self.hoy + timedelta(days=self.dias_adelante)


def fecha(valor) -> Optional[date]:
    """`YYYY-MM-DD…` (o `/Date(ms)/` de OData v2) a fecha; None si no se entiende."""
    if not valor:
        return None
    texto = str(valor)
    if texto.startswith("/Date("):
        from datetime import datetime, timezone
        try:
            ms = int(texto[6:].split(")")[0].split("+")[0].split("-")[0])
            return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).date()
        except ValueError:
            return None
    try:
        return date.fromisoformat(texto[:10])
    except ValueError:
        return None


def numero(valor) -> Optional[float]:
    try:
        return None if valor in (None, "") else float(valor)
    except (TypeError, ValueError):
        return None


def texto(valor, largo: int = 500) -> Optional[str]:
    if valor in (None, ""):
        return None
    return str(valor).strip()[:largo] or None
