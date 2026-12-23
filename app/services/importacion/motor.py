"""Motor común de la importación desde Excel (PENDIENTE 98).

Cada tipo importable es una `Definicion` (columnas + tres pasos); el motor hace lo común:

1. `plantilla`: el .xlsx con las cabeceras en el idioma de quien lo pide, una fila de ejemplo y la hoja de
   valores admitidos.
2. `analizar`: lee el fichero (tope de MB y de filas de `IMPORTAR_MAX_MB` / `IMPORTAR_MAX_FILAS`), reconoce las
   cabeceras en cualquiera de los idiomas de operador (o su clave), convierte y valida cada celda y deja que la
   definición resuelva las referencias **en lote** (una consulta por tipo, nunca por fila) y marque las
   repetidas.
3. `confirmar`: si no hay errores, da de alta las filas nuevas con los servicios de siempre dentro de
   `una_sola_transaccion`: los servicios confirman (`commit`) al final de cada alta; aquí ese `commit` se
   convierte en `flush` y se confirma una sola vez al acabar. Si una fila falla, se deshace TODO y el error
   lleva su número de fila (`params.fila`).

Nada se guarda del fichero: ni en disco ni en la base de datos (RGPD). Cada confirmación deja su trabajo en el
historial de importaciones (`historial.py`, PENDIENTE 99): tipo, filas, altas, errores, quién y cuándo.
"""
from __future__ import annotations

import unicodedata
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Callable, Iterator, Optional, Protocol

from sqlalchemy.orm import Session

from app.core.codigos_de_error import ErrorConCodigo, error
import logging

from app.core.config import settings
from app.core.descargas import Descarga
from app.core.errores import ErrorDeDominio
from app.core.topes_de_texto import TOPE_LARGO, es_correo
from app.services.textos_de_salida import texto
from app.services.importacion import historial
from app.services.analitica.salida.exportar import HojaDeLibro, libro_xlsx
from app.services.importacion.lector import leer_xlsx_numerado
from pydantic import ValidationError

MIME_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
#: Idiomas de operador: las cabeceras y las opciones se reconocen en cualquiera de ellos.
IDIOMAS_DE_CABECERA = ("es", "en", "zh")
#: Columnas de más que se leen por si el fichero trae otras (se ignoran).
_COLUMNAS_DE_MAS = 20
_FORMATOS_DE_FECHA = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d")
_SI = {"si", "s", "yes", "y", "true", "1", "x", "是"}
_NO = {"no", "n", "false", "0", "否", ""}


# ── Piezas ───────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Columna:
    """Una columna de la plantilla.

    `tipo`: texto | correo | fecha | numero | si_no | opcion. `opciones`: los códigos admitidos (la plantilla y la
    pantalla muestran su rótulo, `importar.opcion.<tipo>.<clave>.<código>`). `ejemplo`: el valor de la fila de
    ejemplo; si empieza por `importar.` es una clave de texto (se traduce).
    """
    clave: str
    obligatoria: bool = False
    tipo: str = "texto"
    opciones: tuple[str, ...] = ()
    largo: int = TOPE_LARGO
    ejemplo: Any = None


@dataclass
class Fila:
    """Una fila del fichero: lo leído, lo convertido, sus errores y lo que daría de alta."""
    numero: int
    vistos: dict[str, str] = field(default_factory=dict)
    valores: dict[str, Any] = field(default_factory=dict)
    errores: list[dict] = field(default_factory=list)
    acciones: list[str] = field(default_factory=list)
    datos: dict[str, Any] = field(default_factory=dict)

    def error(self, columna: Optional[str], code: str, **params: Any) -> None:
        self.errores.append({"columna": columna, "code": code, "params": params})

    @property
    def estado(self) -> str:
        if self.errores:
            return "error"
        return "nueva" if self.acciones else "repetida"


class Definicion(Protocol):
    """Lo que tiene que dar cada tipo importable."""
    tipo: str
    columnas: tuple[Columna, ...]

    def preparar(self, db: Session, usuario, filas: list[Fila]) -> None:
        """Resuelve referencias en lote, marca repetidas y errores y deja en `acciones` lo que se daría de alta."""

    def crear(self, db: Session, usuario, fila: Fila, memoria: dict) -> dict[str, int]:
        """Da de alta lo de la fila con los servicios de siempre; devuelve cuántos de cada cosa."""

    def finalizar(self, db: Session, usuario, memoria: dict) -> None:
        """Lo que solo se puede hacer con todas las filas dadas de alta (p. ej. responsables entre ellas)."""


