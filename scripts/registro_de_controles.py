"""Comprueba el registro de controles GRC (docs/grc/REGISTRO_DE_CONTROLES.md).

PENDIENTE 145: el inventario (docs/INVENTARIO_GRC_BPM.md) es el diario por cambio; el registro es lo que lee un
auditor externo: una fila por control con dueño, frecuencia y evidencia verificable.

Qué comprueba (sin arrancar la aplicación ni la base):

- cada fila ``CTL-NNN`` tiene sus 10 campos, ninguno vacío, e ids únicos;
- tipo, ejecución, dueño y frecuencia salen de listas cerradas (un dueño es un rol, nunca una persona);
- cada evidencia citada existe: ruta de fichero del repositorio (con ``::función`` si se cita una prueba concreta, y
  entonces la función existe en el fichero) o ``tarea:nombre`` (tarea programada del ``beat_schedule`` de
  ``app/worker.py``);
- cada ``§N.M`` del inventario citado existe como título en ``docs/INVENTARIO_GRC_BPM.md``;
- cada brecha ``BRE-NN`` tiene descripción y motivo.

Uso::

    python scripts/registro_de_controles.py            # valida; sale con 1 si hay errores
    python scripts/registro_de_controles.py --resumen  # además imprime cifras
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
REGISTRO = RAIZ / "docs" / "grc" / "REGISTRO_DE_CONTROLES.md"
INVENTARIO = RAIZ / "docs" / "INVENTARIO_GRC_BPM.md"
WORKER = RAIZ / "app" / "worker.py"

COLUMNAS = (
    "id", "control", "riesgo", "tipo", "ejecucion", "dueno", "frecuencia", "evidencia", "inventario", "marco",
)
DOMINIOS = (
    "Acceso y privilegios",
    "Auditoría e integridad",
    "RGPD y retención",
    "Multiempresa y RLS",
    "Cifrado y secretos",
    "Operación y rendimiento",
    "Calidad de software",
    "IA",
    "Integraciones",
)
TIPOS = {"preventivo", "detectivo", "correctivo"}
EJECUCIONES = {"automático", "manual", "mixto"}
DUENOS = {
    "Desarrollo", "Operación", "Seguridad", "DPO", "Responsable de cumplimiento", "Finanzas", "Producto",
    "Administración de la empresa", "Administración de la plataforma", "Calidad",
}
FRECUENCIAS = {
    "en cada cambio", "continua", "en cada petición", "periódica", "diaria", "semanal", "mensual", "por versión",
    "anual", "en cada despliegue", "a demanda",
}
SUFIJOS_DE_PRUEBA = ("tests/", "frontend/src/__tests__/", "e2e/", "tests_e2e/")

_FILA = re.compile(r"^\|\s*(CTL-\d{3})\s*\|")
_BRECHA = re.compile(r"^\|\s*(BRE-\d{2})\s*\|")
_TITULO_INV = re.compile(r"^#{2,4}\s+(\d+(?:\.\d+)*)\.?\s")
_REF_INV = re.compile(r"§\s*(\d+(?:\.\d+)*)")
_TICK = re.compile(r"`([^`]+)`")


def _celdas(linea: str) -> list[str]:
    return [c.strip() for c in linea.strip().strip("|").split("|")]


def secciones_del_inventario() -> set[str]:
    """Números de sección (``7.54``, ``4``…) que son título en el inventario."""
    out: set[str] = set()
    for linea in INVENTARIO.read_text(encoding="utf-8").splitlines():
        m = _TITULO_INV.match(linea)
        if m:
            out.add(m.group(1))
    return out


def secciones_7x_del_inventario() -> list[str]:
    """Las subsecciones ``7.x`` del inventario (7.1, 7.6.1, 7.10.1…), en orden de aparición."""
    return [s for s in sorted(secciones_del_inventario(), key=lambda s: [int(p) for p in s.split(".")])
            if s.startswith("7.")]


def tareas_programadas() -> set[str]:
    """Nombres de las tareas del ``beat_schedule`` (``app.worker.<nombre>``)."""
    texto = WORKER.read_text(encoding="utf-8")
    return set(re.findall(r'"task":\s*"app\.worker\.(\w+)"', texto))


def leer_registro() -> tuple[list[dict], list[dict]]:
    """Devuelve (controles, brechas) tal como están escritos; no valida nada."""
    controles: list[dict] = []
    brechas: list[dict] = []
    dominio = ""
    en_brechas = False
    for linea in REGISTRO.read_text(encoding="utf-8").splitlines():
        if linea.startswith("## "):
            titulo = re.sub(r"^##\s+(?:\d+\.\s*)?", "", linea).strip()
            en_brechas = titulo.lower().startswith("brechas conocidas")
            dominio = titulo
            continue
        if _FILA.match(linea):
            celdas = _celdas(linea)
            fila = dict(zip(COLUMNAS, celdas, strict=False))  # el recuento aparte (`_celdas`) delata filas cortas o largas
            fila["_celdas"] = len(celdas)
            fila["dominio"] = dominio
            controles.append(fila)
        elif en_brechas and _BRECHA.match(linea):
            celdas = _celdas(linea)
            brechas.append({"id": celdas[0], "_celdas": len(celdas), "celdas": celdas})
    return controles, brechas


def _evidencias(celda: str) -> list[str]:
    return _TICK.findall(celda)


def secciones_citadas(fila: dict) -> list[str]:
    return _REF_INV.findall(fila.get("inventario", ""))


def es_prueba(evidencia: str) -> bool:
    ruta = evidencia.split("::", 1)[0]
    return ruta.startswith(SUFIJOS_DE_PRUEBA)


def validar() -> list[str]:
    """Lista de errores del registro (vacía = válido)."""
    errores: list[str] = []
    if not REGISTRO.exists():
        return [f"No existe {REGISTRO.relative_to(RAIZ)}"]
    controles, brechas = leer_registro()
    if not controles:
        return ["El registro no tiene ninguna fila CTL-NNN"]
    secciones = secciones_del_inventario()
    tareas = tareas_programadas()
    vistos: set[str] = set()
    for f in controles:
        cid = f["id"]
        if cid in vistos:
            errores.append(f"{cid}: id repetido")
        vistos.add(cid)
        if f["_celdas"] != len(COLUMNAS):
            errores.append(f"{cid}: tiene {f['_celdas']} campos y deben ser {len(COLUMNAS)}")
            continue
        for campo in COLUMNAS:
            if not f[campo] or f[campo] in {"TBD", "TODO", "?"}:
                errores.append(f"{cid}: campo «{campo}» vacío")
        if f["dominio"] not in DOMINIOS:
            errores.append(f"{cid}: dominio «{f['dominio']}» no es uno de los admitidos")
        for parte in re.split(r"\s*/\s*", f["tipo"]):
            if parte not in TIPOS:
                errores.append(f"{cid}: tipo «{parte}» no admitido ({sorted(TIPOS)})")
        if f["ejecucion"] not in EJECUCIONES:
            errores.append(f"{cid}: ejecución «{f['ejecucion']}» no admitida ({sorted(EJECUCIONES)})")
        for d in re.split(r"\s+y\s+|,\s*", f["dueno"]):
            if d not in DUENOS:
                errores.append(f"{cid}: dueño «{d}» no es un rol admitido ({sorted(DUENOS)})")
        categoria = f["frecuencia"].split("(", 1)[0].strip()
        if categoria not in FRECUENCIAS:
            errores.append(f"{cid}: frecuencia «{categoria}» no admitida ({sorted(FRECUENCIAS)})")
        evid = _evidencias(f["evidencia"])
        if not evid:
            errores.append(f"{cid}: sin evidencia (ruta entre comillas invertidas)")
        for e in evid:
            if e.startswith("tarea:"):
                if e[6:] not in tareas:
                    errores.append(f"{cid}: la tarea programada «{e[6:]}» no está en app/worker.py")
                continue
            ruta, _, funcion = e.partition("::")
            archivo = RAIZ / ruta
            if not archivo.is_file():
                errores.append(f"{cid}: la evidencia «{ruta}» no existe")
            elif funcion:
                if funcion not in archivo.read_text(encoding="utf-8", errors="replace"):
                    errores.append(f"{cid}: «{funcion}» no está en {ruta}")
        refs = secciones_citadas(f)
        if not refs and not any(e.startswith("docs/seguridad/") for e in evid):
            errores.append(f"{cid}: sin referencia al inventario (§N.M); solo se admite «—» si la evidencia es un "
                           "documento de docs/seguridad/")
        for r in refs:
            if r not in secciones:
                errores.append(f"{cid}: §{r} no es un título del inventario")
    for b in brechas:
        if b["_celdas"] != 4 or not all(b["celdas"]):
            errores.append(f"{b['id']}: una brecha lleva id, descripción, motivo y PENDIENTE (4 campos no vacíos)")
    return errores


def cifras() -> dict:
    controles, brechas = leer_registro()
    por_frecuencia = Counter(f["frecuencia"].split("(", 1)[0].strip() for f in controles)
    con_prueba = sum(1 for f in controles if any(es_prueba(e) for e in _evidencias(f["evidencia"])))
    con_tarea = sum(1 for f in controles if any(e.startswith("tarea:") for e in _evidencias(f["evidencia"])))
    return {
        "controles": len(controles),
        "por_dominio": dict(Counter(f["dominio"] for f in controles)),
        "por_ejecucion": dict(Counter(f["ejecucion"] for f in controles)),
        "por_tipo": dict(Counter(p for f in controles for p in re.split(r"\s*/\s*", f["tipo"]))),
        "por_frecuencia": dict(por_frecuencia),
        "por_dueno": dict(Counter(d for f in controles for d in re.split(r"\s+y\s+|,\s*", f["dueno"]))),
        "con_evidencia_en_prueba": con_prueba,
        "con_tarea_programada": con_tarea,
        "brechas": len(brechas),
        "secciones_citadas": len({s for f in controles for s in secciones_citadas(f)}),
    }


def secciones_7x_sin_control() -> list[str]:
    """Subsecciones ``7.x`` del inventario que ningún control cita."""
    controles, _ = leer_registro()
    citadas = {s for f in controles for s in secciones_citadas(f)}
    return [s for s in secciones_7x_del_inventario() if s not in citadas]


def _imprimir(c: dict) -> None:
    print(f"Controles: {c['controles']}   brechas conocidas: {c['brechas']}")
    print(f"Con evidencia en prueba: {c['con_evidencia_en_prueba']}   con tarea programada: {c['con_tarea_programada']}")
    for titulo, clave in (
        ("Por dominio", "por_dominio"), ("Automáticos y manuales", "por_ejecucion"), ("Por tipo", "por_tipo"),
        ("Por frecuencia", "por_frecuencia"), ("Por dueño", "por_dueno"),
    ):
        print(f"\n{titulo}:")
        for k, v in sorted(c[clave].items(), key=lambda kv: (-kv[1], kv[0])):
            print(f"  {v:4d}  {k}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--resumen", action="store_true", help="imprime las cifras del registro")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    errores = validar()
    if args.resumen and not errores:
        _imprimir(cifras())
    if errores:
        print(f"Registro de controles NO válido ({len(errores)} errores):")
        for e in errores:
            print(f"  - {e}")
        return 1
    print("Registro de controles válido.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
