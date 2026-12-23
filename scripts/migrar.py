"""Aplicar las migraciones desde setup.bat y setup.sh (19-11-2026).

Por qué no `python -m alembic upgrade head` a pelo:

1. Si la cadena tiene DOS cabezas (dos migraciones nuevas colgando de la misma
   anterior, p. ej. dos ramas de trabajo en paralelo), Alembic responde
   «Multiple head revisions» y no aplica nada. Aquí se detecta antes y se dice
   cuáles son y cómo arreglarlo.
2. Alembic termina con código -1 cuando falla; en Windows `if errorlevel 1` no
   detecta los negativos y setup.bat seguía como si nada (y la comprobación de
   esquema daba un diagnóstico engañoso). Este script siempre sale con 0 o 1.
3. Con migraciones destructivas pendientes, antes copia la base (SQLite: el
   fichero; PostgreSQL: `pg_dump` si existe, si no avisa). Ver
   scripts/copia_antes_de_migrar.py y `MIGRATION_BACKUP_MODE`.
4. En PostgreSQL migra con `lock_timeout` (`MIGRATION_LOCK_TIMEOUT_MS`): una
   migración que espera un bloqueo no deja la aplicación en cola detrás de ella
   (PENDIENTE 79, pieza 6). Si se agota, Alembic deshace lo que iba haciendo y se
   reintenta desde la última revisión aplicada (`MIGRATION_LOCK_RETRIES`, con
   espera creciente `MIGRATION_LOCK_RETRY_WAIT_S`). Al final avisa de los índices
   inválidos (los deja un `CREATE INDEX CONCURRENTLY` cortado; los rehace la tarea
   semanal `mantenimiento_reindexar`).

Uso: python scripts/migrar.py
"""
from __future__ import annotations

import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)


