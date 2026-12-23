"""PENDIENTE 121 (22-12-2026): antivirus en todas las subidas.

1. Vigilante AST: toda ruta de la API con un parámetro `UploadFile` llega (siguiendo sus llamadas dentro de
   `app/`) al antivirus: `app.core.antivirus.exigir_fichero_limpio`/`escanear`, `scan_with_av` o el `escanear`
   del chat. `validate_upload`, `read_and_validate_upload[_sync]` y `validate_audio_upload` cuentan porque lo
   llaman, salvo cuando se les pasa `antivirus=False` (entonces esa llamada no cuenta: quien la hace tiene que
   escanear por su cuenta).
   Las llamadas se resuelven por los `import` del módulo (siguiendo reexportaciones); las que no se pueden
   resolver (métodos de objetos) no se siguen, así que un camino solo cuenta si es real. Si una ruta legítima
   no se puede seguir por AST, va a `EXCEPCIONES` con su motivo.
2. Unitario del escáner con un doble de clamd (sin red): limpio, infectado, sin respuesta con `rechazar` y
   con `aceptar`, respuesta inesperada, desactivado y la firma EICAR.
"""
from __future__ import annotations

import ast
from collections import deque
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
APP = RAIZ / "app"

#: Funciones que escanean de verdad (módulo, nombre).
ESCANERES = {
    ("app.core.antivirus", "exigir_fichero_limpio"),
    ("app.core.antivirus", "escanear"),
    ("app.services.collaboration._storage", "scan_with_av"),
    ("app.services.collaboration.files", "escanear"),
}
#: El validador común: escanea salvo con `antivirus=False`.
VALIDADORES = {"validate_upload", "read_and_validate_upload", "read_and_validate_upload_sync", "validate_audio_upload"}

#: Rutas con `UploadFile` que no pasan por el antivirus, con su motivo («módulo:función» → motivo).
EXCEPCIONES: dict[str, str] = {}

PROFUNDIDAD = 8


def _modulo(ruta: Path) -> str:
    return ".".join(ruta.relative_to(RAIZ).with_suffix("").parts).removesuffix(".__init__")


class _Indice:
    def __init__(self) -> None:
        self.funciones: dict[tuple[str, str], list[ast.AST]] = {}
        self.importes: dict[str, dict[str, str]] = {}     # módulo → alias → destino con puntos
        self.arboles: dict[str, ast.Module] = {}
        for ruta in APP.rglob("*.py"):
            mod = _modulo(ruta)
            arbol = ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))
            self.arboles[mod] = arbol
            imp: dict[str, str] = {}
            for n in ast.walk(arbol):
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    self.funciones.setdefault((mod, n.name), []).append(n)
                elif isinstance(n, ast.ImportFrom) and n.module:
                    base = n.module if n.level == 0 else self._relativo(mod, ruta, n)
                    for a in n.names:
                        imp[a.asname or a.name] = f"{base}.{a.name}"
                elif isinstance(n, ast.Import):
                    for a in n.names:
                        imp[a.asname or a.name.split(".")[0]] = a.name if a.asname else a.name.split(".")[0]
            # Alias de módulo: `_validate_upload = doc_svc.validate_upload`.
            for n in arbol.body:
                if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
                    v = n.value
                    if isinstance(v, ast.Attribute) and isinstance(v.value, ast.Name) and v.value.id in imp:
                        imp[n.targets[0].id] = f"{imp[v.value.id]}.{v.attr}"
            self.importes[mod] = imp

    @staticmethod
    def _relativo(mod: str, ruta: Path, n: ast.ImportFrom) -> str:
        partes = mod.split(".")
        if ruta.name != "__init__.py":
            partes = partes[:-1]
        partes = partes[: len(partes) - (n.level - 1)] if n.level > 1 else partes
        return ".".join(partes + ([n.module] if n.module else []))

    def resolver(self, completo: str, saltos: int = 0) -> list[tuple[str, str]]:
        """`paquete.modulo.funcion` → la definición, siguiendo reexportaciones (`from x import f` en otro módulo)."""
        m, _, fn = completo.rpartition(".")
        if (m, fn) in self.funciones:
            return [(m, fn)]
        reexportado = self.importes.get(m, {}).get(fn)
        if reexportado and saltos < 4:
            return self.resolver(reexportado, saltos + 1)
        return []

    def destino(self, mod: str, f: ast.AST) -> list[tuple[str, str]]:
        """Función a la que se refiere `f` (un nombre o `modulo.nombre`), por los import del módulo (sin adivinar
        por nombre). Cuenta tanto llamarla como pasarla (`run_db(servicio.subir, ...)`)."""
        imp = self.importes.get(mod, {})
        if isinstance(f, ast.Name):
            if f.id in imp:
                return self.resolver(imp[f.id])
            return [(mod, f.id)] if (mod, f.id) in self.funciones else []
        if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name):
            receptor = f.value.id
            if receptor in imp:
                return self.resolver(f"{imp[receptor]}.{f.attr}")
            if receptor in ("self", "cls") and (mod, f.attr) in self.funciones:
                return [(mod, f.attr)]
        return []


