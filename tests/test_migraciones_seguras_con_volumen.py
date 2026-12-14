"""Vigilante de migraciones seguras con volumen (PENDIENTE 79, pieza 6 de docs/propuestas/ESCALA_20_ANIOS.md).

Una actualización con 20 años de datos no puede dejar la aplicación parada horas. Revisa el código de cada migración
de `alembic/versions/` (estático: no se ejecuta nada) y exige, en PostgreSQL:

1. **Índices sin bloquear**: `op.create_index(..., postgresql_concurrently=True)` o `CREATE INDEX CONCURRENTLY`, dentro
   de `op.get_context().autocommit_block()` (CONCURRENTLY no puede ir en una transacción). Sin CONCURRENTLY solo sobre
   una tabla creada en la misma migración (vacía: no bloquea a nadie) o con justificación.
2. **Columnas nuevas sin reescribir la tabla**: `add_column` / `ADD COLUMN` con un valor por defecto volátil
   (`gen_random_uuid()`, `random()`, `clock_timestamp()`, `nextval(...)`...) reescribe la tabla entera con bloqueo
   exclusivo, sea `NOT NULL` o no. Un default estable (`now()`, constantes) no reescribe desde PostgreSQL 11.
3. **Cambios de datos en lotes**: `UPDATE` / `DELETE` sobre una tabla grande (`TABLAS_GRANDES`) con `LIMIT` (por
   ejemplo `WHERE id IN (SELECT id ... LIMIT :lote)` en un bucle), nunca de una vez.
4. **Tiempos de espera prudentes**: una migración no puede desactivar (`= 0`) `lock_timeout` ni `statement_timeout`, ni
   poner un `lock_timeout` por encima de `LOCK_TIMEOUT_MAXIMO_MS`. El de por defecto lo pone `scripts/migrar.py`
   (`MIGRATION_LOCK_TIMEOUT_MS`, con reintentos).

**Justificar** (cuando la regla no aplica de verdad), en la propia migración, una línea por regla:
`# migracion-segura: <regla>: <motivo>` con `<regla>` en `REGLAS` y un motivo de al menos `MOTIVO_MINIMO` caracteres.

Las migraciones anteriores al vigilante se **congelan** en `CONGELADAS` (cada una con su motivo): ya se aplicaron en
las instalaciones que existen y reescribirlas no cambia nada allí. Una excepción que deja de hacer falta se quita (lo
comprueba `test_congeladas_siguen_haciendo_falta`). Las nuevas, desde la 373, cumplen o justifican.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

VERSIONES = Path(__file__).resolve().parents[1] / "alembic" / "versions"

REGLAS = ("sin-concurrently", "default-volatil", "update-sin-lotes", "timeout")
MOTIVO_MINIMO = 15
#: Por encima de esto una migración puede tener la aplicación esperando su bloqueo demasiado (y todo lo que va detrás).
LOCK_TIMEOUT_MAXIMO_MS = 60_000

#: Tablas que crecen con los años (medidas en la demo de 10 años: docs/propuestas/ESCALA_20_ANIOS.md §2 y
#: docs/RENDIMIENTO.md «Particionado por tiempo»). Un `UPDATE`/`DELETE` sin lotes sobre ellas bloquea y genera WAL en
#: proporción al histórico entero.
TABLAS_GRANDES = frozenset({
    "imputations", "exchange_rates", "notifications", "timesheets", "resource_utilization_snapshots",
    "approval_request_steps", "approval_decisions", "sd_ticket_comments", "tasks", "audit_logs", "security_events",
    "ai_usage_logs", "burnout_risk_snapshots", "email_logs", "ml_prediction_logs", "resumen_imputaciones_mes",
})

_VOLATILES = re.compile(r"\b(gen_random_uuid|uuid_generate_v\d\w*|random|clock_timestamp|timeofday|nextval|setseed)"
                        r"\s*\(", re.I)
_CREATE_INDEX = re.compile(r"\bCREATE\s+(?:UNIQUE\s+)?INDEX\s+(\S*)", re.I)
_ADD_COLUMN = re.compile(r"\bADD\s+COLUMN\b([^;]*)", re.I)
_CAMBIO_DATOS = re.compile(r"\b(?:UPDATE|DELETE\s+FROM)\s+(?:ONLY\s+)?\"?(\w+)\"?", re.I)
_TIMEOUT = re.compile(r"\b(lock_timeout|statement_timeout)\b['\"]?\s*(?:=|\bTO\b|,)\s*'?(\d+)\s*(ms|s|min|h)?\b", re.I)
_JUSTIFICACION = re.compile(r"#\s*migracion-segura:\s*([\w-]+)\s*:\s*(.*)$", re.M)
_UNIDADES_MS = {"ms": 1, "s": 1000, "min": 60_000, "h": 3_600_000}

#: Migraciones anteriores al vigilante (14-12-2026) que no cumplen. Motivo común: ya están aplicadas en todas las
#: instalaciones que pasan por ellas antes de tener volumen real (la demo de 10 años llega en la 340, y estas solo
#: corren si la base viene de antes); cambiarlas ahora no arregla nada en las bases ya migradas y arriesga la cadena.
_ANTERIOR = "anterior al vigilante (14-12-2026); ya aplicada en las bases existentes"
CONGELADAS: dict[str, str] = {
    "001_initial_tables_initial_tables.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "070_perf_questions_team.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "071_perf_360_campaigns.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "073_fk_indexes.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "076_multitenancy_org_id_columns.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "077_soft_delete_and_constraints.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "078_normalize_task_status_review.py": _ANTERIOR + " (UPDATE/DELETE sin lotes)",
    "079_more_soft_delete.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "080_multitenancy_fix_missing.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "081_soft_delete_remaining.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "082_multitenancy_fix_unregistered_models.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "083_pg_trgm_search_indexes.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "091_rev_entries_unique_batch_period.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "094_columnas_que_el_codigo_leia_sin_existir.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "096_columnas_de_decision_de_producto.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "097_paridad_postgres_con_los_modelos.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "098_service_desk_avisos_y_calendario.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "100_numeracion_por_organizacion.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "102_aprobacion_del_catalogo.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "103_cambios_comite_calendario_versiones.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "106_tiempo_de_ticket_a_partes.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "110_una_sola_cmdb.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "111_un_solo_inventario.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "116_kb_vectores_pgvector.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "118_automatizaciones_que_disparan.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "119_claves_de_api_que_autentican.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "120_roles_que_restringen.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "125_unicos_por_organizacion.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "132_reglas_programadas.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "137_cadena_de_auditoria.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "138_reserva_de_documentos.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "151_presupuestos_preparar_a_fondo.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "155_coste_de_imputacion_en_moneda_de_empresa.py": _ANTERIOR + " (UPDATE/DELETE sin lotes)",
    "162_perfil_semantico_por_organizacion.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "165_motor_de_politicas_y_flujos.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "167_ausencias_reglas_turnos_y_documentos.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "170_alm_titulares_ciclo_y_costes.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "171_alm_uso_real.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "173_proyectos_planificador_y_hub.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "174_service_desk_mercado.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "178_externos_como_internos.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "179_canales_tiempo_real.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "180_turnos_y_ausencias_por_horas.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "183_contacto_principal_correlacionado.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "188_asistente_de_reuniones.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "189_proveedores_y_externalizacion.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "190_cmdb_software_y_vulnerabilidades.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "191_proveedores_portal_y_aprobacion.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "193_clientes_internos.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "196_auditoria_2026_11_22.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "198_cambios_estandar_y_portal.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "199_seguridad_de_cuentas.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "200_esquema_pendiente_auditoria.py": _ANTERIOR + " (índices sin CONCURRENTLY, UPDATE/DELETE sin lotes)",
    "201_cadena_colaboracion_y_cronometro.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "204_bpm.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "207_conectores_y_semantico.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "208_empresa_obligatoria_y_portal.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "209_chat_del_portal_completo.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "210_chat_del_portal_colaboracion.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "211_chat_en_vivo_completo.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "221_informes_y_programas_unicos.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "226_fusion_de_conocimiento.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "228_documentos_f5.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "229_duplicados_con_migracion.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "231_auditorias_f3.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "232_duplicados_dudosos.py": _ANTERIOR + " (UPDATE/DELETE sin lotes)",
    "236_auditorias_f5.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "240_flujos_en_motor_bpmn.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "250_estados_de_tarea_un_modelo.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "251_webhooks_entrantes_comunes.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "252_bandeja_comun_de_avisos.py": _ANTERIOR + " (índices sin CONCURRENTLY, UPDATE/DELETE sin lotes)",
    "253_secretos_de_conexiones_en_almacen_comun.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "255_terceros_maestro_unico.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "256_historiales_de_producto_en_cadena.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "271_retirada_de_compatibilidad.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "274_auditorias_en_campo.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "280_procesos_bpm_siempre_de_una_empresa.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "285_quien_entrega_y_quien_cambia_la_linea_base.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "287_indice_de_auditoria_por_recurso.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "289_cierre_de_periodos_y_zonas.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "2f165b37fe82_fix_soft_delete_uniqueness_partial_.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "304_tipos_de_aviso_que_faltaban.py": _ANTERIOR + " (UPDATE/DELETE sin lotes)",
    "311_paridad_del_esquema_en_postgresql.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "312_orden_de_los_eventos_de_ausencia.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "313_fde_cuentas_desplegadas.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "320_ia_y_herramientas_en_presupuestos.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "330_portal_de_valor.py": _ANTERIOR + " (índices sin CONCURRENTLY, UPDATE/DELETE sin lotes)",
    "340_portal_alertas_formacion_y_autoservicio.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "350_cobros_y_pagos.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "361_indices_de_rendimiento.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "370_indices_bandejas_y_pendientes.py": _ANTERIOR + " (índices sin CONCURRENTLY)",
    "372_particionado_por_tiempo.py": "el índice único (id, fecha) de la histórica va en la misma transacción que el ATTACH (medido a ×10: 0,3 s)",
}


def _texto(nodo: ast.AST) -> str | None:
    """El texto de una constante o f-string (los huecos como `{}`); None si no es texto."""
    if isinstance(nodo, ast.Constant) and isinstance(nodo.value, str):
        return nodo.value
    if isinstance(nodo, ast.JoinedStr):
        return "".join(p.value if isinstance(p, ast.Constant) else "{}" for p in nodo.values)
    return None


def _llamada(nodo: ast.AST, nombre: str) -> bool:
    return isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Attribute) and nodo.func.attr == nombre


def _kw(llamada: ast.Call, nombre: str) -> ast.AST | None:
    return next((k.value for k in llamada.keywords if k.arg == nombre), None)


def _es(nodo: ast.AST | None, valor) -> bool:
    return isinstance(nodo, ast.Constant) and nodo.value is valor


def justificaciones(src: str) -> dict[str, str]:
    """{regla: motivo} de las líneas `# migracion-segura: regla: motivo` con regla conocida y motivo suficiente."""
    return {m.group(1): m.group(2).strip() for m in _JUSTIFICACION.finditer(src)
            if m.group(1) in REGLAS and len(m.group(2).strip()) >= MOTIVO_MINIMO}


def _padres(arbol: ast.AST) -> dict[ast.AST, ast.AST]:
    return {hijo: padre for padre in ast.walk(arbol) for hijo in ast.iter_child_nodes(padre)}


def _rama_sin_postgres(nodo: ast.AST, padres: dict) -> bool:
    """True si el nodo está en la rama de un `if` que solo corre fuera de PostgreSQL (`else` de `... == "postgresql"`
    o de `if pg:`, o el cuerpo de `... == "sqlite"` / `if not pg:`)."""
    hijo, padre = nodo, padres.get(nodo)
    while padre is not None:
        if isinstance(padre, ast.If):
            prueba = ast.unparse(padre.test)
            es_pg = bool(re.fullmatch(r".+==\s*['\"]postgresql['\"]|pg|es_pg|postgres", prueba))
            es_otro = bool(re.fullmatch(r".+(?:==\s*['\"]sqlite['\"]|!=\s*['\"]postgresql['\"])"
                                        r"|not (?:pg|es_pg|postgres)", prueba))
            if (es_pg and hijo in padre.orelse) or (es_otro and hijo in padre.body):
                return True
        hijo, padre = padre, padres.get(padre)
    return False


def _indices(arbol: ast.AST, textos: list[str], src: str) -> list[str]:
    creadas = {ast.dump(n.args[0]) for n in ast.walk(arbol) if _llamada(n, "create_table") and n.args}
    padres = _padres(arbol)
    malos = []
    for n in ast.walk(arbol):
        if not _llamada(n, "create_index"):
            continue
        tabla = n.args[1] if len(n.args) > 1 else _kw(n, "table_name")
        if (_es(_kw(n, "postgresql_concurrently"), True) or (tabla is not None and ast.dump(tabla) in creadas)
                or _rama_sin_postgres(n, padres)):
            continue
        nombre = _texto(n.args[0]) if n.args else None
        malos.append(f"índice {nombre or '?'} sin postgresql_concurrently=True (línea {n.lineno})")
    for t in textos:
        for m in _CREATE_INDEX.finditer(t):
            siguiente = m.group(1)
            if siguiente.upper() == "CONCURRENTLY" or siguiente.startswith("{}"):  # `{concurrente}` según el motor
                continue
            malos.append(f"`{m.group(0).strip()}` sin CONCURRENTLY")
    concurrente = "postgresql_concurrently" in src or re.search(r"\bCONCURRENTLY\b", src)
    if concurrente and "autocommit_block" not in src:
        malos.append("CONCURRENTLY fuera de `op.get_context().autocommit_block()` (falla dentro de una transacción)")
    return malos


def _columnas(arbol: ast.AST, textos: list[str]) -> list[str]:
    malos = []
    for n in ast.walk(arbol):
        if not _llamada(n, "add_column"):
            continue
        for col in (a for a in n.args if isinstance(a, ast.Call)):
            defecto = _kw(col, "server_default")
            if defecto is not None and _VOLATILES.search(ast.unparse(defecto)):
                malos.append(f"add_column con default volátil `{ast.unparse(defecto)}` (línea {n.lineno})")
    for t in textos:
        for m in _ADD_COLUMN.finditer(t):
            clausula = m.group(1).split(",")[0] if "(" not in m.group(1).split(",")[0] else m.group(1)
            if re.search(r"\bDEFAULT\b", clausula, re.I) and _VOLATILES.search(clausula):
                malos.append(f"`ADD COLUMN{clausula[:60]}` con default volátil")
    return malos


def _datos(textos: list[str]) -> list[str]:
    malos = []
    for t in textos:
        for m in _CAMBIO_DATOS.finditer(t):
            if m.group(1).lower() in TABLAS_GRANDES and not re.search(r"\bLIMIT\b", t, re.I):
                malos.append(f"`{m.group(0)}` sobre una tabla grande sin lotes (LIMIT)")
    return malos


def _timeouts(textos: list[str]) -> list[str]:
    malos = []
    for t in textos:
        for m in _TIMEOUT.finditer(t):
            ms = int(m.group(2)) * _UNIDADES_MS[(m.group(3) or "ms").lower()]
            if ms == 0:
                malos.append(f"{m.group(1)} = 0 desactiva el límite")
            elif m.group(1).lower() == "lock_timeout" and ms > LOCK_TIMEOUT_MAXIMO_MS:
                malos.append(f"lock_timeout de {ms} ms (máximo {LOCK_TIMEOUT_MAXIMO_MS})")
    return malos


def revisar(src: str) -> dict[str, list[str]]:
    """{regla: [problemas]} de una migración, sin las reglas justificadas."""
    arbol = ast.parse(src)
    documentacion = {id(n.body[0].value) for n in ast.walk(arbol)
                     if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body
                     and isinstance(n.body[0], ast.Expr) and _texto(n.body[0].value) is not None}
    documentacion |= {id(p) for n in ast.walk(arbol) if isinstance(n, ast.JoinedStr) for p in n.values}  # trozos
    textos = [t for n in ast.walk(arbol) if id(n) not in documentacion and (t := _texto(n))]
    problemas = {"sin-concurrently": _indices(arbol, textos, src), "default-volatil": _columnas(arbol, textos),
                 "update-sin-lotes": _datos(textos), "timeout": _timeouts(textos)}
    justificadas = justificaciones(src)
    return {r: p for r, p in problemas.items() if p and r not in justificadas}


def _migraciones() -> list[Path]:
    return sorted(f for f in VERSIONES.glob("*.py") if f.name != "__init__.py")


def test_las_migraciones_nuevas_son_seguras_con_volumen():
    malas = []
    for f in _migraciones():
        if f.name in CONGELADAS:
            continue
        for regla, problemas in revisar(f.read_text(encoding="utf-8")).items():
            malas.extend(f"{f.name} [{regla}]: {p}" for p in problemas)
    assert not malas, ("Migraciones que pararían la aplicación con volumen (arreglar o justificar con "
                       "`# migracion-segura: <regla>: <motivo>`):\n" + "\n".join(malas))


def test_congeladas_tienen_motivo_y_siguen_haciendo_falta():
    sobran = []
    for nombre, motivo in CONGELADAS.items():
        assert len(motivo) >= MOTIVO_MINIMO, f"{nombre}: excepción sin motivo"
        ruta = VERSIONES / nombre
        if not ruta.exists() or not revisar(ruta.read_text(encoding="utf-8")):
            sobran.append(nombre)
    assert not sobran, "Excepciones que ya no hacen falta (quitarlas de CONGELADAS):\n" + "\n".join(sobran)


@pytest.mark.parametrize("src, regla", [
    ("op.create_index('ix_a', 'imputations', ['x'])", "sin-concurrently"),
    ("op.execute('CREATE INDEX ix_a ON imputations (x)')", "sin-concurrently"),
    ("op.create_index('ix_a', 'imputations', ['x'], postgresql_concurrently=True)", "sin-concurrently"),
    ("op.add_column('t', sa.Column('u', sa.String(), nullable=False, server_default=sa.text('gen_random_uuid()')))",
     "default-volatil"),
    ("op.execute('ALTER TABLE t ADD COLUMN u uuid NOT NULL DEFAULT gen_random_uuid()')", "default-volatil"),
    ("op.execute('UPDATE imputations SET x = 1')", "update-sin-lotes"),
    ("op.execute('DELETE FROM audit_logs WHERE a = 1')", "update-sin-lotes"),
    ("op.execute(\"SET LOCAL lock_timeout = '0'\")", "timeout"),
    ("op.execute(\"SET lock_timeout = '10min'\")", "timeout"),
    ("op.execute('SET statement_timeout TO 0')", "timeout"),
])
def test_detecta_lo_peligroso(src, regla):
    assert regla in revisar(src)


@pytest.mark.parametrize("src", [
    "with op.get_context().autocommit_block():\n"
    "    op.create_index('ix_a', 'imputations', ['x'], postgresql_concurrently=True)",
    "with op.get_context().autocommit_block():\n    op.execute('CREATE INDEX CONCURRENTLY IF NOT EXISTS ix ON t (x)')",
    "c = 'CONCURRENTLY ' if pg else ''\nwith op.get_context().autocommit_block():\n"
    "    op.execute(f'CREATE INDEX {c}IF NOT EXISTS ix ON t (x)')",
    "op.create_table('nueva', sa.Column('x', sa.Integer()))\nop.create_index('ix_n', 'nueva', ['x'])",
    "T = 'nueva'\nop.create_table(T, sa.Column('x', sa.Integer()))\nop.create_index('ix_n', T, ['x'])",
    "op.add_column('t', sa.Column('c', sa.DateTime(), nullable=False, server_default=sa.text('now()')))",
    "op.add_column('t', sa.Column('c', sa.Boolean(), nullable=False, server_default=sa.false()))",
    "op.execute('UPDATE imputations SET x = 1 WHERE id IN (SELECT id FROM imputations WHERE x IS NULL LIMIT :n)')",
    "op.execute('UPDATE tabla_pequena SET x = 1')",
    "op.execute(\"SET LOCAL lock_timeout = '5s'\")",
    "if op.get_bind().dialect.name == 'postgresql':\n    with op.get_context().autocommit_block():\n"
    "        op.create_index('ix', 't', ['x'], postgresql_concurrently=True)\nelse:\n    op.create_index('ix', 't', ['x'])",
    '"""Crea `CREATE INDEX ix ON t (x)` y hace `UPDATE imputations SET x = 1` (solo documentación)."""',
    "# migracion-segura: sin-concurrently: índice sobre tabla de catálogo con pocas filas fijas\n"
    "op.create_index('ix_a', 'catalogo', ['x'])",
])
def test_deja_pasar_lo_seguro(src):
    assert revisar(src) == {}


def test_justificacion_sin_motivo_no_vale():
    src = "# migracion-segura: sin-concurrently: corto\nop.create_index('ix_a', 'imputations', ['x'])"
    assert "sin-concurrently" in revisar(src)
