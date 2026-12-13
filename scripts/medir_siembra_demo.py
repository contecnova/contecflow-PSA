"""Mide la siembra de demostración: filas por tabla y tablas con menos del mínimo.

    python scripts/medir_siembra_demo.py            # resumen, top por volumen, tablas cortas
    python scripts/medir_siembra_demo.py --json     # todo en JSON (para comparar antes/después)
    python scripts/medir_siembra_demo.py --top 40

Cuenta con la conexión de migraciones (`DATABASE_MIGRATIONS_URL`, dueña de las tablas: el RLS
no la filtra) y, si no hay, con `DATABASE_URL`. Recorre las tablas de los modelos
(`Base.metadata`). Las exentas (`EXENTAS` de `app/db/seed_parts/historia/zz_relleno.py`) se
listan aparte con su motivo.

Además, en la empresa demo (13-12-2026, «que no haya nada vacío»):
- **Proyectos y clientes**: cada proyecto con miembros, épicas, tareas, sprints (si es ágil), hitos,
  riesgos, documentos, imputaciones y aprobaciones; cada cliente con contactos, proyectos, contratos,
  facturas, tickets y documentos (`app/db/seed_parts/historia/_completitud.py`).
- **Personas**: cada persona activa de la empresa tiene algo en lo que ve al entrar (`LO_QUE_VE`):
  bandeja de aprobaciones (pasos pendientes a su nombre), sus solicitudes, imputaciones, ausencias,
  tareas o proyectos y avisos.
- **Flujos**: cada tipo registrado en el código tiene instancias: tipos de aprobación
  (`approval_engine.fuentes.TIPOS`), tipos de flujo del BPM (`bpm.flujos.adaptadores.TIPOS`, con su
  tabla de instancias en `INSTANCIAS_DE_FLUJO`) y disparadores de automatización (`TriggerType`),
  más los procesos BPMN activos sin ninguna instancia.

Sale con 1 si alguna tabla no exenta queda por debajo del mínimo, alguna persona tiene algo vacío o
algún tipo de flujo no tiene instancias.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def medir(url: str | None = None) -> dict:
    import app.models  # noqa: F401 — registra los modelos
    from sqlalchemy import create_engine, inspect, text
    from app.core.config import settings
    from app.db.base import Base
    from app.db.seed_parts.historia.zz_relleno import EXENTAS, MINIMO, MINIMO_POR_TABLA
    from app.db.seed_parts._sesion import SLUG_DEMO
    from app.db.seed_parts.historia._completitud import informe

    motor = create_engine(url or settings.DATABASE_MIGRATIONS_URL or settings.DATABASE_URL)
    t0 = time.monotonic()
    filas: dict[str, int] = {}
    with motor.connect() as conexion:
        existentes = set(inspect(conexion).get_table_names())
        for tabla in sorted(Base.metadata.tables):
            if tabla in existentes:
                filas[tabla] = conexion.execute(text(f'SELECT count(*) FROM "{tabla}"')).scalar() or 0  # noqa: S608
        org = conexion.execute(text("SELECT id FROM organizations WHERE slug = :s"),
                               {"s": SLUG_DEMO}).scalar()
        completitud = informe(conexion, org) if org else {}
    motor.dispose()
    cortas = {t: n for t, n in filas.items() if n < MINIMO_POR_TABLA.get(t, MINIMO) and t not in EXENTAS}
    return {
        "tablas": len(filas),
        "sin_tabla_en_la_base": sorted(set(Base.metadata.tables) - set(filas)),
        "filas_totales": sum(filas.values()),
        "minimo": MINIMO,
        "cortas": dict(sorted(cortas.items())),
        "exentas": {t: {"motivo": m, "filas": filas.get(t)} for t, m in sorted(EXENTAS.items())},
        "filas": filas,
        **completitud,
        "segundos": round(time.monotonic() - t0, 1),
    }


def main() -> int:
    for flujo in (sys.stdout, sys.stderr):
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--top", type=int, default=20)
    args = parser.parse_args()
    r = medir()
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return _codigo(r)
    print(f"Tablas: {r['tablas']} · filas: {r['filas_totales']:,} · medido en {r['segundos']} s".replace(",", "."))
    print(f"\nTop {args.top} por volumen:")
    for tabla, n in sorted(r["filas"].items(), key=lambda x: -x[1])[:args.top]:
        print(f"  {n:>10,}  {tabla}".replace(",", "."))
    print(f"\nExentas ({len(r['exentas'])}):")
    for tabla, d in r["exentas"].items():
        print(f"  {tabla} ({d['filas']} filas): {d['motivo']}")
    if r["sin_tabla_en_la_base"]:
        print(f"\nModelos sin tabla en la base ({len(r['sin_tabla_en_la_base'])}): {', '.join(r['sin_tabla_en_la_base'])}")
    print(f"\nTablas no exentas con menos de {r['minimo']} filas: {len(r['cortas'])}")
    for tabla, n in r["cortas"].items():
        print(f"  {n:>4}  {tabla}")
    for clave, nombre in (("personas", "Personas activas"), ("proyectos", "Proyectos"), ("clientes", "Clientes")):
        total = r.get("personas_activas" if clave == "personas" else clave, 0)
        vacios = r.get(f"{clave}_con_vacios", {})
        print(f"\n{nombre} de la demo: {total}; con algo vacío: {len(vacios)}")
        for quien, falta in list(vacios.items())[:40]:
            print(f"  {quien}: {', '.join(falta)}")
        if len(vacios) > 40:
            print(f"  … y {len(vacios) - 40} más")
    sin = sum(len(v) for v in r.get("flujos_sin_instancias", {}).values())
    print(f"\nTipos de flujo sin instancias: {sin}")
    for grupo, tipos in r.get("flujos_sin_instancias", {}).items():
        if tipos:
            print(f"  {grupo} ({len(tipos)}): {', '.join(tipos)}")
    return _codigo(r)


def _codigo(r: dict) -> int:
    vacios = [r.get(k) for k in ("cortas", "personas_con_vacios", "proyectos_con_vacios", "clientes_con_vacios")]
    return 1 if any(vacios) or any(r.get("flujos_sin_instancias", {}).values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
