# 01 · Roles y accesos (área ROL)

Qué puede abrir cada rol y qué se le niega. La matriz de abajo **se genera del código** con
`python scripts/uat_cobertura.py` (fuentes: `frontend/src/permisos/navegacion.ts` y `app/core/capacidades.py`); no se
edita a mano. Los casos ROL comprueban que la matriz se cumple de verdad en pantalla y en la API.

## Roles

| Rol | Etiqueta en pantalla | Usuario de la demo | Página de inicio tras entrar |
|---|---|---|---|
| superadmin | (Dirección + plataforma) | admin | Salud del portfolio |
| admin | Dirección | admin (sin plataforma: otro admin de la empresa) | Salud del portfolio |
| pm | Project Manager | ana.torres, carlos.ruiz | Salud del portfolio |
| team_lead | Team Lead | (crear uno en Ajustes → Usuarios, ver UAT-ROL-001) | Salud del portfolio |
| hr | RRHH | rrhh | Capacidad del equipo |
| employee | Empleado | luis.vega, marta.gil, sara.lope, diego.mora, elena.pardo | Mi día |
| subcontractor | Externo | (crear uno vinculado a un proveedor, ver UAT-ROL-001) | Mi día |
| Contacto de cliente | — (portal de clientes) | pedro.garcia@acme.example.com | Portal de clientes |

Además de su rol base, una persona puede tener un **rol personalizado** que solo **quita** módulos (nunca da más), y
**permisos por proyecto**. Las rutas de una persona son: las de su rol base − los módulos cerrados por su rol
personalizado.

## Matriz rol × pantalla (generada)

✅ abre la pantalla · ⛔ va a «Acceso denegado» (/403) y la entrada no sale en el menú. El servidor acota además los
datos dentro de cada pantalla (p. ej. un empleado solo ve sus imputaciones).