# ── Textos ───────────────────────────────────────────────────────────────────

def normalizar(valor: Any) -> str:
    """Para comparar cabeceras, opciones y nombres: sin tildes, sin mayúsculas, sin `*` ni espacios de más."""
    s = unicodedata.normalize("NFKD", str(valor if valor is not None else ""))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(s.replace("*", " ").lower().split())


def titulo(definicion: Definicion, col: Columna, idioma: Optional[str] = None) -> str:
    return texto(f"importar.col.{definicion.tipo}.{col.clave}", idioma)


def rotulo_de_opcion(definicion: Definicion, col: Columna, codigo: str, idioma: Optional[str] = None) -> str:
    return texto(f"importar.opcion.{definicion.tipo}.{col.clave}.{codigo}", idioma)


def _alias_de_columnas(definicion: Definicion) -> dict[str, str]:
    alias: dict[str, str] = {}
    for col in definicion.columnas:
        alias[normalizar(col.clave)] = col.clave
        for idioma in IDIOMAS_DE_CABECERA:
            alias.setdefault(normalizar(titulo(definicion, col, idioma)), col.clave)
    return alias


def _alias_de_opciones(definicion: Definicion, col: Columna) -> dict[str, str]:
    alias: dict[str, str] = {}
    for codigo in col.opciones:
        alias[normalizar(codigo)] = codigo
        for idioma in IDIOMAS_DE_CABECERA:
            alias.setdefault(normalizar(rotulo_de_opcion(definicion, col, codigo, idioma)), codigo)
    return alias


# ── Plantilla ────────────────────────────────────────────────────────────────

def _ejemplo(valor: Any) -> Any:
    return texto(valor) if isinstance(valor, str) and valor.startswith("importar.") else valor


def _cabecera(definicion: Definicion) -> list[str]:
    return [titulo(definicion, c) + (" *" if c.obligatoria else "") for c in definicion.columnas]


def _valores_admitidos(definicion: Definicion) -> list[list[str]]:
    filas = [[titulo(definicion, c), ", ".join(rotulo_de_opcion(definicion, c, o) for o in c.opciones)]
             for c in definicion.columnas if c.opciones]
    filas += [[titulo(definicion, c), texto(f"importar.formato.{c.tipo}")]
              for c in definicion.columnas if c.tipo in ("fecha", "si_no", "correo", "numero")]
    return filas


def plantilla(definicion: Definicion) -> Descarga:
    """La plantilla .xlsx: hoja de datos (cabecera y una fila de ejemplo) y hoja de valores admitidos."""
    ejemplo = [_ejemplo(c.ejemplo) for c in definicion.columnas]
    hojas = [
        HojaDeLibro(texto(f"importar.hoja.{definicion.tipo}"), _cabecera(definicion), [ejemplo]),
        HojaDeLibro(texto("importar.hoja.valores"),
                    [texto("importar.valores.columna"), texto("importar.valores.admitidos")],
                    _valores_admitidos(definicion)),
    ]
    nombre = texto(f"importar.fichero.{definicion.tipo}")
    return Descarga(contenido=libro_xlsx(hojas), media_type=MIME_XLSX,
                    cabeceras={"Content-Disposition": f'attachment; filename="{nombre}.xlsx"'})


# ── Conversión de celdas ─────────────────────────────────────────────────────

def _texto_de_celda(crudo: Any) -> str:
    if isinstance(crudo, float) and crudo.is_integer():
        return str(int(crudo))   # 600123123.0 → «600123123» (teléfonos, códigos)
    if isinstance(crudo, (datetime, date)):
        return crudo.date().isoformat() if isinstance(crudo, datetime) else crudo.isoformat()
    return str(crudo).strip()


def _a_texto(col: Columna, crudo: Any, _alias) -> Any:
    valor = _texto_de_celda(crudo)
    if len(valor) > col.largo:
        raise ErrorConCodigo("importar_demasiado_largo", max=col.largo)
    return valor