_INDICE: _Indice | None = None


def _indice() -> _Indice:
    global _INDICE
    if _INDICE is None:
        _INDICE = _Indice()
    return _INDICE


def _sin_antivirus(llamada: ast.Call) -> bool:
    return any(k.arg == "antivirus" and isinstance(k.value, ast.Constant) and k.value.value is False
               for k in llamada.keywords)


def _nombre_llamado(llamada: ast.Call) -> str:
    f = llamada.func
    return f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""


def llega_al_antivirus(mod: str, funcion: ast.AST) -> bool:
    """¿Alguna cadena de llamadas (o de funciones pasadas como argumento) desde `funcion` llega a un escáner?"""
    ind = _indice()
    vistos: set[tuple[str, int]] = set()
    cola = deque([(mod, funcion, 0)])
    while cola:
        m, nodo, prof = cola.popleft()
        if (m, id(nodo)) in vistos or prof > PROFUNDIDAD:
            continue
        vistos.add((m, id(nodo)))
        sin_av = {id(c.func) for c in ast.walk(nodo)
                  if isinstance(c, ast.Call) and _nombre_llamado(c) in VALIDADORES and _sin_antivirus(c)}
        for ref in (n for n in ast.walk(nodo) if isinstance(n, (ast.Name, ast.Attribute)) and id(n) not in sin_av):
            for destino in ind.destino(m, ref):
                if destino in ESCANERES:
                    return True
                for def_ in ind.funciones.get(destino, ()):
                    cola.append((destino[0], def_, prof + 1))
    return False


def _tiene_uploadfile(fn: ast.AST) -> bool:
    args = fn.args
    for a in (*args.posonlyargs, *args.args, *args.kwonlyargs):
        if a.annotation is not None and "UploadFile" in ast.unparse(a.annotation):
            return True
    return False


def _es_ruta(fn: ast.AST) -> bool:
    for d in fn.decorator_list:
        f = d.func if isinstance(d, ast.Call) else d
        if isinstance(f, ast.Attribute) and f.attr in {"post", "put", "patch", "api_route", "websocket"}:
            return True
    return False


def rutas_con_subida() -> list[tuple[str, ast.AST]]:
    ind = _indice()
    salida = []
    for mod, arbol in ind.arboles.items():
        if not mod.startswith("app.api"):
            continue
        for n in ast.walk(arbol):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and _es_ruta(n) and _tiene_uploadfile(n):
                salida.append((mod, n))
    return salida


def test_hay_rutas_con_subida():
    """Que el vigilante no pase en vacío (medido el 22-12-2026: más de 50 rutas)."""
    assert len(rutas_con_subida()) > 40


def test_toda_ruta_con_subida_pasa_por_el_antivirus():
    fuera = [f"{m}:{fn.name} (línea {fn.lineno})" for m, fn in rutas_con_subida()
             if f"{m}:{fn.name}" not in EXCEPCIONES and not llega_al_antivirus(m, fn)]
    assert not fuera, ("Rutas con UploadFile que no llegan al antivirus (usa read_and_validate_upload[_sync] o "
                       "validate_upload, o añádela a EXCEPCIONES con su motivo):\n  " + "\n  ".join(fuera))


def test_excepciones_vigentes():
    rutas = {f"{m}:{fn.name}" for m, fn in rutas_con_subida()}
    sobran = sorted(set(EXCEPCIONES) - rutas)
    assert not sobran, f"Excepciones que ya no son rutas con subida: {sobran}"


def _quien_la_usa(mod: str, nombre: str) -> list[tuple[str, ast.AST]]:
    ind = _indice()
    salida = []
    for m, arbol in ind.arboles.items():
        for fn in (n for n in ast.walk(arbol) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))):
            if any((mod, nombre) in ind.destino(m, r) for r in ast.walk(fn)
                   if isinstance(r, (ast.Name, ast.Attribute))) and fn.name != nombre:
                salida.append((m, fn))
    return salida


def _cubierta_por_quien_la_usa(mod: str, nombre: str, prof: int = 0) -> bool:
    """Todas las funciones que usan `mod:nombre` escanean (ellas o, hasta 3 niveles, las que las usan)."""
    usan = _quien_la_usa(mod, nombre)
    if not usan or prof >= 3:
        return False
    return all(llega_al_antivirus(m, f) or _cubierta_por_quien_la_usa(m, f.name, prof + 1) for m, f in usan)


