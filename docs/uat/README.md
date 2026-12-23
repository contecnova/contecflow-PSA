# UAT completo de contecflow

Prueba de aceptación de **toda** la aplicación, paso a paso, por áreas, roles y seguridad. Sirve para demostrar y comprobar
que todo funciona antes de una entrega o de una actualización. Es un documento vivo: **cada cambio de la aplicación
actualiza aquí sus casos en el mismo commit** (regla en `CLAUDE.md`).

## Índice

| Fichero | Qué cubre |
|---|---|
| [00_preparacion.md](00_preparacion.md) | Entorno, datos de la demo, usuarios por rol, cómo ejecutar y registrar |
| [01_roles_y_accesos.md](01_roles_y_accesos.md) | Matriz rol × pantalla y casos de acceso permitido y denegado |
| [02_seguridad.md](02_seguridad.md) | Autenticación, sesiones, MFA, multiempresa, RLS, CSRF, límites, auditoría HMAC, RGPD, bloqueo legal |
| [03_transversales.md](03_transversales.md) | Idiomas es/en/zh, tema claro/oscuro, accesibilidad, rendimiento, móvil, errores, diseño estándar |
| [10_entrada_y_cuenta.md](10_entrada_y_cuenta.md) | Entrada, contraseña, MFA, SSO, perfil, empresa activa, avisos, búsqueda global |
| [11_mi_trabajo.md](11_mi_trabajo.md) | Mi día, bandeja, tareas, tiempo, reuniones, cuaderno, PIR, cuentas, ausencias, horas extra, documentos, gastos, aprobaciones, equipos, mi departamento |
| [12_proyectos.md](12_proyectos.md) | Portfolio, proyectos, lecciones, sprints, RACI, UAT, Gantt, épicas, entregables, cambios, firma, demanda, riesgos, dependencias, git, wiki |
| [13_equipo_y_personas.md](13_equipo_y_personas.md) | Capacidad, recursos, planificación, previsión, habilidades, organigrama, OKR, evaluaciones, formación |
| [14_clientes_y_finanzas.md](14_clientes_y_finanzas.md) | CRM, pipeline, contratos, facturación, hitos, rentabilidad, ingresos, presupuestos, subcontratas, clientes internos, escenarios, NPS |
| [15_soporte_itsm.md](15_soporte_itsm.md) | Service desk, CMDB, licencias y activos, altas y bajas, panel del agente |
| [16_analitica_bi.md](16_analitica_bi.md) | Ejecutivo, preguntar a los datos, métricas, capa semántica, informes, predicciones, alertas, EVM, exportaciones, gobierno del dato |
| [17_auditorias_y_cumplimiento.md](17_auditorias_y_cumplimiento.md) | Auditorías, formularios, certificaciones |
| [18_ia_y_automatizacion.md](18_ia_y_automatizacion.md) | NexusAgent, Oracle, asignación por IA, automatizaciones, BPM |
| [19_configuracion.md](19_configuracion.md) | Todas las secciones de Ajustes |
| [20_portales_externos.md](20_portales_externos.md) | Portal de clientes (8 idiomas), proveedores, subcontratas, formularios públicos |
| [21_plataforma_superadmin.md](21_plataforma_superadmin.md) | Empresas, actualizaciones, ajustes de instalación |
| [22_integraciones_y_api.md](22_integraciones_y_api.md) | Claves de API, OAuth, webhooks, MCP, SCIM, conectores, ticket→PR |
| [23_trabajos_de_fondo.md](23_trabajos_de_fondo.md) | Tareas programadas (Celery/beat), correos, recordatorios, retención |
| [99_registro_de_ejecucion.md](99_registro_de_ejecucion.md) | Plantilla para registrar una pasada completa |

## Formato de un caso

Cada caso lleva un identificador estable `UAT-<ÁREA>-<NNN>` que **nunca se reutiliza** (si un caso deja de aplicar se
marca *Retirado DD-MM-AAAA* y se deja). Áreas: `PRE`, `ROL`, `SEG`, `TRV`, `ENT`, `MIT`, `PRY`, `EQU`, `CLI`, `SOP`, `BI`,
`AUD`, `IA`, `CFG`, `POR`, `PLA`, `API`, `FON`.

