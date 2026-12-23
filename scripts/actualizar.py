#!/usr/bin/env python3
"""Ejecutor de las actualizaciones aprobadas en Configuración → Actualizaciones (PENDIENTE 53).

La aplicación no se reinstala a sí misma desde la petición web: al aprobarse una solicitud (con separación de
funciones) deja una **orden firmada** en `ACTUALIZACIONES_DIR/ordenes/`, y este script la aplica en el servidor
(descarga, firma, copia previa, instalación, migraciones, reinicio, salud y vuelta atrás automática). Ver
`app/services/actualizaciones/ejecutor.py` y docs/DESPLIEGUE.md («Actualizaciones desde Configuración»).

    setup.sh actualizar            setup.bat actualizar          # aplica lo aprobado (una pasada)
    python scripts/actualizar.py aplicar
    python scripts/actualizar.py vigilar                         # mira cada ACTUALIZACIONES_VIGILAR_CADA_S
    python scripts/actualizar.py estado                          # versión instalada, órdenes y vigilante
    python scripts/actualizar.py servicio instalar|quitar|estado # «vigilar» como servicio del sistema (PENDIENTE 160)

El servicio: systemd en Linux (del sistema si se lanza con sudo, con el usuario que instala; si no, de usuario),
launchd en macOS y, en Windows, una tarea al iniciar sesión (o, sin permiso para crearla, la carpeta Inicio).
Mientras vigila deja un latido (`vigilante.json`) que la pantalla de Actualizaciones usa para avisar si nadie
aplicaría lo aprobado.

Solo usa la biblioteca estándar (y `cryptography` si está): corre en el anfitrión de Docker sin la aplicación.
Salida 0 si no había nada o todo terminó bien; 1 si alguna quedó revertida o fallida; 2 si no se pudo empezar.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from app.core import actualizaciones_ajustes as aj  # noqa: E402
from app.services.actualizaciones import ejecutor as eje  # noqa: E402

NOMBRE_DEL_SERVICIO = "contecflow-actualizaciones"


def _salida_utf8() -> None:
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")
        except Exception:  # noqa: BLE001, S110 - consola sin reconfigure (pythonw): se queda como está
            pass


def _sin_permiso(trabajo: Path, e: OSError) -> int:
    print(f"[actualizar] ERROR: no se puede escribir en {trabajo} ({e.strerror or e}). La carpeta la comparten la "
          "aplicación y este ejecutor: ./setup.sh start (o setup.bat start) la deja bien; si sigue, revisa que este "
          "usuario sea su dueño.", file=sys.stderr)
    return 2


def aplicar(raiz: Path) -> int:
    ajustes = aj.combinar(os.environ, raiz)
    try:
        resultados = eje.aplicar_pendientes(raiz, ajustes)
    except eje.PasoFallido as e:
        print(f"[actualizar] ERROR: {e}", file=sys.stderr)
        return 2
    except PermissionError as e:
        return _sin_permiso(eje.carpeta_de_trabajo(raiz, ajustes), e)
    if not resultados:
        print("[actualizar] No hay actualizaciones aprobadas pendientes.")
        return 0
    for r in resultados:
        print(f"[actualizar] {r.get('codigo')}: {r.get('desde')} → {r.get('hasta')}: {r['estado']}"
              + (f" ({r.get('motivo')})" if r.get("motivo") else ""))
    return 0 if all(r["estado"] == "completada" for r in resultados) else 1


def vigilar(raiz: Path, vueltas: int = 0) -> int:
    """Aplica lo aprobado cada `ACTUALIZACIONES_VIGILAR_CADA_S` y deja el latido. `vueltas` > 0: solo esas (pruebas)."""
    ajustes = aj.combinar(os.environ, raiz)
    cada = max(aj.entero(ajustes, "ACTUALIZACIONES_VIGILAR_CADA_S"), 10)
    trabajo = eje.carpeta_de_trabajo(raiz, ajustes)
    print(f"[actualizar] Vigilando las órdenes aprobadas cada {cada} s (Ctrl+C para parar).", flush=True)
    n = 0
    while True:
        try:
            eje.escribir_latido(trabajo, cada)
        except PermissionError as e:
            _sin_permiso(trabajo, e)
        aplicar(raiz)
        n += 1
        if vueltas and n >= vueltas:
            return 0
        time.sleep(cada)


def estado(raiz: Path) -> int:
    ajustes = aj.combinar(os.environ, raiz)
    trabajo = eje.carpeta_de_trabajo(raiz, ajustes)
    print(f"[actualizar] Versión instalada: {eje.leer_instalada(raiz, ajustes)['version']}")
    pendientes = eje.ordenes_pendientes(trabajo)
    print(f"[actualizar] Órdenes pendientes: {len(pendientes)}")
    for o in pendientes:
        print(f"  {o.get('codigo')}: {o.get('desde')} → {o.get('hasta')} (aprobada {o.get('aprobada_el')})")
    latido = eje.leer_latido(trabajo)
    vivo = eje.ejecutor_activo(trabajo)
    print("[actualizar] Vigilante: " + (f"en marcha (último latido {latido.get('fecha') or '—'})" if vivo else
                                         "parado" + (f" (último latido {latido.get('fecha')})" if latido else "")))
    return 0


# ── Servicio del sistema ──────────────────────────────────────────────────────

def _orden_de_vigilar(raiz: Path, python: str) -> list[str]:
    return [python, str(raiz / "scripts" / "actualizar.py"), "vigilar", "--raiz", str(raiz)]


def _ejecutar(orden: list[str]) -> tuple[int, str]:
    r = subprocess.run(orden, capture_output=True, text=True)
    return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()


def _unidad_systemd(raiz: Path, usuario: str | None) -> str:
    orden = " ".join(f'"{p}"' for p in _orden_de_vigilar(raiz, sys.executable))
    return "\n".join([
        "[Unit]", "Description=contecflow: aplica las actualizaciones aprobadas en Configuración",
        "After=network-online.target docker.service", "Wants=network-online.target", "",
        "[Service]", "Type=simple", f"WorkingDirectory={raiz}", f"ExecStart={orden}", "Restart=always",
        "RestartSec=30", "Environment=PYTHONUNBUFFERED=1", *([f"User={usuario}"] if usuario else []), "",
        "[Install]", f"WantedBy={'multi-user.target' if usuario else 'default.target'}", ""])


def _systemd(accion: str, raiz: Path) -> int:
    del_sistema = os.geteuid() == 0  # type: ignore[attr-defined]  # solo POSIX
    ctl = ["systemctl"] if del_sistema else ["systemctl", "--user"]
    carpeta = Path("/etc/systemd/system") if del_sistema else Path.home() / ".config" / "systemd" / "user"
    unidad = carpeta / f"{NOMBRE_DEL_SERVICIO}.service"
    if accion == "estado":
        rc, salida = _ejecutar([*ctl, "is-active", NOMBRE_DEL_SERVICIO])
        print(f"[actualizar] Servicio {NOMBRE_DEL_SERVICIO}: {salida or 'no instalado'}")
        return 0 if rc == 0 else 1
    if accion == "quitar":
        _ejecutar([*ctl, "disable", "--now", NOMBRE_DEL_SERVICIO])
        unidad.unlink(missing_ok=True)
        _ejecutar([*ctl, "daemon-reload"])
        print("[actualizar] Servicio quitado.")
        return 0
    carpeta.mkdir(parents=True, exist_ok=True)
    # Con sudo, el servicio corre con quien instala: es el dueño de backups/actualizaciones (docker_stack.py).
    unidad.write_text(_unidad_systemd(raiz, os.environ.get("SUDO_USER") if del_sistema else None), encoding="utf-8")
    for orden in ([*ctl, "daemon-reload"], [*ctl, "enable", "--now", NOMBRE_DEL_SERVICIO]):
        rc, salida = _ejecutar(orden)
        if rc != 0:
            print(f"[actualizar] ERROR: {' '.join(orden)}: {salida}", file=sys.stderr)
            return 2
    if not del_sistema:
        rc, _ = _ejecutar(["loginctl", "enable-linger", os.environ.get("USER", "")])
        if rc != 0:
            print("[actualizar] AVISO: sin «loginctl enable-linger» el servicio de usuario se para al cerrar la "
                  "sesión. Mejor: sudo ./setup.sh actualizar servicio instalar", file=sys.stderr)
    print(f"[actualizar] Servicio instalado y en marcha: {unidad}")
    return 0


def _launchd(accion: str, raiz: Path) -> int:
    plist = Path.home() / "Library" / "LaunchAgents" / f"com.{NOMBRE_DEL_SERVICIO}.plist"
    if accion == "estado":
        rc, _ = _ejecutar(["launchctl", "list", f"com.{NOMBRE_DEL_SERVICIO}"])
        print(f"[actualizar] Servicio: {'en marcha' if rc == 0 else 'no instalado'}")
        return 0 if rc == 0 else 1
    if accion == "quitar":
        _ejecutar(["launchctl", "unload", str(plist)])
        plist.unlink(missing_ok=True)
        print("[actualizar] Servicio quitado.")
        return 0
    argumentos = "".join(f"<string>{p}</string>" for p in _orden_de_vigilar(raiz, sys.executable))
    plist.parent.mkdir(parents=True, exist_ok=True)
    plist.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
        '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n<plist version="1.0"><dict>'
        f"<key>Label</key><string>com.{NOMBRE_DEL_SERVICIO}</string>"
        f"<key>ProgramArguments</key><array>{argumentos}</array>"
        f"<key>WorkingDirectory</key><string>{raiz}</string>"
        "<key>RunAtLoad</key><true/><key>KeepAlive</key><true/></dict></plist>\n", encoding="utf-8")
    rc, salida = _ejecutar(["launchctl", "load", "-w", str(plist)])
    print(f"[actualizar] {'Servicio instalado y en marcha' if rc == 0 else 'ERROR: ' + salida}: {plist}")
    return 0 if rc == 0 else 2


def _python_sin_consola() -> str:
    candidato = Path(sys.executable).with_name("pythonw.exe")
    return str(candidato) if candidato.is_file() else sys.executable


def _inicio_de_windows() -> Path:
    return (Path(os.environ.get("APPDATA", str(Path.home()))) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
            / "Startup" / f"{NOMBRE_DEL_SERVICIO}.cmd")


def _windows(accion: str, raiz: Path) -> int:
    schtasks = shutil.which("schtasks") or "schtasks"
    acceso = _inicio_de_windows()
    if accion == "estado":
        rc, _ = _ejecutar([schtasks, "/Query", "/TN", NOMBRE_DEL_SERVICIO])
        instalado = rc == 0 or acceso.is_file()
        print(f"[actualizar] Servicio: {'instalado' if instalado else 'no instalado'}"
              + (" (tarea programada)" if rc == 0 else " (carpeta Inicio)" if acceso.is_file() else ""))
        return 0 if instalado else 1
    if accion == "quitar":
        _ejecutar([schtasks, "/Delete", "/TN", NOMBRE_DEL_SERVICIO, "/F"])
        acceso.unlink(missing_ok=True)
        print("[actualizar] Servicio quitado (el vigilante en marcha se para al cerrar la sesión o con el Administrador "
              "de tareas).")
        return 0
    orden = _orden_de_vigilar(raiz, _python_sin_consola())
    linea = subprocess.list2cmdline(orden)
    rc, salida = _ejecutar([schtasks, "/Create", "/TN", NOMBRE_DEL_SERVICIO, "/SC", "ONLOGON", "/RL", "LIMITED",
                            "/TR", linea, "/F"])
    if rc == 0:
        donde = "tarea programada al iniciar sesión"
    else:  # sin permiso para tareas: la carpeta Inicio del usuario no lo necesita
        acceso.parent.mkdir(parents=True, exist_ok=True)
        acceso.write_text(f'@echo off\r\ncd /d "{raiz}"\r\nstart "" {linea}\r\n', encoding="utf-8")
        donde = f"carpeta Inicio ({acceso}); schtasks no se pudo usar: {salida[-200:]}"
    opciones = {"creationflags": 0x00000008 | 0x00000200}  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(orden, cwd=raiz, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,  # noqa: S603 - orden propia
                     stderr=subprocess.DEVNULL, **opciones)
    print(f"[actualizar] Servicio instalado ({donde}) y en marcha.")
    return 0


def servicio(raiz: Path, accion: str) -> int:
    if os.name == "nt":
        return _windows(accion, raiz)
    if sys.platform == "darwin":
        return _launchd(accion, raiz)
    if not shutil.which("systemctl"):
        print("[actualizar] ERROR: sin systemd; lanza «./setup.sh actualizar vigilar» con el gestor de servicios del "
              "sistema.", file=sys.stderr)
        return 2
    return _systemd(accion, raiz)


def main(argv: list[str] | None = None) -> int:
    _salida_utf8()
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("orden", choices=("aplicar", "vigilar", "estado", "servicio"), nargs="?", default="aplicar")
    p.add_argument("accion", nargs="?", choices=("instalar", "quitar", "estado"), default="estado",
                   help="para «servicio»: instalar, quitar o estado")
    p.add_argument("--raiz", default=str(RAIZ), help="carpeta de la instalación (por defecto, la de este script)")
    p.add_argument("--vueltas", type=int, default=0, help=argparse.SUPPRESS)
    a = p.parse_args(argv)
    raiz = Path(a.raiz).resolve()
    if a.orden == "servicio":
        return servicio(raiz, a.accion)
    if a.orden == "vigilar":
        return vigilar(raiz, a.vueltas)
    return {"aplicar": aplicar, "estado": estado}[a.orden](raiz)


if __name__ == "__main__":
    sys.exit(main())
