#!/usr/bin/env python3
"""Superadministradores de plataforma desde la consola del servidor (PENDIENTE 160).

En la aplicación no hay pantalla para nombrar superadministradores, a propósito: es el permiso más alto y se da
desde el servidor, donde ya hace falta acceso de administración. Hace falta más de uno para las actualizaciones
desde Configuración (quien propone no aprueba) y para no quedarse sin acceso si falta una persona.

    setup.sh superadmin listar                 setup.bat superadmin listar
    setup.sh superadmin nombrar <correo>       setup.bat superadmin nombrar <correo>
    setup.sh superadmin retirar <correo>       setup.bat superadmin retirar <correo>

La persona tiene que tener ya usuario activo (se le da de alta como a cualquiera). Cada cambio queda en la cadena
de auditoría de la plataforma (`SUPERADMIN_NOMBRADO` / `SUPERADMIN_RETIRADO`, con quién lo hizo en el servidor).
No se puede retirar al último superadministrador activo.
"""
from __future__ import annotations

import argparse
import getpass
import socket
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

RECURSO = "superadministrador"


class NoSePuede(Exception):
    """La orden no se puede hacer (el mensaje es para quien la lanza)."""


def _sesion():
    from app.db.session import SessionLocal
    return SessionLocal()


def _activos(db) -> list:
    from app.models.user import User
    from app.services.acceso_de_superadmin import fila_de_plataforma
    with fila_de_plataforma(db):
        return (db.query(User).filter(User.is_superadmin.is_(True), User.is_active.is_(True))
                .order_by(User.email).all())


def _buscar(db, correo: str):
    from sqlalchemy import func

    from app.models.user import User
    from app.services.acceso_de_superadmin import fila_de_plataforma
    with fila_de_plataforma(db):
        usuario = db.query(User).filter(func.lower(User.email) == correo.strip().lower()).first()
    if usuario is None:
        raise NoSePuede(f"no hay ningún usuario con el correo {correo}: dalo de alta primero")
    return usuario


def _quien() -> str:
    try:
        return f"{getpass.getuser()}@{socket.gethostname()}"
    except Exception:  # noqa: BLE001 - sin usuario del sistema: se anota igual
        return "consola del servidor"


def _auditar(db, accion: str, usuario, antes: bool) -> None:
    from app.services.acceso_de_superadmin import fila_de_plataforma
    from app.services.audit import audit_log
    with fila_de_plataforma(db):
        audit_log(db, None, accion, RECURSO, str(usuario.id), usuario.full_name or usuario.email,
                  old_values={"is_superadmin": antes}, new_values={"is_superadmin": not antes},
                  metadata={"desde": "consola", "por": _quien()}, organization_id=None,
                  user_name=f"Consola del servidor ({_quien()})", action_literal=True)
        db.flush()


def nombrar(db, correo: str) -> str:
    usuario = _buscar(db, correo)
    if not usuario.is_active:
        raise NoSePuede(f"{usuario.email} no está activo")
    if usuario.is_superadmin:
        return f"{usuario.full_name} <{usuario.email}> ya era superadministrador"
    usuario.is_superadmin = True
    _auditar(db, "SUPERADMIN_NOMBRADO", usuario, antes=False)
    db.commit()
    return f"{usuario.full_name} <{usuario.email}> es superadministrador ({len(_activos(db))} activos)"


def retirar(db, correo: str) -> str:
    usuario = _buscar(db, correo)
    if not usuario.is_superadmin:
        return f"{usuario.full_name} <{usuario.email}> no era superadministrador"
    if usuario.is_active and len(_activos(db)) <= 1:
        raise NoSePuede("es el último superadministrador activo: nombra otro antes de retirarlo")
    usuario.is_superadmin = False
    _auditar(db, "SUPERADMIN_RETIRADO", usuario, antes=True)
    db.commit()
    return f"{usuario.full_name} <{usuario.email}> ya no es superadministrador ({len(_activos(db))} activos)"


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001, S110 - consola sin reconfigure: se queda como está
        pass
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("orden", choices=("listar", "nombrar", "retirar"))
    p.add_argument("correo", nargs="?")
    a = p.parse_args(argv)
    if a.orden != "listar" and not a.correo:
        p.error("falta el correo")
    db = _sesion()
    try:
        if a.orden == "listar":
            activos = _activos(db)
            print(f"[superadmin] {len(activos)} activos:")
            for u in activos:
                print(f"  {u.full_name} <{u.email}>")
            if len(activos) < 2:
                print("[superadmin] AVISO: con uno solo nadie puede aprobar una actualización (quien propone no aprueba).")
            return 0
        print("[superadmin] " + (nombrar if a.orden == "nombrar" else retirar)(db, a.correo))
        return 0
    except NoSePuede as e:
        db.rollback()
        print(f"[superadmin] ERROR: {e}", file=sys.stderr)
        return 2
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
