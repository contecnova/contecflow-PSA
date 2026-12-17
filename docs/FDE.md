# Contecflow para FDE (forward deployed engineers)

**Módulo `fde`** · fila **75** de [`PENDIENTE.md`](auditoria/PENDIENTE.md) · migración **313** · 13-12-2026.
Diseño original (encargo del usuario «que todos mis desarrolladores se transformen en FDE»): este documento, que
sustituye a la propuesta `docs/propuestas/FDE.md`.

## 0. Qué es y qué añade

Un FDE trabaja dentro del cliente: despliega y adapta el producto, conecta sus datos, demuestra el valor y devuelve al
producto lo que aprende en campo. Contecflow ya tenía casi todo (proyectos, UAT, portal, Git, integraciones, service
desk, horas, gastos, rentabilidad, competencias, formación, evaluaciones, calendario). Lo que faltaba es el **eje de la
cuenta desplegada**: todo se veía por proyecto o por departamento. El módulo lo añade **reutilizando** lo que hay:

| Pieza | Qué es | Reutiliza |
|---|---|---|
| Perfil FDE y «Mis cuentas» (`/fde`) | Capacidades `fde.trabajo` y `fde.gestionar`, asignaciones FDE ↔ cliente y una tarjeta por cuenta | permisos, roles personalizados y menú por rol |
| Despliegues | Ficha por cliente y entorno con runbook, integraciones e historial | `GitDeployment`, cadena de auditoría, hub de integraciones, KB, PAM |
| Salud de la cuenta | Cálculo sin tabla, semáforo y alerta al pasar a rojo | `customer_health_service`, `umbrales`, `AlertEngine` |
| Valor entregado | Resultados comprometidos con mediciones e indicadores (ROI) | rentabilidad (`margen_en_bloque`), contactos del cliente |
| Del campo al producto | Peticiones de campo agrupadas en necesidades con peso; épica al aceptar; parches por cliente | `FeatureRequest`, `Epic`, tareas y PR |
| Activos reutilizables | Catálogo de piezas con usos por cliente y despliegue | — |
| Incorporación de datos | Fuentes del cliente por fases, con firma del cliente | contactos del cliente, cadena |
| Agenda de campo | Estancias en cliente; calendario, gastos y ausencias | `CalendarPage`, `expenses.trip`, ausencias |
| Carrera FDE | Competencias, ruta formativa, plantilla de evaluación y rol «FDE» con menú reducido | `skills`, Training, `ReviewCycle`, `CustomRole`, `menu.por_defecto` |

## 1. Datos (migración 313)

Diez tablas, todas con `organization_id`, RLS (la aplica `alembic/env.py`), índices `ix_<tabla>_<col>` y `downgrade`
probado ida y vuelta en PostgreSQL 16:

| Tabla | Contenido | Código |
|---|---|---|
| `fde_asignaciones` | usuario, cliente, papel `lider/fde/apoyo`, desde/hasta | — |
| `cliente_despliegues` | cliente, nombre, entorno `dev/pre/pro/otro`, alojamiento `nube_propia/nube_cliente/local`, región, versión, URL, estado `activo/degradado/caido/retirado`, responsable, `configuracion` (JSON sin secretos), `credenciales_ref` (solo referencia al PAM), repositorio y entorno de Git, integraciones, runbook (markdown o artículo de KB) | `DSP-` |
| `valor_resultados` / `valor_mediciones` | indicador, unidad, partida, objetivo, fecha, estado, responsable del cliente (contacto), ahorro anual (`Money`), publicado en el portal / medición con fecha, valor y fuente `manual/bi/integracion` | `VAL-` |
| `necesidades_de_producto` / `necesidad_peticiones` | necesidad con urgencia, estado y épica; N:M con `feature_requests` | `NEC-` |
| `activos_reutilizables` / `activo_usos` | tipo `conector/script/transformacion/plantilla_despliegue/prompt/cuadro_bi/otro`, estado `borrador/validado/obsoleto`; uso por cliente o despliegue con versión | `ACT-` |
| `incorporacion_fuentes` | fuente del cliente, responsable del cliente, despliegue y `fases` (`acceso_pedido` → `acceso_concedido` → `conectada` → `calidad_revisada` → `mapeo_hecho` → `validada_por`) | `FUE-` |
| `estancias_en_cliente` | usuario, cliente, desde/hasta, modalidad `in_situ/remoto`, ubicación, notas | `EST-` |

