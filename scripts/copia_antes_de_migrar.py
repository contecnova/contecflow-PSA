"""Copia de seguridad automática antes de migraciones destructivas (auditoría 22-11-2026, 01 M10).

Hay revisiones que borran datos sin vuelta atrás (`135_filas_sin_empresa`:
`DELETE ... WHERE organization_id IS NULL` con `downgrade: pass`; 110, 111, 146,
156, 160, 166, 173 y 185 con `drop_table` tras copiar). `setup update` las
aplicaba sobre una base real sin copia previa.

`scripts/migrar.py` (lo usan setup.bat y setup.sh) llama a `copia_si_hace_falta`
antes de `alembic upgrade head`:

- calcula las revisiones pendientes (de la actual de la base a la cabeza);
- con `MIGRATION_BACKUP_MODE=destructive` (por defecto) solo copia si alguna
  pendiente es destructiva (`drop_table`, `drop_column`, `DELETE FROM`,
  `TRUNCATE`, `DROP ...` en su `upgrade`); `always` copia siempre que haya
  pendientes; `off` nunca (decisión consciente del operador);
- SQLite: copia consistente con la API de backup de sqlite3 (sirve con la app
  arrancada y el WAL activo);
- PostgreSQL: `pg_dump -Fc` si está en el PATH (contraseña por `PGPASSWORD`, no
  en la línea de órdenes); si no está, AVISA y sigue (no se puede copiar);
- una base nueva (sin revisión) no se copia: no hay nada que perder.

Las copias van a `MIGRATION_BACKUP_DIR` (por defecto `backups/`, ignorado por
git) con fecha y revisión de origen. Contienen datos personales: mismo control
de acceso y retención que la base (docs/seguridad/entrada_y_salida.md). PENDIENTE 10
(04-12-2026): se acumulaban sin límite (7 copias completas en una semana); tras cada
copia nueva se conservan solo las `MIGRATION_BACKUP_KEEP` más recientes (3 por
defecto; 0 = no borrar nunca), como `BACKUP_KEEP` en las copias del stack Docker.
Si la copia falla, la migración NO se aplica (salida 1) salvo
`MIGRATION_BACKUP_MODE=off`.
"""
from __future__ import annotations

import os
import re
import shutil
import sqlite3
import subprocess
from datetime import datetime
from typing import Optional

# 01-12-2026 (cierre): `.drop_column`/`.drop_table` sobre cualquier lote (`b.`, `batch.`, `t.`…) y los
# borrados de SQLAlchemy Core (`tabla.delete()`, `sa.delete(...)`): antes solo `op.`/`batch_op.` y SQL a mano.
_DESTRUCTIVA = re.compile(
    r"\.drop_table\b|\.drop_column\b|DELETE\s+FROM|\bTRUNCATE\b"
    r"|\bDROP\s+(TABLE|COLUMN)\b|\.delete\(\)|\bsa\.delete\(",
    re.IGNORECASE,
)


