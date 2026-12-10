# PENDIENTE 55 [A4] — Testing y usabilidad/diseño (09-12-2026)

Parte A4 del PENDIENTE 55 (A1 rendimiento, A2 seguridad y arquitectura, A3 calidad, código muerto y deuda menor, A4
testing y usabilidad). Todo está **medido** con la orden que se indica. Commits `PENDIENTE 55 [A4]: …` en `main`.

Máquina de medida: 4 CPU, 15 GB de RAM, Python 3.12, `pytest -n 4`. La suite nunca se lanzó de golpe: 8 lotes de
~85 ficheros, uno detrás de otro, con `--junitxml` (tiempo por test), `--durations=0` y la RAM del árbol de procesos
muestreada cada 2 s (`/proc`). La medida «antes» se hizo con el árbol del commit `52a9ea1` (con mis cambios aún sin
aplicar apartados); la «después», en ``e616944``, que **incluye también** lo que A1, A2 y A3 subieron entre
medias (A1, por ejemplo, bajó el arranque de la app de 26,9 a 21,9 s y 1.061 a 827 MB por proceso). Por eso, para
lo que es atribuible a A4, la tabla 2 compara solo los ficheros tocados, con el mismo árbol de la app.

## 1. Recuentos antes y después (suite Python, `tests/` sin `tests/docker/`)

| Medida | Antes | Después |
|---|---:|---:|
| Ficheros de test | 681 | 691 (10 nuevos de otros puntos) |
| Tests | 8.919 | 8.377 |
| Suma de tiempos por test (CPU, s) | 8.281 | 2.857 (−65 %) |
| Reloj de la suite en 8 lotes con `-n 4` | 3.419 s (57 min) | 1.550 s (26 min, −55 %) |
| Pico de RAM (todos los procesos de un lote) | 7.246 MB | 6.147 MB |
| Pico de RAM de un proceso | 1.904 MB | 1.732 MB |
| Tests de 10 s o más | 192 | 14 |
| Ficheros que suman más de 60 s | 32 | 3 |
| Fallos (ajenos a A4, ver §6) | 56 | 61 |
| `assert hasattr/callable` | 26 | 15 (todos con motivo, §3.3) |
| Tests con skip permanente | 2 | 0 |
| Esperas de tiempo fijo en `tests/` sin `tests/docker/` (`time.sleep` + `asyncio.sleep` > 0) | 6 + 6 | 0 + 1 (§3.4) |

Mediana por fichero: 0,48 s por test (antes). El setup de la fixture `db` (autouse) tiene una mediana de 0,06 s.

## 2. Lo atribuible a A4, con el mismo árbol de la app

Ficheros tocados más los lentos que se arreglan sin tocarlos (33 ficheros; `-n 4`):

| | Antes | Después |
|---|---:|---:|
| Tests | 1.151 | 551 |
| Suma de tiempos (s) | 2.177 | 304 |
| Líneas de `app/` cubiertas por esos ficheros | 76.405 | 76.405 (0 perdidas, §5) |

| Fichero | Antes | Después | Por qué |
|---|---:|---:|---|
| `test_rendimiento_punto_41.py` (28) | 372 s | 44 s | broker en memoria (§3.1) |
| `test_miembros_de_enum_existen.py` (4) | 283 s | 44 s* | recorrido O(n) (§3.2) |
| `test_sd_avisos_y_sla.py` (37) | 199 s | 5 s | broker |
| `test_canales_tiempo_real_2026_11.py` (17) | 191 s | 6 s | broker |
| `test_chat_en_vivo_completo_2026_11_24.py` (12) | 188 s | 17 s | broker |
| `test_sd_uc_contratos_de_soporte.py` (9) | 141 s | 1,6 s | broker |
| `test_sd_correo_entrante.py` (15) | 128 s | 2,2 s | broker |
| `test_service_desk.py` (22) | 124 s | 5,8 s | broker |
| `test_tenant_filter_coverage.py` | 52 s, 591 tests | 0,2 s, 4 tests | repetido (§3.3) |

\* En solitario, 26,8 s los 4 tests; en paralelo cada proceso vuelve a leer `app/`.