Columnas nuevas en tablas existentes: `feature_requests.origen` (`portal` por defecto, `campo`), `tasks.solo_para_cliente`
y `git_pull_requests.solo_para_cliente` (deuda de *fork*).

**No hay tablas de historial**: los cambios de versión de un despliegue (acción `DEPLOY`), las fases de incorporación
(`PHASE`), las decisiones de necesidades y la foto mensual de salud (`FDE_SALUD`, recurso `fde_salud`) van a la cadena
HMAC `audit_logs`. Los códigos salen de `numbering.siguiente_codigo` (entidades `fde_*`); las peticiones de campo usan
el mismo `FR-` que las del portal.

Fichas enlazables (documentos del gestor): `fde_despliegue` (documento de arquitectura), `fde_valor` (evidencia),
`fde_necesidad`, `fde_activo` y `fde_incorporacion`.

## 2. Servicios y API

Servicios en `app/services/fde/` (`comun`, `cuentas`, `salud`, `valor`, `despliegues`, `campo`, `activos`,
`incorporacion`, `estancias`, `carrera`); esquemas en `app/schemas/fde.py` (`extra="forbid"`, `max_length`, dinero en
`Dinero`); API en `app/api/v1/endpoints/fde.py` bajo `/api/v1/fde` (39 rutas: 14 de lectura y 25 de escritura).

**Escritorio en caché** (13-12-2026, PENDIENTE 78): `cuentas.mis_cuentas` va en la caché común (`fde.cuentas`, clave con
empresa, persona y «todas»; TTL `CACHE_COMPARTIDA_TTL_S`); cualquier escritura en las tablas FDE o en clientes la
invalida para la empresa al confirmar (`app/core/invalidacion_por_tablas.py`). Mismo JSON que sin caché.

**Acceso a una cuenta** (`comun.exigir_cuenta`): con `fde.gestionar`, todas; si no, solo los clientes con asignación
vigente (si no, 403 `fde_sin_acceso_cuenta`).

| Rutas | Capacidad |
|---|---|
| `GET /cuentas`, `GET /cuentas/{client_id}/salud`, `/despliegues*`, `/valor*`, `GET|POST /peticiones`, `GET /necesidades`, `/parches*`, `/activos*`, `/incorporacion*`, `/estancias*`, `GET /carrera` | `fde.trabajo` (internos) |
| `/asignaciones*`, `POST|PATCH /necesidades`, quitar petición, `POST /necesidades/{codigo}/decision`, `POST /perfil/preparar` | `fde.gestionar` (dirección y PM) |

Además, en el servicio: validar u obsoleto un activo exige gestión; el rol «FDE» y su menú (al preparar el perfil)
exigen `org.administrar`; una estancia solo la cambian su dueño o gestión.

### 2.1 Despliegues
- **Credenciales solo por PAM**: `credenciales_ref` es una referencia (`pam:…`, `vault:…`) validada por expresión; si
  parece un secreto (`password=`, `token=`, claves largas…) → 422 `fde_credencial_con_secreto`. Lo mismo para claves
  de `configuracion` que suenan a secreto y para URL con `usuario:clave@` o `?token=`. A la cadena solo va si hay
  referencia, nunca su texto.
- **Historial**: si el despliegue tiene repositorio, los `git_deployments` de ese repositorio y entorno
  (`entorno_git`, o `pro→production`, `pre→staging`, `dev→development`); si no, la cadena (`CREATE` y `DEPLOY` con
  versión anterior y nueva).
- **Integraciones**: identificadores de `integration_instances` de la empresa, validados; la ficha los muestra con su
  última sincronización.