def _a_correo(col: Columna, crudo: Any, alias) -> Any:
    valor = _a_texto(col, crudo, alias).lower()
    if not es_correo(valor):
        raise ErrorConCodigo("importar_correo_no_valido", valor=valor)
    return valor


def _a_fecha(_col: Columna, crudo: Any, _alias) -> Any:
    if isinstance(crudo, datetime):
        return crudo.date()
    if isinstance(crudo, date):
        return crudo
    valor = _texto_de_celda(crudo)
    for formato in _FORMATOS_DE_FECHA:
        try:
            return datetime.strptime(valor, formato).date()
        except ValueError:
            continue
    raise ErrorConCodigo("importar_fecha_no_valida", valor=valor)


def _a_numero(_col: Columna, crudo: Any, _alias) -> Any:
    if isinstance(crudo, (int, float)) and not isinstance(crudo, bool):
        return float(crudo)
    valor = _texto_de_celda(crudo)
    try:
        return float(valor.replace(" ", "").replace(",", "."))
    except ValueError:
        raise ErrorConCodigo("importar_numero_no_valido", valor=valor) from None


def _a_si_no(_col: Columna, crudo: Any, _alias) -> Any:
    if isinstance(crudo, bool):
        return crudo
    valor = normalizar(_texto_de_celda(crudo))
    if valor in _SI:
        return True
    if valor in _NO:
        return False
    raise ErrorConCodigo("importar_valor_no_permitido", valor=valor, validos=f"{texto('importar.si')}, "
                                                                          f"{texto('importar.no')}")


def _a_opcion(_col: Columna, crudo: Any, opciones) -> Any:
    alias, validos = opciones
    valor = _texto_de_celda(crudo)
    codigo = alias.get(normalizar(valor))
    if codigo is None:
        raise ErrorConCodigo("importar_valor_no_permitido", valor=valor, validos=validos)
    return codigo


_CONVERTIR: dict[str, Callable[[Columna, Any, Any], Any]] = {
    "texto": _a_texto, "correo": _a_correo, "fecha": _a_fecha, "numero": _a_numero,
    "si_no": _a_si_no, "opcion": _a_opcion,
}


def _vacio(crudo: Any) -> bool:
    return crudo is None or (isinstance(crudo, str) and not crudo.strip())


def _leer_celda(fila: Fila, col: Columna, crudo: Any, opciones) -> None:
    if _vacio(crudo):
        if col.obligatoria:
            fila.error(col.clave, "importar_obligatorio")
        return
    fila.vistos[col.clave] = _texto_de_celda(crudo)
    try:
        fila.valores[col.clave] = _CONVERTIR[col.tipo](col, crudo, opciones)
    except ErrorConCodigo as e:
        fila.error(col.clave, e.codigo, **(e.params or {}))


# ── Lectura del fichero ──────────────────────────────────────────────────────

def _exigir_fichero(contenido: bytes, nombre: str) -> None:
    if len(contenido or b"") > settings.IMPORTAR_MAX_MB * 1024 * 1024:
        raise error(413, "fichero_supera_mb", max=settings.IMPORTAR_MAX_MB)
    if not contenido:
        raise error(422, "fichero_vacio")
    if not (nombre or "").lower().endswith(".xlsx"):
        raise error(422, "formato_no_soportado", formato=(nombre or "").rsplit(".", 1)[-1], opciones="xlsx")


def _indices(definicion: Definicion, cabecera: list[Any]) -> dict[str, int]:
    alias = _alias_de_columnas(definicion)
    indices: dict[str, int] = {}
    for i, celda in enumerate(cabecera):
        clave = alias.get(normalizar(celda))
        if clave and clave not in indices:
            indices[clave] = i
    faltan = [titulo(definicion, c) for c in definicion.columnas if c.obligatoria and c.clave not in indices]
    if faltan:
        raise error(422, "importar_faltan_columnas", columnas=", ".join(faltan))
    return indices