def main() -> int:
    from alembic import command
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    cfg = Config(os.path.join(RAIZ, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(RAIZ, "alembic"))
    cabezas = ScriptDirectory.from_config(cfg).get_heads()
    if len(cabezas) != 1:
        print("[ERROR] La cadena de migraciones tiene %d cabezas: %s" % (len(cabezas), ", ".join(sorted(cabezas))))
        print("[ERROR] Dos migraciones cuelgan de la misma anterior. Encadena una tras otra")
        print("[ERROR] (cambia su down_revision) o crea una de merge: python -m alembic merge heads")
        return 1
    # Auditoría 22-11-2026 (01 M10): copia de la base antes de una migración
    # destructiva (scripts/copia_antes_de_migrar.py).
    from app.core.config import settings
    sys.path.insert(0, os.path.join(RAIZ, "scripts"))
    from copia_antes_de_migrar import copia_si_hace_falta

    url = settings.DATABASE_MIGRATIONS_URL or settings.DATABASE_URL

    # 01-12-2026: base VACÍA (sin tablas de la aplicación ni alembic_version) → esquema desde los modelos
    # + `stamp head`, igual en setup.bat, setup.sh y el servicio `migrate` de Docker. La cadena completa
    # desde la 001 no arranca sobre una base vacía (en PostgreSQL rompe en la 092; en SQLite en la 089:
    # revisiones antiguas que leen columnas que hoy añaden otras), y antes setup.sh y Docker la usaban.
    # Una base con datos sigue por `upgrade head`, que es lo que importa conservar.
    import sqlalchemy as sa
    motor = sa.create_engine(url)
    try:
        tablas = set(sa.inspect(motor).get_table_names())
    finally:
        motor.dispose()
    if "alembic_version" not in tablas and "users" not in tablas:
        try:
            import app.models  # noqa: F401  registra todos los modelos
            from app.db.base import Base
            motor = sa.create_engine(url)
            try:
                Base.metadata.create_all(bind=motor)
                # 09-12-2026 (PENDIENTE 48): las vistas semánticas `ana_v_*` del motor analítico no son modelos:
                # las crean las migraciones 215/235/237/239, que aquí no corren. Sin ellas, en una instalación
                # nueva cada métrica (`/analitica/metricas/*/consultar`) daba 500 «relation ana_v_… does not
                # exist» en los cuadros de mando. Se crean con el mismo generador que usan esas migraciones.
                from app.services.analitica.catalogo import vistas
                with motor.begin() as conexion:
                    n_vistas = vistas.aplicar(conexion)
            finally:
                motor.dispose()
            command.stamp(cfg, "head")
        except Exception as e:  # noqa: BLE001
            print(f"[ERROR] No se pudo crear el esquema de la base nueva: {type(e).__name__}: {e}")
            return 1
        print(f"[OK] Base nueva: esquema creado desde los modelos ({n_vistas} vistas analíticas) y marcado en {cabezas[0]}")
        if not _asegurar_lo_que_solo_crean_migraciones(url, base_nueva=True):
            return 1
        return 0

    directorio = settings.MIGRATION_BACKUP_DIR
    if not os.path.isabs(directorio):
        directorio = os.path.join(RAIZ, directorio)
    if not copia_si_hace_falta(cfg, url, settings.MIGRATION_BACKUP_MODE, directorio,
                               conservar=int(settings.MIGRATION_BACKUP_KEEP)):
        return 1
    try:
        migrar_con_reintentos(cfg, url)
    except Exception as e:  # noqa: BLE001 — cualquier fallo de migración para el setup
        print(f"[ERROR] Las migraciones han fallado: {type(e).__name__}: {e}")
        return 1
    print(f"[OK] Migraciones aplicadas hasta {cabezas[0]}")
    _avisar_indices_invalidos(url)
    _asegurar_vistas_analiticas(url)
    if not _asegurar_lo_que_solo_crean_migraciones(url, base_nueva=False):
        return 1
    _asignar_filas_globales()
    return 0


def opciones_de_bloqueo(url: str, lock_timeout_ms: int, previas: str = "") -> str | None:
    """`PGOPTIONS` con el `lock_timeout` de las migraciones (libpq lo aplica a cada conexión que abre Alembic), o
    None si no toca (SQLite, o 0 = sin límite)."""
    if not url.startswith("postgres") or int(lock_timeout_ms) <= 0:
        return None
    return f"{previas} -c lock_timeout={int(lock_timeout_ms)}".strip()


def es_espera_de_bloqueo(exc: BaseException) -> bool:
    """¿Falló por agotar el `lock_timeout`? (SQLSTATE 55P03, `lock_not_available`)."""
    while exc is not None:
        if getattr(exc, "pgcode", None) == "55P03" or "lock timeout" in str(exc).lower():
            return True
        exc = getattr(exc, "orig", None) or exc.__cause__
    return False


def migrar_con_reintentos(cfg, url: str, upgrade=None, dormir=None) -> int:
    """`alembic upgrade head` con `lock_timeout` y reintentos si se agota; devuelve los reintentos usados."""
    import time
    from alembic import command
    from app.core.config import settings
    upgrade = upgrade or (lambda: command.upgrade(cfg, "head"))
    dormir = dormir or time.sleep
    previas = os.environ.get("PGOPTIONS")
    opciones = opciones_de_bloqueo(url, settings.MIGRATION_LOCK_TIMEOUT_MS, previas or "")
    reintentos = max(0, int(settings.MIGRATION_LOCK_RETRIES))
    if opciones:
        os.environ["PGOPTIONS"] = opciones
    try:
        for intento in range(reintentos + 1):
            try:
                upgrade()
                return intento
            except Exception as e:  # noqa: BLE001 - solo se reintenta la espera de bloqueo; lo demás sube
                if not opciones or intento == reintentos or not es_espera_de_bloqueo(e):
                    raise
                espera = max(0, int(settings.MIGRATION_LOCK_RETRY_WAIT_S)) * 2 ** intento
                print(f"[AVISO] Una migración no consiguió su bloqueo en {settings.MIGRATION_LOCK_TIMEOUT_MS} ms "
                      f"(hay transacciones largas sobre la tabla); reintento {intento + 1}/{reintentos} en {espera} s")
                dormir(espera)
        return reintentos
    finally:
        if opciones:
            if previas is None:
                os.environ.pop("PGOPTIONS", None)
            else:
                os.environ["PGOPTIONS"] = previas


def _avisar_indices_invalidos(url: str) -> None:
    """Índices inválidos (un `CREATE INDEX CONCURRENTLY` cortado): no se usan y frenan las escrituras."""
    if not url.startswith("postgres"):
        return
    import sqlalchemy as sa
    motor = sa.create_engine(url)
    try:
        with motor.connect() as conexion:
            invalidos = conexion.execute(sa.text(
                "SELECT c.relname FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid "
                "WHERE NOT i.indisvalid AND c.relnamespace = current_schema()::regnamespace ORDER BY 1")).scalars().all()
    except Exception as e:  # noqa: BLE001 - es un aviso
        print(f"[AVISO] No se pudieron revisar los índices inválidos: {type(e).__name__}: {e}")
        return
    finally:
        motor.dispose()
    if invalidos:
        print(f"[AVISO] Índices inválidos: {', '.join(invalidos)}. Los rehace la tarea semanal o ya: "
              "python -m app.db.mantenimiento reindexar")


def _asegurar_lo_que_solo_crean_migraciones(url: str, base_nueva: bool) -> bool:
    """Lo que no sale de los modelos y una base nueva («modelos + stamp head») no recibe (14-12-2026, PENDIENTE 79).

    - Disparadores de inmutabilidad de `audit_logs` (migración 199, `app/db/auditoria_inmutable.py`): las bases
      nuevas desde el 01-12-2026 nacieron sin ellos, así que se instalan si faltan, también en bases ya existentes.
    - Particionado por tiempo (migraciones 372 y 386): en una base nueva las tablas están vacías y la conversión es
      inmediata.
    - Función de la purga del registro de auditoría (migración 383, PENDIENTE 107): el rol de la aplicación ya no
      puede borrar `audit_logs`; sin la función, la purga de una baja vencida fallaría.

    Sin los disparadores la auditoría se podría borrar: si no se pueden instalar, el setup se para."""
    import sqlalchemy as sa
    from app.db import auditoria_inmutable
    motor = sa.create_engine(url)
    try:
        with motor.begin() as conexion:
            if not auditoria_inmutable.instalados(conexion):
                auditoria_inmutable.instalar(conexion)
                print("[OK] Disparadores de inmutabilidad de la auditoría instalados (faltaban)")
            # PENDIENTE 107: la función del dueño que hace la purga (migración 383); idempotente, solo PostgreSQL.
            auditoria_inmutable.instalar_purga(conexion)
            if base_nueva:
                import importlib.util
                # 372 y, después, 386 (PENDIENTE 148: audit_logs, notifications, imputations).
                for numero, fichero in (("372", "372_particionado_por_tiempo.py"),
                                        ("386", "386_particionar_tablas_grandes.py")):
                    ruta = os.path.join(RAIZ, "alembic", "versions", fichero)
                    spec = importlib.util.spec_from_file_location(f"migracion_{numero}", ruta)
                    modulo = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(modulo)
                    modulo.convertir(conexion)
    except Exception as e:  # noqa: BLE001 - se informa y se para: sin esto la auditoría no es inmutable
        print(f"[ERROR] No se pudo asegurar la auditoría inmutable o el particionado: {type(e).__name__}: {e}")
        return False
    finally:
        motor.dispose()
    return True


def _asegurar_vistas_analiticas(url: str) -> None:
    """Recupera las vistas `ana_v_*` que falten (09-12-2026, PENDIENTE 48).

    Las bases nuevas creadas desde el 01-12-2026 con «modelos + stamp head» nacieron sin ellas (ver arriba) y
    `upgrade head` ya no las crea: están en la cabeza. Solo actúa si falta alguna de las que tocan con las tablas
    presentes; si están todas, no toca nada. Un fallo aquí no tumba el arranque: se avisa y se sigue."""
    import sqlalchemy as sa
    try:
        from app.services.analitica.catalogo import vistas
        motor = sa.create_engine(url)
        try:
            insp = sa.inspect(motor)
            datos = vistas.solo_con_tablas(vistas.semilla("entidades"), set(insp.get_table_names()))
            faltan = set(vistas.vistas_de_semilla(datos)) - set(insp.get_view_names())
            if not faltan:
                return
            with motor.begin() as conexion:
                n = vistas.aplicar(conexion)
        finally:
            motor.dispose()
        print(f"[OK] Vistas analíticas recuperadas ({len(faltan)} faltaban; {n} al día)")
    except Exception as e:  # noqa: BLE001 - el arranque sigue; las métricas avisarán
        print(f"[WARN] No se pudieron comprobar las vistas analíticas: {type(e).__name__}: {e}")


def _asignar_filas_globales() -> None:
    """PENDIENTE 11 (04-12-2026): asigna a su empresa las filas antiguas de `app_settings` escritas como globales
    (docs/seguridad/multitenant.md §6.6). Estaba listo desde el 29-11 pero nunca se ejecutaba: ahora en cada setup
    (local y Docker), tras migrar. Idempotente; el informe solo se escribe si hay filas. Un fallo avisa y no para."""
    try:
        import asignar_filas_globales
        asignar_filas_globales.main(["--aplicar", "--solo-si-hay"])
    except Exception as e:  # noqa: BLE001
        print(f"[AVISO] No se pudieron asignar las filas globales antiguas ({type(e).__name__}: {e}); "
              "repítelo con `python scripts/asignar_filas_globales.py --aplicar`.")


if __name__ == "__main__":
    sys.exit(main())