### 2.2 Salud de la cuenta (`salud.calcular`)
**Medido antes de crear nada**: `customer_health_service.compute_composite_health` ya da NPS, resolución de tickets
con SLA y actividad del portal por cliente, y `client_health_snapshots` guarda su foto. Sirve para tres de los ocho
componentes; se reutiliza (sin duplicar el cálculo) y se añaden UAT, incidencias ponderadas por prioridad, valor,
hitos vencidos y riesgos abiertos. **Sin tabla**: la tendencia es la foto mensual en la cadena.
- Pesos y penalizaciones en ajustes (grupo `health`): `FDE_SALUD_PESO_{USO,INCIDENCIAS,SLA,NPS,UAT,VALOR,HITOS,RIESGOS}`,
  `FDE_SALUD_PENALIZACION_INCIDENCIA` (`25,10,4,1` por prioridad) y `FDE_SALUD_PENALIZACION_RIESGO`. Los componentes
  sin datos no cuentan (se reparte su peso) y se informa la cobertura.
- Semáforo: métrica `salud_cuenta` de `app/core/umbrales.py` (verde desde 70, rojo por debajo de 45; espejo en
  `frontend/src/utils/umbrales.ts`).
- **Alerta** `fde_account_red` (Ajustes → Alertas): `AlertEngine.run_all` llama a `salud.revisar_alertas`, que hace la
  foto del mes y, si la cuenta está en rojo, avisa al FDE líder y a su responsable (`manager_id`), sin duplicar
  (`dedup_key`); al salir del rojo las resuelve. Textos en `textos_de_salida` (es/en/zh).
- **En lote (13-12-2026):** `salud.calcular_en_lote`, `valor.indicadores_en_lote`, `despliegues.resumen_de_clientes`,
  `incorporacion.avance_de_clientes` y `customer_health_service.medir_*_en_lote` calculan todas las cuentas con
  consultas agrupadas; `calcular()` es el lote de una. `GET /fde/cuentas` con 15 cuentas: **884 → 65 consultas**
  (misma respuesta, medido con el contador del middleware).

### 2.3 Valor entregado
Progreso de cada resultado = avance de la última medición entre partida y objetivo (sirve para «bajar» y «subir»).
Indicadores de la cuenta: días hasta el primer valor, % de objetivos cumplidos y **ROI** = ahorro anual de los
resultados frente al coste de los proyectos del cliente (`rentabilidad.margen_en_bloque`). `valor.publicados` da lo que
el FDE publica para el portal del cliente (lo pinta la fila 76).

### 2.4 Del campo al producto
Un FDE crea una petición de campo (`FeatureRequest` con `origen=campo` en un proyecto del cliente). Gestión agrupa
peticiones equivalentes en una necesidad; su **peso** = nº de clientes × factor de urgencia (baja 1 … crítica 4) ×
(1 + facturación emitida en 12 meses de esos clientes / la de todos). Aceptar enlaza una épica existente o crea una
nueva en el proyecto indicado.
En pantalla (17-12-2026, PENDIENTE 88) la petición se lee entera, las necesidades y las fuentes de datos se editan y el
runbook se abre desde la ficha.
Parches: marca «solo para este cliente» en tareas y PR, y la ficha de la cuenta los lista.

### 2.5 Activos, incorporación y agenda
- Activos: cualquiera con `fde.trabajo` propone (borrador) y anota usos en sus cuentas; validar u obsoleto, gestión.
- Incorporación: las fases se marcan en orden (fuera de orden → 422 `fde_fase_fuera_de_orden`); `deshacer` quita la
  última; `validada_por` exige un contacto del cliente (firma). Avance = % de fases hechas por fuente y por cliente.
- Estancias: sin solaparse para la misma persona (409 `fde_estancia_solapada`). La ficha trae los gastos del viaje
  (`expenses.trip` = código de la estancia, o en fechas y proyectos del cliente) y las ausencias de esos días. El
  calendario común muestra las estancias como tipo «estancia».

