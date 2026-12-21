# contecflow — reglas de trabajo (obligatorias para cualquier agente, local o en la nube)

Da igual que trabaje un agente o mil: las reglas son las mismas y el resultado tiene que ser uno solo, coherente.

## Comunicación
- Responder siempre en **castellano**. Respuestas mínimas y medidas. **No mentir nunca**: lo que no está completo y
  probado no está hecho; si algo se saltó o falló, se dice con la salida.
- **Medir, no adivinar**: cada afirmación (número de llamadas, filas, rutas, tiempos) sale de un comando ejecutado.
- Ser crítico, no complaciente: buscar el máximo rendimiento, calidad y beneficio.

## Lista de trabajo
- Única fuente de lo pendiente: [`docs/auditoria/PENDIENTE.md`](docs/auditoria/PENDIENTE.md). Decisiones del usuario:
  [`docs/DECISIONES.md`](docs/DECISIONES.md).
- Estados: **Hecho DD-MM** = código terminado, documentado y con sus tests tocados en verde (la prueba general es el 62);
  **En curso DD-MM** = trabajando ahora (escribir qué falta).
- Orden: el **55** (auditoría completa: calidad, código muerto, hardcode, seguridad, **rendimiento a fondo**, tests
  repetidos o excesivos) va **justo antes del 62** (suite completa final). Los puntos 1 y 5 son del usuario.
- Al cerrar cada punto: actualizar su fila en PENDIENTE y mostrar la tabla completa actualizada.

## Git
- **Solo `main`, sin ramas ni PR**. Antes de cada push: `git pull --rebase origin main`; resolver conflictos sin perder
  trabajo ajeno. Commits pequeños por punto, mensaje en castellano con el número de PENDIENTE.
- **El `.env` nunca va a git** (tiene secretos; está en `.gitignore`). Solo `.env.example` con valores vacíos o de ejemplo.
- Nada de hooks ni guardianes en commit/push. No copiar ni clonar el repo a otras carpetas en local.

## Arquitectura y criterios
- **Multitenant** siempre: todo dato con `organization_id` y sesión con RLS (`TenantSession`). Vigilante:
  `tests/test_multitenant_estructura_2026_11_29.py` (`SIN_FILTRO_PERMITIDO` solo con motivo).
- **Nada fijo en el código (no hardcode)**: textos, límites, plazos y modelos salen de ajustes, catálogo o `.env`.
- **IA agnóstica**: nunca imponer proveedor ni modelo; se elige del catálogo (`app/core/ai_models.json`) y descubrimiento.
- **Idiomas**: textos de operador en es/en/zh obligatorios (frontend i18n; backend `app/services/textos_de_salida.py`);
  el portal de clientes en sus 8 idiomas.
- **Nunca identificadores en pantalla** (UUID, ids, nombres técnicos): siempre código y nombre.
- **Diseño estándar**: lo mismo igual en todas partes; arreglar en el kit de componentes y en su vigilante.
- **Auditoría**: todo cambio de datos deja rastro en la cadena HMAC `audit_logs` (`audit_log(...)`); los historiales van a
  la cadena, no a tablas sueltas (migraciones con `encadenar_existentes`).
- **Alembic**: una sola cabeza. Numeración correlativa `NNN_nombre.py`; si trabajan varios agentes, cada uno usa el número
  que se le reservó. Toda migración con `downgrade` y probada ida y vuelta.
- **Setup**: `setup.bat` / `setup.sh` son la entrada única; deben seguir funcionando y recuperarse solos tras cada cambio.
- Rutas: `tests/test_rutas_tapadas.py` y `RUTAS_ESPERADAS` en `tests/test_guardas_deniegan.py` (recontar con motivo).
- Complejidad: `tests/test_complejidad_no_empeora.py` no puede empeorar.

## Documentación, GRC y BPM (siempre, en el mismo cambio)
- `CHANGELOG.md` (con «Avisos al actualizar» si hay algo que retire o rompa), la fila de `PENDIENTE.md`,
  [`docs/INVENTARIO_GRC_BPM.md`](docs/INVENTARIO_GRC_BPM.md), [`docs/BPM.md`](docs/BPM.md) y el documento del módulo.
- **UAT** ([`docs/uat/`](docs/uat/README.md)): todo cambio visible añade, cambia o retira sus casos en el fichero de su
  área y, si toca un flujo de negocio, su prueba extremo a extremo en `e2e/` (`python scripts/e2e.py`, copia aislada).
  Pantalla o permiso nuevo → `python scripts/uat_cobertura.py` (regenera la matriz rol × pantalla).
- **Manual** ([`docs/MANUAL.md`](docs/MANUAL.md)): un cambio visible actualiza su página de `/ayuda` (castellano y
  `python scripts/manual_traducir.py`) y, si cambia la pantalla de una captura, `python scripts/e2e.py --capturas`.
- En cada cambio revisar: auditoría, RGPD (datos personales, retención, bloqueo legal `app/db/bloqueo_legal.py`) y
  privilegios (guardas y permisos).

## Pruebas
- Mientras se trabaja **no se prueba nada** (ni los agentes): código, tests escritos y docs. Una sola prueba al final.
- Prueba final: `python scripts/probar_lo_tocado.py` (nivel 1: elige desde `git diff` los tests de pytest que usan lo
  cambiado, `vitest related`, los vigilantes de su ámbito, ruff, tsc y eslint; lo pasa en orden, nunca dos baterías a
  la vez, y repite solo lo fallado). `--e2e` (nivel 2, ~30 min) SOLO si cambia la entrada, el menú o
  qué pantallas ve cada rol; nunca por tamaño del encargo ni por una migración (esa se prueba subiéndola y bajándola). `--ver` dice qué pasaría.
- Antes medir RAM y elegir `-n` según memoria; una pasada, luego solo los fallados, y confirmación. Límite de tiempo y sin
  procesos colgados.
- La suite completa (incluido PostgreSQL con `./setup.sh test-postgres` y Docker vía setup) es el punto 62, al final.
