from logging.config import fileConfig
from sqlalchemy import engine_from_config, pool, text
from alembic import context
import os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db.base import Base
from app.core.config import settings

config = context.config
config.set_main_option("sqlalchemy.url", settings.DATABASE_MIGRATIONS_URL or settings.DATABASE_URL)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


# Import side-effects: registra todos los modelos sobre Base.metadata
import app.models  # noqa: F401

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True,
                      dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()


def _widen_version_table(connection) -> None:
    # Alembic crea alembic_version.version_num como VARCHAR(32) y aquí hay
    # revisiones de hasta 45 caracteres ("075_user_organization_memberships").
    # SQLite no aplica la longitud; PostgreSQL sí, y la cadena se paraba en la
    # 075. Se crea o ensancha la tabla antes de que Alembic la use.
    if connection.dialect.name == "sqlite":
        return
    connection.execute(text(
        "CREATE TABLE IF NOT EXISTS alembic_version ("
        "version_num VARCHAR(255) NOT NULL, "
        "CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num))"
    ))
    connection.execute(text(
        "ALTER TABLE alembic_version ALTER COLUMN version_num TYPE VARCHAR(255)"
    ))
    connection.commit()


def _sqlite_sin_reescribir_vistas(connection) -> None:
    # 10-12-2026 (PENDIENTE 62): en SQLite `batch_alter_table` rehace la tabla (copia, borra y renombra la copia).
    # Al renombrar, SQLite revisa las vistas que la nombran (`ana_v_*` del motor analítico, migración 215/239) y
    # fallaba con «error in view ana_v_auditorias: no such table» (274). Con `legacy_alter_table` no las revisa; el
    # nombre final es el mismo, así que las vistas siguen apuntando a la tabla buena. PostgreSQL no lo necesita.
    if connection.dialect.name == "sqlite":
        connection.exec_driver_sql("PRAGMA legacy_alter_table = ON")
        connection.commit()  # como `_widen_version_table`: sin esto Alembic no confirma la transacción abierta


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        _widen_version_table(connection)
        _sqlite_sin_reescribir_vistas(connection)
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
            # Revisión 2026-11: las políticas RLS se rehacen tras cada upgrade
            # desde los modelos, así que una tabla nueva no se queda sin la suya.
            from app.db import rls
            rls.aplicar(connection)
            # PENDIENTE 79 (migración 372): cada `upgrade` (setup, actualización, arranque de Docker) deja
            # creadas las particiones de los próximos periodos (`PARTICIONES_ANTELACION`).
            from app.db import particiones
            particiones.asegurar_futuras(connection)


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