```markdown
### UAT-MIT-012 · Enviar un gasto con política que exige justificante
- **Ruta:** `/expenses` · **Rol:** employee (luis.vega) · **Tipo:** funcional | negativo | seguridad | auditoría | i18n | rendimiento
- **Precondición:** política de gastos de la demo activa; sin gastos en borrador.
- **Pasos:**
  1. Pulsar «Nuevo gasto».
  2. …
- **Esperado:**
  - El gasto queda «Pendiente de aprobación» y aparece en la bandeja de aprobaciones de su responsable.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción y el usuario.
- **Resultado:** ☐ OK ☐ KO — notas:
```

Reglas de redacción:

- Pasos que una persona sin conocimientos técnicos pueda seguir: textos de botones y menús como aparecen en pantalla
  (en castellano), nunca nombres de componentes ni de tablas.
- Cada funcionalidad tiene al menos: un caso **funcional** (camino feliz), uno **negativo** (validación o error) y, si
  cambia datos, la comprobación de **auditoría**. Si tiene permisos propios, un caso de **acceso denegado** por rol.
- El esperado debe ser comprobable mirando la pantalla (o la exportación de auditoría), sin acceso a la base.
- **Nunca** debe verse en pantalla un UUID, un id interno ni un nombre técnico: si se ve, el caso es KO.

## Pruebas automáticas extremo a extremo

`python scripts/e2e.py` ejecuta los **flujos completos de negocio** de `e2e/` en un navegador real (Chromium con
Playwright), con varias personas y roles a la vez (p. ej. el empleado pide, el responsable aprueba y el empleado ve el
resultado). No son pruebas unitarias: cada flujo recorre la aplicación como lo haría la gente.

- **Aislada**: el script crea su propio PostgreSQL de usar y tirar, la API y la web en puertos libres, siembra la demo
  y lo borra todo al terminar. Nunca toca la base, el Redis ni los ficheros de la aplicación real. La API entra con el
  rol de aplicación sin privilegios, así que el aislamiento entre empresas (RLS) actúa de verdad.
- **Unida al UAT**: cada flujo declara los casos que comprueba (`@pytest.mark.uat("UAT-MIT-012", …)`). El informe
  `e2e/resultados/ultima_pasada.md` (fuera de git) dice qué casos quedaron comprobados, cuáles fallaron y los errores de
  consola o respuestas 5xx vistos durante el flujo.
- **Opciones**: `--ver` (navegador visible y a cámara lenta), `--historia` (con los 10 años de datos), y cualquier
  opción de pytest (`-k gastos`, `-x`).
- **En teléfono** (PENDIENTE 143, 22-12-2026): `--movil` pasa los mismos flujos en 360×740 táctil (los recorridos
  del manual, `test_2*`, se quedan en escritorio); informe en `e2e/resultados/ultima_pasada_movil.md`. Casos
  UAT-TRV-080 a 082 en [03_transversales.md](03_transversales.md).
- **Flujos nuevos**: un fichero `e2e/test_NN_<flujo>.py` por flujo de negocio, con `como("employee")` para abrir el
  navegador ya dentro con una persona y `api("pm")` para preparar o comprobar datos por la API. Cada flujo crea sus
  propios datos (nombres con un sufijo único) y no depende del orden ni de otros flujos.
- **Recorridos de muchas pantallas** (PENDIENTE 95c, 21-12-2026): `ir(page, ruta)` de `e2e/conftest.py` va de pantalla
  en pantalla con el enrutador, como el menú, sin recargar la aplicación (con Vite, recargar baja otra vez todo el
  código y era casi todo el tiempo de `test_01` y `test_21`), y `esperar_quietud(page)` espera a que no haya peticiones
  en vuelo durante 300 ms (tope 8 s) en lugar de `networkidle`. `ir(..., recargar=True)` entra con recarga completa
  (rutas con consulta, o tras pasos o un error que dejan la pantalla tocada). La cobertura no cambia: cada rol sigue
  abriendo todas las pantallas sin parámetros de la matriz.

Flujos que hay hoy (15-12-2026):