## 3. Qué se ha corregido

### 3.1 Desproporcionados: lo que levantaban de más

- **Broker de Celery inexistente (el mayor).** Perfilado con `cProfile` un test de 16 s
  (`test_sd_aprobacion_catalogo::test_rechazar_pide_motivo_y_cancela_el_ticket`): 12,0 s en `time.sleep`, 16 llamadas
  de 0,75 s, desde `ticket_events._tras_confirmar` → `segundo_plano.enviar_tarea`: en pruebas no hay `REDIS_URL` y
  Celery reintentaba conectar con `amqp://localhost` en cada commit de un ticket. `tests/conftest.py::_broker_en_memoria`
  pone un cliente Celery con transporte `memory://`; se sigue ejerciendo `send_task`. El cuerpo real de `_celery` y la
  rama «sin broker» de `_tras_confirmar` quedan cubiertos por dos tests nuevos en
  `test_auditoria_2026_11_arquitectura_c4.py`. Nota para A1: en una instalación **sin** `REDIS_URL` (modo sin cola),
  la API pagaría la misma espera en cada cambio de ticket; en Docker siempre hay Redis.
- **bcrypt de las fixtures `*_token`.** Cada una hace un login real; setup mediano 0,46 s con token frente a 0,06 s sin
  él, en 2.439 tests. `conftest._memorizar_checkpw_de_prueba` comprueba el par contraseña/hash de prueba con bcrypt de
  verdad una vez y lo recuerda; cualquier otra contraseña o hash (contraseña mala, usuario inexistente) sigue pasando
  por bcrypt, y las rondas no se tocan. `test_45_un_usuario_inexistente_tambien_paga_un_bcrypt` sigue en verde.
- **`test_miembros_de_enum_existen.py`**: 239,5 s un solo test. Recorría el árbol AST de cada fichero una vez por cada
  enumerado (ficheros × enumerados × nodos). Ahora una pasada por fichero y los árboles se leen una vez por proceso
  (`functools.cache`). Mutación comprobada: un `TicketStatus.miembro_que_no_existe` en un fichero temporal de `app/`
  sigue haciendo fallar el test.
- Medido y **aceptado**: `gc.collect` del cierre de sesión de pytest (~10 s por proceso, una vez; es el detector de
  excepciones no lanzables) y la importación de `app.main` por proceso (~22 s tras A1).

### 3.2 Repetidos (mismo comportamiento probado dos veces)

Detección: cuerpo idéntico por AST (2 grupos) y misma llamada HTTP con el mismo código esperado en ficheros distintos
(57 firmas, revisadas a mano; la mayoría prueban cosas distintas con distinto escenario). Borrados solo los que otro
test ya cubría entero (mismo endpoint, mismo rol, y el superviviente comprueba más):

| Borrado | Lo cubre |
|---|---|
| `test_tenant_filter_coverage::test_cada_modelo_declara_como_se_le_filtra` (587 parametrizados) | `test_ningun_modelo_haria_lanzar_el_filtro_de_tenant`, que nombra a cada culpable |
| `test_v236_features`: 4 de nivel de log | `test_business_logic_v236::TestLogLevel*` (se le añade la aserción `INFO`) |
| `test_users::test_get_me` | `test_auth::test_get_me` |
| `test_dashboard::test_dashboard_kpis` | `test_dashboard_extended::test_kpis_admin` |
| `test_automations::test_automation_templates` | `test_automations_extended::test_automation_templates_structure` |
| `test_contracts::test_list_contracts` | `test_financial_core::test_list_contracts` (ahora comprueba también la lista vacía) |
| `test_business_logic_v238::test_list_exchange_rates` | `test_exchange_rates::test_list_rates` |
| `test_financial_core::test_profitability_employee_no_access_to_summary` | `test_profitability_extended::test_profitability_summary_requires_admin_or_pm` |

Frontend: 9 `it` repetidos módulo a módulo («mismas claves en X y ninguna vacía», «el chino no es una copia del
inglés») en `cmdbRiesgo`, `cmdbSoftware`, `sdMercado`, `clientesInternos`, `planificador`, `motorAnaliticoPantallas` y
`gestorDocumentalPantallas` pasan a **una** comprobación global en el vigilante (§4.1).