def _filas_del_fichero(definicion: Definicion, contenido: bytes) -> list[Fila]:
    maximo = settings.IMPORTAR_MAX_FILAS
    crudas = leer_xlsx_numerado(contenido, maximo + 2, len(definicion.columnas) + _COLUMNAS_DE_MAS, saltar_vacias=True)
    if not crudas:
        raise error(422, "fichero_vacio")
    if len(crudas) > maximo + 1:
        raise error(422, "importacion_demasiadas_filas", max=maximo)
    indices = _indices(definicion, crudas[0][1])
    opciones = {c.clave: (_alias_de_opciones(definicion, c),
                          ", ".join(rotulo_de_opcion(definicion, c, o) for o in c.opciones))
                for c in definicion.columnas if c.opciones}
    filas = []
    for n, cruda in crudas[1:]:
        fila = Fila(numero=n)
        for col in definicion.columnas:
            i = indices.get(col.clave)
            crudo = cruda[i] if i is not None and i < len(cruda) else None
            _leer_celda(fila, col, crudo, opciones.get(col.clave))
        filas.append(fila)
    if not filas:
        raise error(422, "fichero_vacio")
    return filas


def analizar(db: Session, usuario, definicion: Definicion, contenido: bytes, nombre: str) -> list[Fila]:
    """Lee y valida el fichero; no guarda nada."""
    _exigir_fichero(contenido, nombre)
    filas = _filas_del_fichero(definicion, contenido)
    definicion.preparar(db, usuario, filas)
    return filas


def vista_previa(db: Session, usuario, definicion: Definicion, contenido: bytes, nombre: str) -> dict:
    filas = analizar(db, usuario, definicion, contenido, nombre)
    return {
        "tipo": definicion.tipo,
        "columnas": [{"clave": c.clave, "titulo": titulo(definicion, c), "obligatoria": c.obligatoria}
                     for c in definicion.columnas],
        "filas": [{"fila": f.numero, "estado": f.estado, "valores": f.vistos, "errores": f.errores,
                   "acciones": f.acciones} for f in filas],
        "totales": _totales(filas),
        "max_filas": settings.IMPORTAR_MAX_FILAS,
    }


def _totales(filas: list[Fila]) -> dict[str, int]:
    estados = [f.estado for f in filas]
    return {"nuevas": estados.count("nueva"), "repetidas": estados.count("repetida"),
            "con_errores": estados.count("error")}


# ── Confirmar: todo o nada ───────────────────────────────────────────────────

@contextmanager
def una_sola_transaccion(db: Session) -> Iterator[None]:
    """Los `commit` de los servicios pasan a `flush`; se confirma una vez al final o se deshace todo."""
    previo = vars(db).get("commit")
    db.commit = db.flush  # type: ignore[method-assign]
    # Punto de guardado exterior: con SQLite (pysqlite no abre BEGIN antes de un SAVEPOINT), soltar el punto de
    # guardado de un servicio (el reintento del código de proyecto) confirmaba todo lo anterior y rompía el «todo
    # o nada». Con el exterior, los de los servicios quedan dentro. En PostgreSQL no cambia nada.
    externo = db.begin_nested()
    try:
        yield
    except BaseException:
        _devolver_commit(db, previo)
        if externo.is_active:
            externo.rollback()
        db.rollback()
        raise
    _devolver_commit(db, previo)
    externo.commit()
    db.commit()


def _devolver_commit(db: Session, previo) -> None:
    if previo is None:
        vars(db).pop("commit", None)
    else:
        db.commit = previo  # type: ignore[method-assign]


def _con_fila(e: Exception, numero: int) -> ErrorDeDominio:
    """El error de un servicio con el número de fila; sin código, `importar_fila_fallida` con el motivo."""
    codigo = getattr(e, "code", None) or getattr(e, "codigo", None)
    params = dict(getattr(e, "params", None) or {})
    detalle = getattr(e, "detail", None) or str(e)
    if not codigo:
        codigo, params = "importar_fila_fallida", {"motivo": str(detalle)[:300]}
    estado = getattr(e, "status_code", 422)
    return ErrorDeDominio(estado, detalle, getattr(e, "headers", None), code=codigo,
                          params={**params, "fila": numero})


@contextmanager
def en_la_fila(numero: int) -> Iterator[None]:
    """Cualquier fallo de un alta sale con su fila (`params.fila`), para decir cuál fue."""
    try:
        yield
    except ValidationError as e:
        primero = (e.errors() or [{}])[0]
        raise error(422, "importar_fila_fallida", fila=numero,
                    motivo=f"{'.'.join(str(p) for p in primero.get('loc', ()))}: {primero.get('msg', '')}") from e
    except (ErrorDeDominio, ErrorConCodigo) as e:
        raise _con_fila(e, numero) from e
    except Exception as e:  # un fallo no previsto: se dice la fila y se deshace todo (el detalle, al log
        logging.getLogger(__name__).exception("importación: fallo no previsto en la fila %s", numero)
        raise error(422, "importar_fila_fallida", fila=numero, motivo=texto("importar.fallo_interno")) from e