def _upgrade_de(ruta: str) -> str:
    """El texto de `upgrade()` de una revisión y de las funciones del módulo a las que llama, directa o
    indirectamente (sin `downgrade` ni lo que solo usa él, que sí borra).

    01-12-2026 (cierre): antes era el texto entre `def upgrade` y `def downgrade`, y las revisiones que
    borran desde una función auxiliar definida ANTES de `upgrade` (226, 232, 240, 253, 255…) no se
    detectaban: `setup update` las aplicaba sin copia previa.
    """
    import ast
    with open(ruta, encoding="utf-8") as f:
        texto = f.read()
    try:
        arbol = ast.parse(texto)
    except SyntaxError:
        return texto
    funciones = {n.name: n for n in arbol.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    if "upgrade" not in funciones:
        return texto
    vistas, pendientes, partes = set(), ["upgrade"], []
    while pendientes:
        nombre = pendientes.pop()
        if nombre in vistas or nombre not in funciones or nombre == "downgrade":
            continue
        vistas.add(nombre)
        nodo = funciones[nombre]
        partes.append(ast.get_source_segment(texto, nodo) or "")
        for sub in ast.walk(nodo):
            if isinstance(sub, ast.Name) and sub.id in funciones:
                pendientes.append(sub.id)
    return "\n".join(partes)


def revisiones_pendientes(cfg, url: str) -> tuple[Optional[str], list]:
    """(revisión actual de la base, scripts pendientes hasta la cabeza)."""
    from alembic.runtime.migration import MigrationContext
    from alembic.script import ScriptDirectory
    from sqlalchemy import create_engine

    motor = create_engine(url)
    try:
        with motor.connect() as conexion:
            actual = MigrationContext.configure(conexion).get_current_revision()
    finally:
        motor.dispose()
    guion = ScriptDirectory.from_config(cfg)
    if actual is None:
        return None, []
    pendientes = list(guion.walk_revisions(base=actual, head="heads"))
    return actual, [r for r in pendientes if r.revision != actual]


def destructivas(pendientes: list) -> list:
    return [r.revision for r in pendientes if r.path and _DESTRUCTIVA.search(_upgrade_de(r.path))]


def _destino(directorio: str, actual: str, extension: str) -> str:
    os.makedirs(directorio, exist_ok=True)
    marca = datetime.now().strftime("%Y%m%d-%H%M%S")
    return os.path.join(directorio, f"antes_de_migrar_{marca}_{actual}{extension}")


def _copia_sqlite(url, directorio: str, actual: str) -> str:
    ruta = url.database
    if not ruta or ruta == ":memory:":
        raise RuntimeError("SQLite en memoria: no hay fichero que copiar")
    destino = _destino(directorio, actual, ".db")
    origen = sqlite3.connect(ruta)
    try:
        copia = sqlite3.connect(destino)
        try:
            origen.backup(copia)
        finally:
            copia.close()
    finally:
        origen.close()
    return destino


def _copia_postgres(url, directorio: str, actual: str) -> Optional[str]:
    pg_dump = shutil.which("pg_dump")
    if not pg_dump:
        print("[AVISO] Hay migraciones destructivas pendientes y no se encuentra `pg_dump` en el PATH:")
        print("[AVISO] NO se ha hecho copia de la base. Hazla a mano (scripts/backup.sh) antes de seguir")
        print("[AVISO] si la base tiene datos que importan.")
        return None
    destino = _destino(directorio, actual, ".dump")
    entorno = dict(os.environ)
    if url.password:
        entorno["PGPASSWORD"] = str(url.password)
    orden = [pg_dump, "-Fc", "-f", destino, "-h", url.host or "localhost", "-p", str(url.port or 5432)]
    if url.username:
        orden += ["-U", url.username]
    orden.append(url.database or "")
    resultado = subprocess.run(orden, env=entorno, capture_output=True, text=True, timeout=3600)  # noqa: S603
    if resultado.returncode != 0:
        try:
            os.remove(destino)
        except OSError:
            pass
        raise RuntimeError(f"pg_dump terminó con {resultado.returncode}: {(resultado.stderr or '').strip()[:500]}")
    return destino


def podar(directorio: str, conservar: int) -> list[str]:
    """Borra las copias previas a migrar más antiguas y deja las `conservar` más recientes (0 = ninguna se borra)."""
    if conservar <= 0 or not os.path.isdir(directorio):
        return []
    copias = sorted((f for f in os.listdir(directorio) if f.startswith("antes_de_migrar_")
                     and os.path.isfile(os.path.join(directorio, f))), reverse=True)   # el nombre lleva la fecha
    borradas = []
    for nombre in copias[conservar:]:
        try:
            os.remove(os.path.join(directorio, nombre))
            borradas.append(nombre)
        except OSError as e:
            print(f"[AVISO] No se pudo borrar la copia antigua {nombre}: {e}")
    if borradas:
        print(f"[INFO] Copias previas a migrar antiguas borradas (se conservan {conservar}): {len(borradas)}")
    return borradas


def copia_si_hace_falta(cfg, url_texto: str, modo: str, directorio: str, conservar: int = 3) -> bool:
    """Hace la copia si toca. Devuelve False si la copia era necesaria y ha fallado."""
    from sqlalchemy.engine import make_url

    modo = (modo or "destructive").strip().lower()
    if modo == "off":
        return True
    try:
        actual, pendientes = revisiones_pendientes(cfg, url_texto)
    except Exception as e:  # noqa: BLE001 — sin conexión o revisión desconocida: lo dirá Alembic
        print(f"[AVISO] No se pudo calcular qué migraciones faltan ({type(e).__name__}); sin copia previa.")
        return True
    if actual is None or not pendientes:
        return True
    peligrosas = destructivas(pendientes)
    if modo != "always" and not peligrosas:
        return True
    if peligrosas:
        print(f"[INFO] Migraciones destructivas pendientes: {', '.join(peligrosas)}")
    url = make_url(url_texto)
    try:
        if url.get_backend_name() == "sqlite":
            destino = _copia_sqlite(url, directorio, actual)
        elif url.get_backend_name() == "postgresql":
            destino = _copia_postgres(url, directorio, actual)
        else:
            print(f"[AVISO] Sin copia automática para {url.get_backend_name()}: hazla a mano antes de seguir.")
            return True
    except Exception as e:  # noqa: BLE001 — se informa y se para
        print(f"[ERROR] No se ha podido hacer la copia previa a las migraciones: {type(e).__name__}: {e}")
        print("[ERROR] No se aplica ninguna migración. Arregla la copia o, sabiendo lo que haces,")
        print("[ERROR] fija MIGRATION_BACKUP_MODE=off en .env y repite.")
        return False
    if destino:
        print(f"[OK] Copia de seguridad previa a migrar: {destino}")
        podar(directorio, conservar)
    return True
