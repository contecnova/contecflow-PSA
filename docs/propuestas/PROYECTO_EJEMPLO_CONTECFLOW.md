# Contecflow como proyecto de ejemplo (y la IA y las herramientas como coste)

**Fecha:** 13-12-2026. **Encargo del usuario:** «el mismo proyecto contecflow podría ser un ejemplo fenomenal, desde
que comenzó a ahora con las tareas que le quedan, puesto para un cliente, con los costes que ha tenido, inventando
perfiles; pon también la IA Claude como coste; eso lo hemos de poder poner en budgets, la IA y las herramientas, y a
medida que avanza el proyecto se va gastando… UAT completo, PIR, wiki, de incidencia a solución de código, peticiones
de cambio, de absolutamente todo». Seguimiento: fila **77** de [`PENDIENTE.md`](../auditoria/PENDIENTE.md).

## A. La IA y las herramientas como coste en presupuestos (funcionalidad)

- **Tipos de partida nuevos en `BUDGET_LINE_TYPES`:**
  - `ia`: consumo de modelos (tokens o suscripción por asiento);
  - `herramientas`: suscripciones de software del proyecto, como Claude Code, GitHub, nube o CI.

  Se añaden por ajuste, sin listas fijas en el código. Los textos van en es/en/zh.
- **Coste real que consume el presupuesto, mes a mes:**
  - `ia`: suma de `ai_usage_logs.cost_usd` del proyecto, convertida a la moneda del presupuesto con `currency_rates`.
    Si el log no tiene proyecto, se añade la referencia de proyecto en el registro de uso (migración) y se reparte
    lo no atribuido según una regla configurable.
  - `herramientas`: lo sacan las licencias de ALM (`alm_costes` con centro de coste o proyecto) y los gastos con tipo
    software.
  - Suscripciones fijas, como asientos de IA o herramientas por persona: partida con `unidades × precio_unitario` y
    `recurrencia` (campos que ya existen en `BudgetLine`).
- **Presupuestado frente a real** por partida y mes, en Presupuestos y en la rentabilidad del proyecto, con desviación
  y semáforo (umbral `presupuesto` de `app/core/umbrales.py`).
- **Plantillas de presupuesto:** al crear uno, ya traen las partidas de IA y herramientas.
- **Previsión al cierre:** incluye el ritmo de consumo de IA.

### Tipos de cambio (BCE)

**Lo que ya existe:**
- descarga diaria del XML gratuito del BCE: `exchange_rate_service.sync_ecb_rates`, con la URL en `TIPOS_BCE_URL`;
- tarea programada `actualizar_tipos_de_cambio`, condicionada a `EXCHANGE_RATES_AUTO_UPDATE`, que está desactivada
  por defecto;
- botón de administración `POST /currency/sync-ecb` y alternativa con Open Exchange Rates.

**Lo que falta:**
- **Histórico del BCE:** `eurofxref-hist.xml`, también gratuito, con todos los tipos desde 1999.
  - Carga inicial idempotente, con la URL en ajustes, y opción en Configuración → Divisas.
  - Sirve para convertir cada coste al tipo **de su fecha**: la cuota de abril, al tipo de abril. Así lo hace
    `get_rate` con fecha.
  - La demo de 10 años usa el histórico real.
- **Actualización automática activada en la demo** y recomendada en el instalador, con un aviso visible si los tipos
  llevan más de N días sin actualizarse (N en ajustes).
- **En Configuración → Divisas:** fecha de la última actualización, botón «Actualizar ahora» y «Cargar histórico», y
  tabla de tipos con buscador. Todo con la capacidad `divisas.administrar`.

## B. Proyecto de ejemplo «Contecflow» en la demo

Módulo de siembra `app/db/seed_parts/historia/p80_proyecto_contecflow.py` (contrato en `historia/LEEME.md`).

**Fuente:** el proyecto real.
- El historial de git (≈1 050 commits desde el 14-04-2026), el `CHANGELOG.md`, `docs/auditoria/PENDIENTE.md` (hecho
  y pendiente), `docs/DECISIONES.md` y los documentos de módulo.
- Se extrae **una vez** a un fichero de datos versionado (`app/data/demo/proyecto_contecflow.json`, generado por
  `scripts/extraer_proyecto_contecflow.py`), porque en el contenedor no hay `.git`.
- El fichero no lleva correos ni nombres reales: autores sustituidos por perfiles inventados y sin secretos.

**Qué se siembra:**
- **Cliente ficticio** que encarga el producto, con contrato, oportunidad y presupuesto aprobado.
- **Proyecto** desde el 14-04-2026 hasta hoy y con lo que queda.
  - Épicas: una por módulo (service desk, BI, cuaderno, FDE, portal, auditorías…).
  - Tareas: sacadas de los commits y de las filas de PENDIENTE, con su estado real (hechas, en curso, pendientes).
  - Sprints semanales e hitos (las versiones y migraciones clave).
- **Equipo inventado con perfiles y tarifas:** arquitecto, backend, frontend, QA, DevOps, seguridad/GRC, UX, PM y FDE.
  - Imputaciones coherentes con los commits de cada semana.
- **Costes:**
  - personal por horas;
  - **IA (Claude)** como partida `ia`:
    - **suscripción real del usuario: Claude Team, asiento premium, 105 USD al mes**, convertidos a la moneda del presupuesto con `currency_rates`.
      Va como `unidades × precio_unitario` con recurrencia mensual desde el inicio del proyecto. Precio y moneda se
      editan en la partida, no van fijos en el código;
    - más un consumo por uso desglosado por agente y tarea, para enseñar el seguimiento fino;
  - **herramientas** como partida `herramientas`: GitHub, Docker y nube.

  Todo con presupuestado frente a real.
- **De incidencia a código:**
  - tickets del service desk reales del historial (como el bucle 404/429 del cuaderno) → problema → «del ticket al PR»
    → commit → despliegue (`GitDeployment`);
  - peticiones de cambio con CAB.
- **UAT completo** que cubre todos los módulos (sesiones, casos, incidencias y firmas).
- **PIR** del proyecto, lecciones aprendidas y **wiki** del proyecto con arquitectura, decisiones, manuales y runbooks.
- **Riesgos, dependencias, RACI, documentos, actas de reuniones, aprobaciones y flujos.**
- **Datos FDE:** despliegues, valor entregado y salud de la cuenta.
- **Datos del portal de valor:** informe ejecutivo, alertas y formación.
- Los ficheros van por `s3_service`: pequeños, sin binarios grandes.

## Documentación

CHANGELOG, PENDIENTE 77, `docs/INVENTARIO_GRC_BPM.md` (control de coste de IA y herramientas en presupuestos) y
`docs/BPM.md` (proceso de presupuestar y seguir la IA y las herramientas).

RGPD: el fichero de datos no contiene personas reales.