### 3.3 Sobrantes (`assert hasattr/callable`)

26 medidos (la fila decía 25). 11 fuera: solo probaban que algo existe y otro test lo usa de verdad
(`test_webhook_ssrf::test_validate_webhook_url_function_exists`, `test_simulation_rate::test_el_valor_por_defecto_es_configurable`,
`test_collaboration_ws_dispatch::test_el_endpoint_ya_no_es_una_funcion_gigante` —lo cubre `test_complejidad_no_empeora`
para todo `app/`—, y las líneas sueltas de `test_auditorias_f2`, `test_columnas_de_decision_de_producto`,
`test_adhoc_analytics`, `test_alm_integracion_fase4`, `test_duplicados_lote_b`); los dos `hasattr(q, "all")` de
`test_ticket_query_service` pasan a ejecutar la consulta y a comprobar que la del empleado lleva su acotado.

Quedan 15 con motivo: comprueban que la **configuración coincide con el código** (campos de `bloqueo_legal.TIPOS` en
el modelo: `test_certificaciones`, `test_auditorias_f0`; columnas de informes: `test_informes_unicos`; ajustes
declarados: `test_motor_analitico_f2`, `test_ia_local_vision_imagenes_p50`, `test_ajustes_declarados` ×2;
`organization_id` en los modelos del chat: `test_chat_del_portal_2026_11_24`), que cada adaptador cumple su interfaz
(`test_fusion_de_conocimiento_f4`, `test_gestor_documental_f5`, `test_flujos_comunes`), que la lista blanca del worker
resuelve (`test_seguridad_entrada_salida_2026_11_23`), las fases de `seed` y de SSO (`test_seed_fases`,
`test_sso_pkce_nonce`) y la precondición con mensaje de `test_superadmin_env_manda`.

### 3.4 Skips permanentes y esperas

- Los 2 skips permanentes estaban en `test_tickets_ia_por_tenant.py` (la línea base decía `test_abac_resources.py`):
  probaban el relleno de la migración 093, imposible desde la 208 (`sd_tickets.organization_id` NOT NULL). Borrados
  con su ayudante.
- `time.sleep` → reloj falso: cronómetro de imputaciones (antes 3 s dormidos y aserciones laxas «> 0 y < 1 h»; ahora
  avanza 90 min y comprueba 1,5 h exactas, y 135 min con 60 de pausa = 1,25 h) y almacén por empresa (la prueba se
  fecha un minuto antes en vez de dormir 1,1 s).
- `asyncio.sleep` fijos de `test_background_tasks.py` → espera por condición (`_hasta_que`, tope 2 s). Queda 1
  `asyncio.sleep(0.01)` en `test_multitenant_abiertos_2026_11_29.py:341`: es el cuerpo de un bucle simulado que el
  test cancela, no una espera.
- `tests/docker/` (emuladores): sus `time.sleep` son sondeos de disponibilidad de un servicio externo con tope; se
  quedan.
- Vitest: 2 esperas de 50 ms en `selectorDeEmpresaDePlataforma.test.tsx` que comprueban que algo **no** ocurre tras
  varios 409; se quedan con motivo (no hay condición que esperar).

### 3.5 Fixtures de `conftest`

`db` (autouse, por test) ya estaba optimizada en auditorías anteriores (esquema una vez, `DELETE` en vez de
`create_all`, hash de prueba una vez): 0,06 s de mediana. Medido: 81 ficheros (440 tests) no usan la base; saltarse
la fixture en ellos ahorraría ~26 s de CPU en toda la suite y añadiría una marca que mantener: no compensa. Lo pesado
eran el broker y bcrypt (§3.1).

## 4. Frontend

### 4.1 Vitest