| Fichero | Flujo | Personas | Casos |
|---|---|---|---|
| `test_00_entrada.py` | Cada rol entra y llega a su página de inicio; contraseña mala | todas | UAT-ROL-005, UAT-SEG-001 |
| `test_01_accesos_por_rol.py` | Cada rol recorre todas las pantallas: abre lo suyo y recibe «Acceso denegado» en lo ajeno | dirección (admin), pm, hr, employee | UAT-ROL-002, UAT-ROL-003 |
| `test_10_flujo_ausencias.py` | Pedir unas vacaciones → no se autoaprueban → RR. HH. las aprueba en «Por decidir» → «Aprobada»; RR. HH. tampoco aprueba las suyas | employee, hr | UAT-MIT-143, UAT-MIT-150 |
| `test_11_flujo_gasto_con_aprobacion.py` | Registrar y enviar un gasto → la PM lo revisa en su ficha (qué se aprueba y circuito) y lo aprueba con nota → aprobado | employee, pm | UAT-MIT-206, UAT-MIT-247, UAT-MIT-218 |
| `test_12_flujo_oportunidad_a_cobro.py` | Oportunidad ganada → proyecto y contrato → horas imputadas y aprobadas por otra persona → factura (sin facturar dos veces) → cobro parcial y total | pm, employee | UAT-CLI-058, UAT-CLI-063, UAT-CLI-068, UAT-CLI-076, UAT-CLI-077, UAT-CLI-078, UAT-CLI-086 |
| `test_13_flujo_ticket_de_cliente.py` | Un cliente abre una incidencia en su portal → el equipo la atiende (nota interna que el cliente no ve) → resuelta → valoración y cierre | cliente, pm | UAT-POR-045, UAT-SOP-005, UAT-SOP-014, UAT-SOP-017 |
| `test_14_flujo_demanda_a_cartera.py` | Una persona propone una iniciativa → la PMO la evalúa → dirección la aprueba → queda en Cartera. Comprueba además que solo la ven quien la pidió y quien interviene (15-12-2026) | direccion, employee, employee2, pm | UAT-PRY-067, UAT-PRY-068, UAT-PRY-069, UAT-PRY-070 |
| `test_15_flujo_auditoria_con_hallazgo.py` | Auditoría con formulario propio → no conformidad mayor → acción correctiva verificada por otra persona → cierre favorable; antes, la empresa cambia sus reglas | dirección, employee, employee2 | UAT-AUD-003, UAT-AUD-006, UAT-AUD-008, UAT-AUD-022, UAT-AUD-024, UAT-AUD-041, UAT-AUD-066 |
| `test_16_flujo_documento_con_permisos.py` | Carpeta reservada con un PDF → nadie más la ve → lectura a una persona, que no puede cambiar ni compartir → se retira y deja de verlo | pm, employee | UAT-MIT-171, UAT-MIT-175, UAT-MIT-177, UAT-MIT-178, UAT-MIT-180 |
| `test_20_manual_oportunidad_a_cobro.py` | El manual «De la oportunidad al cobro», botón a botón por la pantalla, sin preparar nada por la API. Con `--capturas`, en es/en/zh y guardando las imágenes del manual | pm, employee | UAT-CLI-058, UAT-CLI-063, UAT-CLI-068, UAT-CLI-076, UAT-CLI-077, UAT-MIT-050 |
| `test_17_flujo_proceso.py` | La PM publica y arranca un proceso → quien toca lo completa desde su ficha → sigue con la PM y termina; quien no interviene no lo ve | pm, employee, employee2 | UAT-MIT-013, UAT-MIT-248, UAT-IA-064, UAT-IA-068, UAT-IA-069, UAT-IA-070 |

## Cómo se mantiene al día

1. Cada cambio de la aplicación añade, cambia o retira sus casos en el fichero del área, en el mismo commit, y lo anota
   en `CHANGELOG.md`.
2. Pantalla nueva → casos nuevos + fila en la matriz de [01_roles_y_accesos.md](01_roles_y_accesos.md).
3. Permiso o capacidad nueva → caso de acceso denegado.
4. Ajuste nuevo → caso en [19_configuracion.md](19_configuracion.md) si cambia el comportamiento visible.
5. Flujo de negocio nuevo o cambiado → su prueba en `e2e/` (o la que ya lo recorre, ajustada).
6. Cobertura: `python scripts/uat_cobertura.py` cruza las rutas de `frontend/src/App.tsx` con las rutas citadas en los
   casos y lista las que no tienen ninguno. No es un test ni bloquea nada; se mira antes de una entrega.