def _sumar(total: dict[str, int], parte: dict[str, int]) -> None:
    for clave, n in parte.items():
        total[clave] = total.get(clave, 0) + n


def confirmar(db: Session, usuario, definicion: Definicion, contenido: bytes, nombre: str) -> dict:
    """Da de alta las filas nuevas en una transacción. Con alguna fila con errores no se importa nada.

    PENDIENTE 99: cada importación confirmada (o que no entra) deja su trabajo en el historial (`historial.py`)."""
    filas = analizar(db, usuario, definicion, contenido, nombre)
    totales = _totales(filas)
    try:
        creados = _dar_de_alta(db, usuario, definicion, filas, totales)
    except ErrorDeDominio as e:
        historial.fallida(db, usuario, definicion, filas, totales, e)
        raise
    return {"tipo": definicion.tipo, "creados": creados, "totales": totales}


def _dar_de_alta(db: Session, usuario, definicion: Definicion, filas: list[Fila], totales: dict) -> dict[str, int]:
    if totales["con_errores"]:
        raise error(422, "importar_hay_errores", n=totales["con_errores"])
    nuevas = [f for f in filas if f.acciones]
    if not nuevas:
        raise error(422, "importar_nada_que_importar")
    creados: dict[str, int] = {}
    memoria: dict = {}
    with una_sola_transaccion(db):
        for fila in nuevas:
            with en_la_fila(fila.numero):
                _sumar(creados, definicion.crear(db, usuario, fila, memoria))
        definicion.finalizar(db, usuario, memoria)
        _auditar(db, usuario, definicion, totales, creados)
        historial.hecha(db, usuario, definicion, totales, creados)
    return creados


def _auditar(db: Session, usuario, definicion: Definicion, totales: dict, creados: dict) -> None:
    """Un rastro de la importación entera (cada alta deja además el suyo). Sin el fichero ni su nombre (RGPD)."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    audit_log(db, usuario, "IMPORT", "importacion", None, definicion.tipo,
              new_values={"creados": creados, **totales}, metadata={"origen": "excel"})


def auditar_alta(db: Session, usuario, recurso: str, recurso_id: str, nombre: str, fila: int) -> None:
    """El rastro de un alta que su servicio no deja (cliente, persona, proyecto, tarea)."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    audit_log(db, usuario, "CREATE", recurso, recurso_id, nombre, metadata={"origen": "importacion", "fila": fila})


# ── Ayudas para las definiciones ─────────────────────────────────────────────

def primeras(filas: list[Fila], clave: str) -> set[str]:
    """Los valores (normalizados) de una columna en las filas sin errores."""
    return {normalizar(f.valores[clave]) for f in filas if f.valores.get(clave) not in (None, "")}


def resolver(fila: Fila, columna: str, indice: dict[str, Any], *, ambiguos: frozenset = frozenset()) -> Any:
    """El valor de la columna buscado en `indice` (normalizado); error en la fila si no está o es ambiguo."""
    valor = fila.valores.get(columna)
    if valor in (None, ""):
        return None
    clave = normalizar(valor)
    if clave in ambiguos:
        fila.error(columna, "importar_ambiguo", valor=valor)
        return None
    encontrado = indice.get(clave)
    if encontrado is None:
        fila.error(columna, "importar_no_encontrado", valor=valor)
    return encontrado


def fechas_en_orden(fila: Fila, inicio: str, fin: str) -> None:
    a, b = fila.valores.get(inicio), fila.valores.get(fin)
    if a and b and b < a:
        fila.error(fin, "fecha_fin_anterior_a_inicio")


def aplicar_regla(fila: Fila, columna: str, regla: Callable[..., Any], *args: Any) -> None:
    """Aplica en la vista previa una regla del servicio de alta (PENDIENTE 99); su error, con el mismo código y
    parámetros que daría el alta, queda en la columna de la fila."""
    try:
        regla(*args)
    except ErrorDeDominio as e:
        fila.error(columna, e.code or "importar_fila_fallida", **(e.params or {}))