Medido en 4 lotes de ~38 ficheros (`npx vitest run --reporter=json`, nunca la suite de golpe): **154 ficheros,
1.373 tests, ~2 min de reloj** (28 + 27 + 32 + 30 s), 56 s sumando la duración de cada fichero. Los más lentos son
vigilantes que lanzan scripts (`i18nVigilanteDeClaves` 10 s, `ritmoDePagina` 6,3 s); ningún test de componente pasa
de 1,5 s. Retirados 9 `it` repetidos (§3.2). Fallan 2, ajenos y previos: `configuracionUnica.test.ts` («cada rol ve
solo lo que el backend le deja usar» y «las rutas de antes redirigen…», también sin los cambios de A4).
`sinIdsALaVista` fallaba por la referencia del registro en los errores 500, que el usuario añadió a propósito hoy
(`de1ddc9`): queda marcada con `sin-ids-ok:` y su motivo.

- `npm run check:i18n` estaba roto: daba 1.690 claves «sin traducir» en los tres idiomas porque buscaba las claves
  anidadas (`legible.tipo.report`) como planas. Reescrito como vigilante global: claves que faltan o sobran en en/zh,
  textos vacíos en cualquier idioma y chino idéntico al inglés con cupo que solo baja (118 medidos: Teams, SharePoint,
  GitHub…). Entra en la suite (`i18nVigilanteDeClaves.test.ts`) en lugar de `check_i18n_coverage` (que solo miraba
  las que faltan).
- `check:i18n:no-new-debt` (`check:i18n:ci`) reventaba desde que A1 cargó el castellano bajo demanda
  (`getAllKeys()` sin diccionario) y comparaba contra `i18n_baseline.json` del 29-04 (8 idiomas). Retirados; los dos
  scripts npm apuntan a `check_i18n`. `.github/agents/nexus.agent.md` actualizado.

### 4.2 Usabilidad y diseño

| Comprobación | Medida | Resultado |
|---|---|---|
| Kit de componentes (`kit-pendientes.json`, `kit-migracion-plan.md`) | todas las reglas (ESLint `contec/*`, CSS, campos, avisos, cabeceras, modales, tarjetas, valores, iconos y botones, estados) | 0 incumplimientos en 0 ficheros |
| Textos es/en/zh | `check:i18n` | 28.357 claves en los tres, 0 faltan, 0 sobran, 0 vacías, 118 zh = en (nombres propios) |
| Literales fuera de `t()` | `check:i18n:literales`, `check:i18n:traducido` | 0 nuevos; lista blanca 48 |
| Variables y duplicados | `check:i18n:variables`, `check:i18n:dup` | cuadran; 0 duplicadas |
| Accesibilidad (ESLint `jsx-a11y`, 1.077 ficheros) | `npm run lint:a11y:report` | 0 hallazgos |
| Identificadores en pantalla | `sinIdsALaVista.test.ts` y `tests/test_sin_ids_a_la_vista.py` | vigilantes en verde (14/14 en vitest tras marcar la referencia de error del usuario); el recorrido (§4.3) no encontró ningún UUID en 189 pantallas |
| Tema claro/oscuro y colores | `appearance.test.tsx`, `reglaEstiloSoloVariables.test.ts`, regla `colorSinToken` del kit | en verde; muestra de 6 pantallas en claro (proyectos, Service Desk, ajustes, tareas, clientes, facturas) y las 189 en oscuro sin colores fuera de token a la vista |
| Estados de error | `.catch(() => …)` silenciosos en `src/` | 0 `catch {}` vacíos; 21 `.catch` silenciosos, todos en tareas de fondo (marcar leído, sincronización sin conexión, sondeo del cronómetro) con su comentario; ninguno esconde un error de una pantalla |
| Estados vacíos | `EmptyState` del kit y su vigilante (`estados` en `kit-pendientes.json`) | 0 incumplimientos |

### 4.3 Recorrido de pantallas con la aplicación levantada

`./setup.sh dev demo` con `CONTECFLOW_INFRA_DOCKER=0` (PostgreSQL 16 y Redis del sistema: Docker Hub devolvía 429 a
la descarga de imágenes) y Playwright como superadmin con empresa elegida (la ventana de «Ver los datos de una
empresa»). **189 rutas** (las 100 del menú y las secciones de Configuración), en castellano y tema oscuro, mirando en
cada una el texto visible y la consola:

| Comprobación | Resultado |
|---|---|
| UUID a la vista | 0 |
| Claves i18n sin resolver (cualquiera de las 28.357 de `es` pintada tal cual) | 0 |
| `undefined`, `NaN`, `null`, `[object Object]` | 0 |
| Errores de consola y respuestas 5xx | 0 |
| Avisos de error | 1, esperado: `/approvals/decide` sin token («El enlace no es válido: le falta el token») |
| Carga lenta (más de 30 s hasta red en reposo) | 2: `/finance-dashboard` y `/support-dashboard`, con la suite de cobertura en marcha en la misma máquina; pintan con esqueletos mientras llegan las cifras del catálogo |

Lo que se vio en las capturas y se arregló **en el kit y su vigilante**:

- **Etiquetas de campo distintas en el mismo formulario** (login: «USERNAME OR EMAIL» y «Password»). 16 etiquetas hechas
  a mano con clase propia en 14 pantallas; 11 sin mayúsculas, con peso 600 o 700 y la del login en `--text-3`. Todas
  pasan a la etiqueta del kit, se borra el CSS que queda sin uso (8 reglas) y `campoConEtiquetaPropia` caza ahora la
  `<label htmlFor>` que apunta a un control del kit aunque no sean hermanos (mutación comprobada en el login).
- **Importes sin moneda** en el panel financiero («COSTES 68.252»): `fmtCur` de `DashKit` llamaba a `fmtCurrency` sin
  moneda. Fuera `fmtCur`; el panel usa `useFormatoMoneda()` («72 €»).
- **Cabeceras de tabla**: «Acciones» en minúsculas junto a «TOTAL» (facturas, contratos, subcontratistas). Nueva
  `CabeceraSinOrden` en el kit, con la letra de `SortableTH`.
- El vigilante del kit tenía 3 incumplimientos nuevos de otros puntos: el aviso de versión nueva enlazaba a
  Configuración a mano (ahora `AvisoDeConfiguracion`, que sin permiso no enseña el enlace), un icono fuera de la escala
  y un modal `xl` en el marketplace. Y el vigilante de emojis rechazaba un `↔` de zonas y conductos.

Medido y **no cambiado**, con motivo:

- ~~65 llamadas a `fmtCurrency` sin moneda en otras pantallas (pipeline, cambios, ALM…): un test fija a propósito que
  sin moneda no se pinta símbolo, porque con datos en varias monedas el de la empresa podría ser falso. Hay que darles la
  moneda del dato pantalla a pantalla; queda para la prueba general o para quien toque cada pantalla.~~
  **Resuelto (10-12-2026, PENDIENTE 70):** medidas 69 de 107 → 0. `fmtCurrency(n, moneda)` exige la moneda; cada
  pantalla da la del registro o, si no la trae, la de la empresa de forma explícita; las sumas de varias filas van por
  moneda (`fmtSumaPorMoneda`); el servidor manda la moneda de licencias, renovaciones y licencias/contratos del
  cliente. Vigilante `src/__tests__/importesConMoneda.test.ts`; el test que fijaba «sin símbolo» exige ahora el símbolo.
- Las migas de la barra superior se recortan («Proyectos y pl… › Spr…») a 1440 px: lo decidió el PENDIENTE 48 al ver
  que, sin recorte, la ruta se pintaba debajo del buscador; el título completo está en la cabecera de la página.

## 5. Cobertura

- **Lo afectado** (los 33 ficheros de §2 más los ficheros de los tests supervivientes): 76.405 líneas de `app/`
  cubiertas antes; después, las mismas. Las 27 que se perdían al principio (la rama del `_celery` real, la de «sin
  broker» y la de contratos sin proyecto) se recuperaron con tests explícitos, no devolviendo los repetidos.
- **Suite entera** (umbral, decisión del usuario): backend **78 %** de líneas (194.702; modelos 99,4 %, API 79,1 %), frontend **16,1 %** (51.369; páginas 9,8 %). Cobertura de líneas por lotes con `--cov-append` (pytest) y fusión de los cuatro `coverage-final.json` de vitest. Propuesta en [`../DECISIONES.md`](../DECISIONES.md) §10,
  **pendiente de confirmar**.