### 2.6 Carrera y rol FDE (`POST /perfil/preparar`, idempotente)
`app/core/fde_catalogo.json`: 6 competencias (producto, datos, integraciones, despliegue, trato con cliente y
descubrimiento de negocio) en `skills`; 5 cursos de la categoría `fde` en Training; una plantilla de evaluación
(`ReviewCycle` en borrador, 6 preguntas, con el constructor común). Con `org.administrar`, además, el rol personalizado
«FDE» y su menú por defecto con la clave `personalizado:FDE` (`menu_por_defecto` admite ya claves de rol
personalizado; `/settings/menu-default/mine` las usa). El menú del rol esconde contabilidad, cierres, presupuestos,
divisas e intercompañía; GRC de fondo; ALM de licencias, proveedores, subcontratas, CMDB de detalle, ABAC/SCIM,
Enterprise y la administración de BI. **No se borra nada**: sigue accesible por permiso.

## 3. Pantalla `/fde`

`frontend/src/pages/FdePage.tsx` con pestañas (kit de componentes, `.ui-rejilla-campos`, tokens; es/en/zh;
claro/oscuro; sin identificadores visibles): Mis cuentas, Despliegues, Valor, Del campo al producto, Activos,
Incorporación de datos, Agenda de campo, Carrera y Asignaciones (solo gestión). Entrada en el menú lateral (`nav.fde`)
y módulo `fde` en Ajustes → Módulos.

## 4. Demo

`app/db/seed_parts/historia/p70_fde.py` (ORDEN 70) siembra 10 años: asignaciones con rotación, despliegues en varios
entornos con despliegues de Git mensuales, resultados de valor con mediciones mensuales, peticiones de campo y
necesidades agrupadas, activos usados en varios clientes, incorporaciones en distintas fases, estancias sin solape y el
perfil de carrera.

## 5. Gobierno (GRC, RGPD, privilegios, auditoría)

- **Auditoría**: toda escritura deja rastro en la cadena (`CREATE/UPDATE/DELETE`, `DEPLOY`, `PHASE`, `FDE_SALUD`).
- **RGPD**:
  - El responsable del cliente (en valor e incorporación) es un `client_contacts`: hereda su retención, bloqueo legal y
    copia de «mis datos»; aquí solo se guarda la referencia.
  - `estancias_en_cliente` (persona, fechas y lugar) es un tipo de `app/db/bloqueo_legal.py` (desde `hasta`; se
    bloquea por estancia, persona o cliente); `fde_asignaciones` y `estancias_en_cliente` salen en la copia de mis
    datos por su columna de persona (`rgpd_cobertura`).
  - Credenciales: nunca se guardan; solo la referencia al PAM.
- **Privilegios**: `fde.trabajo` (internos; sondas en `test_capacidades`) y `fde.gestionar` (dirección y PM); un FDE
  solo ve sus cuentas; validar activos, decidir necesidades y asignar, solo gestión; el rol y el menú, solo
  `org.administrar`.
- Procesos y controles: [`INVENTARIO_GRC_BPM.md`](INVENTARIO_GRC_BPM.md) y [`BPM.md`](BPM.md) (alta de despliegue,
  seguimiento de valor, incorporación de datos, del campo al producto y estancias en cliente).

## 6. Pruebas

`tests/test_fde_p75.py` (privilegios, tarjeta, cuenta ajena, credenciales y su historial, valor, campo→producto,
activos, fases, estancias y gastos, alerta en rojo, carrera y menú, retención). Vigilantes tocados: rutas
(`RUTAS_ESPERADAS` 1604 → 1629), capacidades, multitenant, fichas enlazables, complejidad, i18n de códigos, umbrales,
GRC/BPM. Frontend: `src/__tests__/fdePage.test.tsx`.

## 7. Abierto

- **Portal del cliente**: `valor.publicados` está listo; pintarlo en el portal es la fila 76.
- **Búsqueda de activos por Nexus**: el catálogo tiene su buscador; falta indexarlo en el conocimiento.
- `DocumentosDeFicha` aún no admite despliegues: la ficha enlaza al gestor documental.
- El artículo de KB del runbook se muestra; elegirlo desde la ficha queda para otra vuelta (hoy por API).
- Un FDE sin `integraciones.ver` no ve el desplegable de integraciones (la ficha muestra las ya enlazadas).