def test_antivirus_false_solo_si_se_escanea_a_mano():
    """Quien llama al validador con `antivirus=False` tiene que llegar a `scan_with_av`/`escanear`: ella misma
    o, si es un paso suelto de validación, todas las funciones que la usan."""
    ind = _indice()
    fuera = []
    for mod, arbol in ind.arboles.items():
        for fn in (n for n in ast.walk(arbol) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))):
            if not any(isinstance(c, ast.Call) and _nombre_llamado(c) in VALIDADORES and _sin_antivirus(c)
                       for c in ast.walk(fn)) or llega_al_antivirus(mod, fn):
                continue
            if not _cubierta_por_quien_la_usa(mod, fn.name):
                fuera.append(f"{mod}:{fn.name} (línea {fn.lineno})")
    assert not fuera, "antivirus=False sin escanear después:\n  " + "\n  ".join(fuera)


# ── Unitario del escáner (doble de clamd, sin red) ───────────────────────────

class _SocketDoble:
    def __init__(self, respuesta: bytes | None = None, error: Exception | None = None) -> None:
        self.respuesta = respuesta
        self.error = error
        self.enviado = b""
        self.cerrado = False
        self._leido = False

    def __call__(self):
        if self.error:
            raise self.error
        return self

    def sendall(self, datos: bytes) -> None:
        self.enviado += datos

    def recv(self, _n: int) -> bytes:
        if self._leido:
            return b""
        self._leido = True
        return self.respuesta or b""

    def close(self) -> None:
        self.cerrado = True


@pytest.fixture
def ajustes(monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "CLAMAV_ENABLED", True)
    monkeypatch.setattr(settings, "CLAMAV_SI_NO_RESPONDE", "rechazar")
    return settings


def test_limpio(ajustes):
    from app.core import antivirus
    doble = _SocketDoble(b"stream: OK\0")
    datos = b"x" * (antivirus._TROZO + 10)
    estado, _ = antivirus.escanear(datos, abrir=doble)
    assert estado == "clean"
    assert doble.enviado.startswith(b"zINSTREAM\0") and doble.enviado.endswith(b"\0\0\0\0") and doble.cerrado


def test_infectado(ajustes):
    from app.core import antivirus
    estado, detalle = antivirus.escanear(b"abc", abrir=_SocketDoble(b"stream: Win.Test.Virus FOUND\0"))
    assert estado == "infected" and detalle["signature"] == "Win.Test.Virus"


def test_sin_respuesta_rechaza(ajustes):
    from app.core import antivirus
    estado, _ = antivirus.escanear(b"abc", abrir=_SocketDoble(error=ConnectionRefusedError()))
    assert estado == "unavailable"


def test_sin_respuesta_acepta_con_aviso(ajustes, monkeypatch):
    from app.core import antivirus
    monkeypatch.setattr(ajustes, "CLAMAV_SI_NO_RESPONDE", "aceptar")
    estado, detalle = antivirus.escanear(b"abc", abrir=_SocketDoble(error=TimeoutError()))
    assert estado == "skipped" and detalle.get("aviso")


def test_respuesta_inesperada_sigue_el_ajuste(ajustes):
    from app.core import antivirus
    estado, _ = antivirus.escanear(b"abc", abrir=_SocketDoble(b"INSTREAM size limit exceeded. ERROR\0"))
    assert estado == "unavailable"


def test_desactivado_y_eicar(monkeypatch):
    from app.core import antivirus
    from app.core.config import settings
    monkeypatch.setattr(settings, "CLAMAV_ENABLED", False)
    assert antivirus.escanear(b"normal")[0] == "skipped"
    assert antivirus.escanear(b"..." + antivirus.EICAR)[0] == "infected"


def test_exigir_fichero_limpio_codigos(monkeypatch):
    from app.core import antivirus
    monkeypatch.setattr(antivirus, "escanear", lambda datos: ("infected", {"signature": "X"}))
    with pytest.raises(antivirus.FicheroBloqueado) as e:
        antivirus.exigir_fichero_limpio(b"a", "a.pdf")
    assert e.value.status_code == 422 and e.value.code == "antivirus_bloqueado"
    monkeypatch.setattr(antivirus, "escanear", lambda datos: ("unavailable", {}))
    with pytest.raises(antivirus.FicheroBloqueado) as e:
        antivirus.exigir_fichero_limpio(b"a", "a.pdf")
    assert e.value.status_code == 503 and e.value.code == "antivirus_no_disponible"
    monkeypatch.setattr(antivirus, "escanear", lambda datos: ("clean", {}))
    assert antivirus.exigir_fichero_limpio(b"a") == "clean"


def test_validate_upload_pasa_el_antivirus():
    from app.core import antivirus
    from app.core.uploads import validate_upload
    with pytest.raises(antivirus.FicheroBloqueado):
        validate_upload("nota.txt", "text/plain", b"hola " + antivirus.EICAR)
    validate_upload("nota.txt", "text/plain", b"hola " + antivirus.EICAR, antivirus=False)