<!-- matriz:inicio -->
| Ruta | Capacidad | admin | pm | team_lead | hr | employee | subcontractor | superadmin |
|---|---|---|---|---|---|---|---|---|
| `/` | — (con sesión) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `/403` | — (con sesión) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `/work-dashboard` | — (con sesión) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `/tasks` | — (con sesión) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `/time` | — (con sesión) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `/imputar` | — (con sesión) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `/timer` | — (con sesión) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `/timesheets` | — (con sesión) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `/absences` | — (con sesión) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `/overtime` | — (con sesión) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `/inbox` | — (con sesión) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `/my-equipment` | — (con sesión) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `/settings` | — (con sesión) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `/settings/:seccion` | — (con sesión) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `/ayuda` | — (con sesión) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `/ayuda/:pagina` | — (con sesión) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `/projects` | proyectos.ver | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `/projects/:id` | proyectos.ver | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `/chat` | colaboracion.ver | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/chat/call/:callId` | colaboracion.ver | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/calendar` | colaboracion.ver | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/wiki` | colaboracion.ver | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/search` | colaboracion.ver | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/approvals` | colaboracion.ver | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/skills` | colaboracion.ver | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/training` | colaboracion.ver | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/performance-reviews` | colaboracion.ver | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/reports` | colaboracion.ver | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/documents` | documentos.ver | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/portfolio/intake` | cartera.usar | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/expenses` | gastos.ver | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/demand` | — (con sesión) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `/lessons` | proyectos.trabajo | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/sprints` | proyectos.trabajo | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/raci` | proyectos.trabajo | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/changelog` | proyectos.trabajo | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/uat` | proyectos.trabajo | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/gantt` | proyectos.trabajo | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/epic-gantt` | proyectos.trabajo | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/epics` | proyectos.trabajo | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/dependencies` | proyectos.trabajo | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/meetings-ai` | reuniones.usar | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/notebook` | cuaderno.usar | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `/pir` | pir.ver | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/certificaciones` | certificaciones.ver | ✅ | ✅ | ✅ | ✅ | ⛔ | ⛔ | ✅ |
| `/fde` | fde.trabajo | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/portal-alertas` | portal.alertas.gestionar | ✅ | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ✅ |
| `/formacion-portal` | formacion.gestionar | ✅ | ⛔ | ⛔ | ✅ | ⛔ | ⛔ | ✅ |
| `/portal-autoservicio` | clientes.gestionar | ✅ | ✅ | ✅ | ✅ | ⛔ | ⛔ | ✅ |
| `/auditorias` | auditorias.ver | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/auditorias/:id` | auditorias.ver | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/auditorias/formularios` | auditorias.ver | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/auditorias/qr/:codigo` | auditorias.ver | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/auditorias/:id/movil` | auditorias.ejecutar | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/projects-dashboard` | proyectos.panel | ✅ | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ✅ |
| `/deliverables` | proyectos.gobierno | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/changes` | proyectos.gobierno | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/risks` | proyectos.gobierno | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/git` | proyectos.gobierno | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/esign` | proyectos.gobierno | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/team-dashboard` | equipo.ver | ✅ | ✅ | ✅ | ✅ | ⛔ | ⛔ | ✅ |
| `/resources/planning` | equipo.ver | ✅ | ✅ | ✅ | ✅ | ⛔ | ⛔ | ✅ |
| `/alm/altas-y-bajas` | equipo.ver | ✅ | ✅ | ✅ | ✅ | ⛔ | ⛔ | ✅ |
| `/resources` | recursos.ver | ✅ | ✅ | ⛔ | ✅ | ⛔ | ⛔ | ✅ |
| `/capacity` | recursos.ver | ✅ | ✅ | ⛔ | ✅ | ⛔ | ⛔ | ✅ |
| `/org-chart` | recursos.ver | ✅ | ✅ | ⛔ | ✅ | ⛔ | ⛔ | ✅ |
| `/okrs` | recursos.ver | ✅ | ✅ | ⛔ | ✅ | ⛔ | ⛔ | ✅ |
| `/resource-forecast` | recursos.prevision | ✅ | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ✅ |
| `/resource-scheduler` | recursos.prevision | ✅ | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ✅ |
| `/bpm` | bpm.usar | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/finance-dashboard` | finanzas.ver | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/clients` | finanzas.ver | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/pipeline` | finanzas.ver | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/contracts` | finanzas.ver | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/invoices` | finanzas.ver | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/milestone-billing` | finanzas.ver | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/profitability` | finanzas.ver | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/revenue` | finanzas.ver | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/budgets` | finanzas.ver | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/scenarios` | finanzas.ver | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/nps` | finanzas.ver | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/client-portal` | finanzas.ver | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/subcontractors` | proveedores.ver | ✅ | ✅ | ✅ | ✅ | ⛔ | ⛔ | ✅ |
| `/supplier-portal` | proveedores.portal | ⛔ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ | ✅ |
| `/internal-clients` | interno.gestionar | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/mi-departamento` | interno.portal | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/support-dashboard` | soporte.panel | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/service-desk` | sd.ver | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `/sd/workflow-designer` | sd.disenar_flujos | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/cmdb` | cmdb.ver | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/agent-dashboard` | cmdb.gestionar | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/alm` | alm.ver | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/executive` | analitica.ver | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/predictions` | analitica.ver | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/evm` | analitica.ver | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/portfolio` | analitica.ver | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/sprint-charts` | analitica.ver | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/cumulative-flow` | analitica.ver | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/risk-scores` | analitica.ver | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/projects/:id/analytics` | analitica.ver | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/preguntar` | analitica.preguntar | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/metricas` | analitica.metricas | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/metricas/catalogo` | analitica.catalogo | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/informes` | informes.usar | ✅ | ✅ | ✅ | ✅ | ✅ | ⛔ | ✅ |
| `/alerts` | alertas.ver | ✅ | ✅ | ⛔ | ✅ | ⛔ | ⛔ | ✅ |
| `/exports` | exportar.ver | ✅ | ✅ | ⛔ | ✅ | ⛔ | ⛔ | ✅ |
| `/data-platform` | datos.plataforma | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/data-governance` | datos.plataforma | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/automations` | automatizacion.gestionar | ✅ | ✅ | ✅ | ✅ | ⛔ | ⛔ | ✅ |
| `/nexus-agent` | ia.ver | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/oracle` | ia.ver | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/contracts-ai` | ia.ver | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/sprint-planning` | ia.ver | ✅ | ✅ | ⛔ | ⛔ | ⛔ | ⛔ | ✅ |
| `/semantic-engine` | ia.asignacion | ✅ | ✅ | ⛔ | ✅ | ⛔ | ⛔ | ✅ |
<!-- matriz:fin -->

## Casos

### UAT-ROL-001 · Preparar un usuario de cada rol que falta en la demo
- **Ruta:** `/settings/:seccion` (Usuarios) · **Rol:** admin · **Tipo:** funcional
- **Precondición:** demo cargada; sesión como admin.
- **Pasos:**
  1. Ir a Ajustes → Usuarios y pulsar «Nuevo usuario».
  2. Crear «UAT Jefe» con rol Team Lead y «UAT Externo» con rol Externo (vinculado a un proveedor de la demo).
  3. Anotar la contraseña inicial que da la pantalla.
- **Esperado:**
  - Los dos aparecen en la lista con su rol en el idioma de la pantalla (nunca `team_lead` ni `subcontractor`).
  - Al entrar por primera vez se les pide cambiar la contraseña.
  - La cadena de auditoría muestra las dos altas con el usuario que las hizo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ROL-002 · El menú de cada rol coincide con la matriz
- **Ruta:** `/` · **Rol:** todos (uno por uno) · **Tipo:** seguridad
- **Precondición:** UAT-ROL-001 hecho.
- **Pasos:**
  1. Entrar con cada usuario de la tabla de roles.
  2. Desplegar todos los grupos del menú lateral.
  3. Comparar las entradas con las columnas ✅ de la matriz.
- **Esperado:**
  - Cada rol ve exactamente sus pantallas ✅ y ninguna ⛔.
  - Ningún grupo aparece vacío (si un rol no tiene nada de un grupo, el grupo no sale).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ROL-003 · Abrir a mano una pantalla prohibida lleva a «Acceso denegado»
- **Ruta:** `/403` · **Rol:** employee (luis.vega) · **Tipo:** seguridad / negativo
- **Precondición:** sesión como luis.vega.
- **Pasos:**
  1. Escribir en la barra de direcciones `/invoices`, `/settings/usuarios`, `/executive` y `/internal-clients`.
- **Esperado:**
  - Cada una lleva a la pantalla «Acceso denegado» sin mostrar ni un instante datos de la pantalla pedida.
  - Desde ahí se puede volver al inicio.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ROL-004 · La API niega lo mismo que la pantalla
- **Ruta:** `/403` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** sesión como luis.vega en el navegador; herramientas de desarrollo abiertas (pestaña Red).
- **Pasos:**
  1. Desde la consola del navegador: `fetch('/api/v1/invoices').then(r => r.status)`.
  2. Repetir con `/api/v1/users` (alta/edición) mediante un POST vacío.
- **Esperado:**
  - 403 en ambos; el cuerpo trae un código de error estable y un mensaje traducido, sin trazas internas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ROL-005 · Página de inicio según el rol
- **Ruta:** `/` · **Rol:** admin, pm, hr, employee, subcontractor · **Tipo:** funcional
- **Pasos:**
  1. Entrar con cada uno sin enlace previo.
- **Esperado:**
  - admin, pm y team_lead → Salud del portfolio; hr → Capacidad del equipo; employee y externo → Mi día.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ROL-006 · Enlace profundo: volver a donde se iba tras entrar
- **Ruta:** `/login` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Pasos:**
  1. Sin sesión, abrir el enlace de un proyecto concreto (`/projects/…`).
  2. Entrar con ana.torres.
- **Esperado:**
  - Tras entrar se abre ese proyecto, no la página de inicio.
  - Si el destino guardado es una pantalla que ese rol no puede abrir, se muestra «Acceso denegado».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ROL-007 · El rol personalizado solo quita módulos
- **Ruta:** `/settings/:seccion` (Roles) · **Rol:** admin · **Tipo:** seguridad
- **Precondición:** sesión como admin.
- **Pasos:**
  1. En Ajustes → Roles, crear un rol personalizado sobre «Project Manager» que cierre el módulo de Finanzas.
  2. Asignarlo a carlos.ruiz.
  3. Entrar como carlos.ruiz.
- **Esperado:**
  - El grupo «Clientes y finanzas» desaparece de su menú; `/invoices` lleva a «Acceso denegado» y la API da 403.
  - No gana ninguna pantalla que «Project Manager» no tuviera, aunque se intente marcar en el rol personalizado.
  - El cambio de rol queda en la cadena de auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ROL-008 · El cambio de rol se aplica sin reiniciar nada
- **Ruta:** `/settings/:seccion` (Usuarios) · **Rol:** admin + employee · **Tipo:** seguridad
- **Pasos:**
  1. Con diego.mora conectado en otra ventana, cambiarle el rol a Project Manager desde admin.
  2. En la ventana de diego.mora, recargar.
  3. Devolverle el rol de Empleado y recargar otra vez.
- **Esperado:**
  - Tras recargar ve el menú de su rol nuevo; al quitárselo, las pantallas de PM vuelven a dar «Acceso denegado».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ROL-009 · Costes y tarifas solo para quien puede verlos
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) y employee (luis.vega) · **Tipo:** seguridad
- **Pasos:**
  1. Abrir el mismo proyecto con ambos usuarios.
  2. Revisar las pestañas de finanzas, presupuesto y equipo.
- **Esperado:**
  - El empleado no ve tarifas por hora, costes ni márgenes (ni en la ficha ni en exportaciones).
  - El PM los ve solo en los proyectos que gestiona.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ROL-010 · Permisos por proyecto
- **Ruta:** `/projects/:id` · **Rol:** pm (carlos.ruiz) · **Tipo:** seguridad
- **Pasos:**
  1. Como admin, en un proyecto de ana.torres quitar a carlos.ruiz de los permisos del proyecto.
  2. Como carlos.ruiz, abrir la lista de proyectos y escribir la dirección de ese proyecto.
- **Esperado:**
  - El proyecto no aparece en su lista ni en la búsqueda global; por dirección directa no se ven sus datos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ROL-011 · Persona con varias empresas: cada empresa con su rol
- **Ruta:** `/` · **Rol:** usuario con dos pertenencias · **Tipo:** seguridad
- **Precondición:** como superadmin, dar a ana.torres pertenencia a una segunda empresa con rol Empleado.
- **Pasos:**
  1. Entrar como ana.torres y cambiar de empresa en el selector de empresa.
- **Esperado:**
  - En la segunda empresa ve el menú de Empleado y ningún dato de la primera (proyectos, clientes, documentos).
  - Al volver, recupera su menú de Project Manager.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ROL-012 · El externo solo ve lo suyo
- **Ruta:** `/supplier-portal` · **Rol:** subcontractor (UAT Externo) · **Tipo:** seguridad
- **Pasos:**
  1. Entrar como UAT Externo.
  2. Abrir `/projects` e intentar `/resources`, `/documents`, `/clients`.
- **Esperado:**
  - Solo abre lo que la matriz le da (portal de proveedores si es contacto, sus tareas e imputaciones).
  - `/projects` abre, pero solo con los proyectos en los que participa.
  - El resto da «Acceso denegado»; la búsqueda global no devuelve nada de otros.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ROL-013 · El contacto de cliente no entra en la gestión
- **Ruta:** `/portal` · **Rol:** contacto de cliente (pedro.garcia) · **Tipo:** seguridad
- **Pasos:**
  1. Entrar en el portal de clientes con pedro.garcia.
  2. Escribir `/projects` y `/work-dashboard` en la barra de direcciones.
- **Esperado:**
  - Nunca se abre la aplicación de gestión; solo ve los datos de su propio cliente.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ROL-014 · Solo el superadmin gestiona la plataforma
- **Ruta:** `/settings/:seccion` · **Rol:** admin no superadmin · **Tipo:** seguridad
- **Pasos:**
  1. Con un admin de empresa sin marca de plataforma, buscar en Ajustes las secciones de empresas y actualizaciones.
- **Esperado:**
  - No aparecen; por dirección directa dan «Acceso denegado» y la API 403. Ver también el área PLA.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ROL-015 · Revisión de la matriz tras cada cambio de permisos
- **Ruta:** — · **Rol:** responsable del UAT · **Tipo:** mantenimiento
- **Pasos:**
  1. Ejecutar `python scripts/uat_cobertura.py`.
- **Esperado:**
  - La matriz se regenera sin errores y la lista «sin caso» está vacía o cada ruta tiene un caso pendiente anotado.
- **Resultado:** ☐ OK ☐ KO — notas:
