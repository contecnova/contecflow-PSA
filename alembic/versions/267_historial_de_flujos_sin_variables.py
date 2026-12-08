"""Historial de los flujos sin los valores de las variables de Terraform y Ansible (PENDIENTE 19, 06-12-2026).

Los pasos `terraform*` y `ansible*` de un flujo guardaban en `workflow_executions.steps_log` la orden completa, con
los valores de `-var clave=valor` y de `--extra-vars {...}` (credenciales, contraseñas) en claro, y la salida de la
herramienta podía repetirlos. Desde el código de esta fecha la orden se guarda sin valores
(`app/services/bookings_service/aprovisionamiento.py`, `_orden_visible`). Aquí se limpia lo ya guardado: los valores
se sustituyen por `***` en la orden y, si aparecen, también en `stdout` y `stderr`.

Autónoma (no importa la aplicación); SQLite y PostgreSQL. Idempotente: lo ya tapado no cambia. Sin vuelta atrás (los
valores no se guardan en ningún sitio): el downgrade no hace nada.

Revision ID: 267_historial_de_flujos_sin_variables
Revises: 266_credenciales_de_uat_cifradas
"""
from __future__ import annotations

import json

import sqlalchemy as sa
from alembic import op

revision = "267_historial_de_flujos_sin_variables"
down_revision = "266_credenciales_de_uat_cifradas"
branch_labels = None
depends_on = None

_OCULTO = "***"


def _valores(v) -> list[str]:
    if isinstance(v, dict):
        return [x for y in v.values() for x in _valores(y)]
    if isinstance(v, (list, tuple)):
        return [x for y in v for x in _valores(y)]
    return [str(v)] if v is not None and len(str(v)) >= 3 else []


def _limpiar_orden(cmd: list) -> tuple[list, list[str]]:
    salida, secretos, anterior = [], [], None
    for arg in cmd:
        arg = str(arg)
        if anterior == "-var" and "=" in arg:
            clave, valor = arg.split("=", 1)
            if valor != _OCULTO:
                secretos.extend(_valores(valor))
            arg = f"{clave}={_OCULTO}"
        elif anterior == "--extra-vars":
            try:
                datos = json.loads(arg)
                secretos.extend(v for v in _valores(datos) if v != _OCULTO)
                arg = json.dumps({k: _OCULTO for k in datos}) if isinstance(datos, dict) else _OCULTO
            except (ValueError, TypeError):
                arg = _OCULTO
        salida.append(arg)
        anterior = arg if arg in ("-var", "--extra-vars") else None
    return salida, secretos


def _limpiar_paso(paso) -> bool:
    if not isinstance(paso, dict) or not isinstance(paso.get("command"), list):
        return False
    orden, secretos = _limpiar_orden(paso["command"])
    cambiado = orden != paso["command"]
    paso["command"] = orden
    for campo in ("stdout", "stderr"):
        texto = paso.get(campo)
        if isinstance(texto, str):
            for s in sorted(set(secretos), key=len, reverse=True):
                if s in texto:
                    texto = texto.replace(s, _OCULTO)
                    cambiado = True
            paso[campo] = texto
    return cambiado


def upgrade() -> None:
    con = op.get_bind()
    if "workflow_executions" not in sa.inspect(con).get_table_names():
        return
    filas = con.execute(sa.text(
        "SELECT id, steps_log FROM workflow_executions "
        "WHERE steps_log LIKE '%-var%' OR steps_log LIKE '%--extra-vars%'")).fetchall()
    for fila in filas:
        try:
            pasos = json.loads(fila.steps_log or "[]")
        except ValueError:
            continue
        if not isinstance(pasos, list):
            continue
        if any([_limpiar_paso(p) for p in pasos]):
            con.execute(sa.text("UPDATE workflow_executions SET steps_log = :s WHERE id = :id"),
                        {"s": json.dumps(pasos), "id": fila.id})


def downgrade() -> None:
    """Sin vuelta atrás: los valores tapados no se guardaron en ningún sitio."""