## 6. Fallos vistos que no son de A4

56 fallos en la medida «antes» y 61 en la «después», todos en vigilantes y tests que tocan otros puntos en
curso (rutas, guardas, GRC/BPM, complejidad, `except` silenciosos, frases fijas, consultas por ruta…). Ninguno en un
fichero tocado por A4. Lista completa: §7. Los 4 de `test_complejidad_no_empeora.py` eran del entorno (faltaba `ruff`,
que viene en `requirements-release`): instalado `ruff==0.17.6`, el vigilante pasa 4/4. Se resuelven en sus puntos y en la prueba general (62).

## 7. Lista de fallos ajenos (medida «después»)

- `test_abac_coverage :: test_every_api_prefix_is_covered_or_exempt`
- `test_ai_tools_agnostico :: test_un_proveedor_desconocido_no_soporta_nada`
- `test_ajustes_por_empresa_2026_11 :: test_conflictos_de_reservas_con_la_jornada_de_la_empresa`
- `test_alembic_schema_parity :: test_alembic_upgrade_head_crea_todas_las_tablas_de_los_modelos`
- `test_auditoria_2026_11_22_ronda2_nucleo :: test_revisiones_destructivas_marcadas`
- `test_auditoria_2026_11_arquitectura_c2 :: test_37_worker_sin_logica_de_negocio_ni_errores_tragados`
- `test_auditoria_2026_11_arquitectura_c4 :: test_core_y_db_no_importan_servicios_al_cargarse`
- `test_auditoria_2026_11_arquitectura_c4 :: test_ningun_import_dentro_de_una_funcion_esconde_un_ciclo`
- `test_auditoria_2026_11_arquitectura_c4 :: test_sin_esperas_de_red_escritas_en_el_codigo`
- `test_ausencias_reglas :: test_cupo_al_aprobar_gana_quien_se_aprueba_antes`
- `test_ausencias_reglas :: test_el_cupo_cuenta_las_ausencias_que_ya_existian_y_es_idempotente`
- `test_cmdb_gcp_2026_12_09 :: test_descubre_todas_las_paginas_y_reintenta_el_429`
- `test_complejidad_no_empeora :: test_la_foto_sigue_siendo_la_de_la_lista`
- `test_complejidad_no_empeora :: test_los_totales_registrados_cuadran`
- `test_complejidad_no_empeora :: test_ninguna_conocida_ha_empeorado`
- `test_complejidad_no_empeora :: test_ninguna_funcion_nueva_por_encima_del_umbral`
- `test_docker_stack :: test_las_urls_internas_no_usan_localhost`
- `test_docker_stack :: test_solo_existe_un_compose`
- `test_errores_sin_codigo :: test_cada_codigo_lanzado_esta_en_el_catalogo`
- `test_evm_cartera_sprints_exportar_2026_11 :: test_EL_HALLAZGO_hr_exporta_las_horas_de_todos_y_el_empleado_las_suyas`
- `test_evm_cartera_sprints_exportar_2026_11 :: test_EL_HALLAZGO_los_importes_de_proyectos_son_de_admin`
- `test_guardas_de_rol :: test_el_reparto_de_exenciones_no_cambia_en_silencio`
- `test_guardas_de_rol :: test_ninguna_ruta_de_escritura_se_queda_sin_control`
- `test_incidencias_usuarios_2026_11_23 :: test_9_EL_HALLAZGO_guardar_azure_ad_no_da_500`
- `test_incident_assignment_ml :: test_assignment_stats`
- `test_informes_unicos :: test_la_identidad_de_sistema_no_es_una_persona_y_tiene_lo_minimo`
- `test_ip_de_accesos_externos :: test_migracion_260_unica_cabeza_autonoma_y_aditiva`
- `test_migracion_200_esquema_pendiente :: test_la_200_sube_baja_y_vuelve_a_subir_sin_perder_datos`
- `test_migracion_201_cadena_y_cronometro :: test_la_201_cierra_duplicados_y_va_y_vuelve`
- `test_motor_analitico_f5 :: test_el_data_explorer_se_retiro_y_redirige`
- `test_motor_de_politicas :: test_importe_se_compara_tras_convertir_la_moneda_y_sin_tipo_queda_indeterminado`
- `test_multitenant_abiertos_2026_11_29 :: test_el_tenant_declarado_por_la_empresa_manda`
- `test_organization_tenant_isolation :: test_every_route_taking_a_client_org_id_is_reviewed`
- `test_readme_ajustes_completo :: test_cada_campo_de_settings_tiene_fila_y_el_encabezado_dice_cuantos`
- `test_rendimiento_punto_60 :: test_la_ruta_no_crece_con_los_datos[ficha_de_proyecto]`
- `test_revision_de_privilegios_2026_12_09 :: test_todo_clasificado_con_motivo[aprobaciones_sin_sod]`
- `test_revision_de_privilegios_2026_12_09 :: test_todo_clasificado_con_motivo[escrituras_sin_capacidad]`
- `test_revision_de_privilegios_2026_12_09 :: test_todo_clasificado_con_motivo[lecturas_sensibles]`
- `test_revision_grc_2026_11_16 :: test_EL_HALLAZGO_el_informe_cuenta_las_solicitudes_vencidas_de_bi`
- `test_revision_grc_2026_11_16 :: test_rgpd_se_puede_rechazar_con_motivo`
- `test_revision_grc_2026_11_16 :: test_sod_check_dice_que_reglas_no_puede_evaluar`
- `test_rgpd_2026_11 :: test_EL_HALLAZGO_el_borrado_no_deja_rastro_del_interesado`
- `test_ronda2_transversal_2026_11_23 :: test_cada_proveedor_de_credenciales_tiene_prueba`
- `test_route_auth_coverage :: test_every_api_route_declares_auth_as_dependency_or_is_explicitly_public`
- `test_rutas_del_frontend :: test_EL_ESTRUCTURAL_no_aparecen_llamadas_nuevas_a_rutas_inexistentes`
- `test_rutas_del_frontend :: test_la_cifra_conocida_no_esta_desfasada_a_la_baja`
- `test_seguridad_de_cuentas_2026_11_23 :: test_historial_impide_reutilizar`
- `test_seguridad_entrada_salida_2026_11_23 :: test_la_ip_conectada_se_comprueba_aunque_la_url_haya_pasado`
- `test_seguridad_entrada_salida_2026_11_23 :: test_nadie_nuevo_llama_a_httpx_sin_el_guardia`
- `test_sin_commits_en_la_api :: test_ningun_commit_en_la_capa_api`
- `test_sin_except_silenciosos :: test_ningun_except_amplio_silencioso`
- `test_sin_hardcode :: test_sin_idioma_de_respaldo_literal`
- `test_sin_ids_a_la_vista :: test_textos_de_salida_sin_huecos_de_id[services/textos_de_salida_respuestas.py]`
- `test_sin_producto_de_origen :: test_el_gestor_documental_externo_no_aparece_en_ningun_sitio`
- `test_tenant_filter_fail_closed :: test_organization_es_el_unico_modelo_exento`
- `test_textos_de_salida_sin_frases_fijas :: test_ninguna_frase_fija_en_castellano_devuelta_a_la_persona`
- `test_ticket_a_pr_gitlab :: test_migracion_300_cabeza_unica`
- `test_tope_de_consultas_por_ruta :: test_ninguna_ruta_get_pasa_del_tope_de_consultas`
- `test_unicos_por_organizacion :: test_EL_ESTRUCTURAL_ningun_unico_global_sin_motivo_en_una_tabla_con_organizacion`
- `test_vigilantes_grc_bpm_2026_11_30 :: test_cada_modulo_de_la_api_tiene_proceso_bpm_o_motivo`
- `test_vigilantes_grc_bpm_2026_11_30 :: test_cada_purga_por_antiguedad_respeta_un_tipo_de_bloqueo_legal_o_tiene_motivo`
