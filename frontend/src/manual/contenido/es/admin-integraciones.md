---
titulo: Conectar otras herramientas
resumen: Correo, firma, licencias, Microsoft 365, Git, Jira, acceso único, webhooks, agentes de código e importación de datos.
---
## Antes de empezar

| Apartado | Quién |
|---|---|
| Git, Jira, portal de desarrolladores e importar datos | Dirección y jefes de proyecto |
| Agentes de código | Cada persona crea su clave; dirección lo enciende |
| Todo lo demás | Dirección |

Ten a mano el usuario o la clave que te da el otro servicio. Las claves se guardan cifradas y no se vuelven a enseñar: para cambiar una, escribe la nueva encima.

## {{ajustes.s_integrations}}: correo y servicios externos

Ejemplo: que los avisos salgan por el correo de tu empresa.

1. Abre [{{ajustes.s_integrations}}](app:/settings/integrations) y busca el grupo del correo.
2. Escribe el servidor, el usuario y la contraseña. Pulsa {{common.save}}.
3. Pulsa {{settingsadvanced.probar_conexion}}.

Sale {{settingsadvanced.conexion_ok}}. Si una empresa no tiene valor propio, se usa el de la plataforma.

## {{ajustes.s_esign}}

1. Abre [{{ajustes.s_esign}}](app:/settings/esign).
2. Rellena los datos de DocuSign o de Adobe Sign y guarda.
3. En el panel de tu proveedor, pega las direcciones que salen en {{settings.webhooks_de_sincronizacion_de_estado}}. Así la aplicación sabe cuándo han firmado.

El proveedor pasa a {{settings_sections.configurado}}. Sin proveedor, las firmas se apuntan a mano: lo cuenta [Firma electrónica](manual:firma-electronica).

## {{ajustes.s_alm_fuentes}}: saber qué licencias se usan

1. Abre [{{ajustes.s_alm_fuentes}}](app:/settings/alm-fuentes) y pulsa {{alm_uso.configurar}} en una fuente.
2. Escribe las {{alm_uso.credenciales}} y guarda.
3. Pulsa {{alm_uso.probar}} y después {{alm_uso.activar}}.
4. Pulsa {{alm_uso.sincronizar}}.
5. En {{alm_uso.productos_titulo}}, di qué licencia es cada producto. Lo que no te interese, {{alm_uso.no_controlar}}.

El uso real sale en [Activos y licencias](manual:activos-y-licencias).

## Microsoft 365

### {{ajustes.s_m365}}

Lleva los hitos a un calendario y manda avisos a Teams. Los datos de conexión los pone quien instaló la aplicación; los pasos están en {{pagina_m365.configuracion}}.

1. Abre [{{ajustes.s_m365}}](app:/settings/m365).
2. En {{pagina_m365.calendario}}, escribe el correo del calendario de destino y pulsa {{pagina_m365.push_milestones}}.
3. En {{pagina_m365.teams}}, escribe título y mensaje, y pulsa {{pagina_m365.enviar_a_teams}} para probar.

### {{ajustes.s_m365_informes}}

Trae datos de uso de Microsoft 365 a los informes. Abre [{{ajustes.s_m365_informes}}](app:/settings/m365-informes), rellena los tres datos que te da Microsoft, marca {{bio365.sincronizacion_habilitada}} y pulsa {{common.save}}.

## {{ajustes.s_git}}: ver el código en la tarea

1. Abre [{{ajustes.s_git}}](app:/settings/git).
2. Elige {{git_integration.config_github_title}} o {{git_integration.config_gitlab_title}} y copia la dirección y el secreto.
3. Pégalos en tu repositorio, siguiendo los pasos de la pantalla.
4. Pide a tu equipo que ponga el código de la tarea en el nombre de la rama o en el título.

Cuando Diego suba un cambio con ese código, se ve dentro de la tarea.

## {{ajustes.s_jira}}

1. Abre [{{ajustes.s_jira}}](app:/settings/jira).
2. Rellena {{jira_integration.url_label}}, {{jira_integration.email_label}}, {{jira_integration.token_label}} y {{jira_integration.project_key_label}}. Pulsa {{jira_integration.save_button}}.
3. Pulsa {{jira_integration.test_button}}.
4. Elige el proyecto donde irán las tareas y pulsa {{jira_integration.import_button_title}}.

Salen en {{jira_integration.linked_section_title}}. {{jira_integration.export_button_title}} hace el camino contrario. Para que Jira avise al momento, dirección pulsa {{pagina_jira.generar_secreto_del_webhook}} y lo pega en Jira.

## {{ajustes.s_enterprise}}

Está en [{{ajustes.s_enterprise}}](app:/settings/enterprise), con una pestaña para cada cosa.

### Entrar con la cuenta de la empresa (SSO)

1. Pulsa {{pagina_ent.anadir_proveedor}} y elige el {{pagina_ent.proveedor}}, por ejemplo el de Microsoft.
2. Copia los datos que te ha dado el proveedor.
3. En {{enterprise.sso_dominios}}, escribe el dominio de tu correo: sin él entra cualquiera.
4. Elige el {{enterprise.sso_rol_defecto}} y marca {{enterprise.sso_activo}}.
5. Pulsa {{pagina_ent.guardar_sso}} y después {{pagina_ent.verificar_config}}.

Sale {{pagina_ent.configuracion_valida}} y el botón aparece en la pantalla de entrada. Prueba en otra ventana antes de cerrar la tuya.

Para dar un rol según el grupo de Microsoft, vuelve a abrir el proveedor ya guardado. En {{enterprise.sso_mapeo}}, pulsa {{enterprise.sso_mapeo_anadir}} y elige el grupo y el rol por su nombre.

> [!consejo] La lista de grupos sale de Microsoft. Si en su lugar ves un aviso, pide a quien lleva Microsoft que dé a la aplicación el permiso «GroupMember.Read.All». Mientras tanto puedes pegar el «Id. de objeto» del grupo.

### {{pagina_ent.rgpd}}: alguien pide sus datos

1. Pulsa {{enterprise.nueva_solicitud}}, elige el {{pagina_ent.tipo}} y la persona.
2. Otra persona de dirección la revisa y pulsa {{pagina_ent.procesar}}. Quien la abre no puede aprobarla.
3. Si pidió una copia, pulsa {{pagina_ent.rgpd_descargar}} y envíasela.

Tienes 30 días para responder.

> [!ojo] Borrar los datos de una persona no se puede deshacer.

### Las demás pestañas

| Pestaña | Para qué |
|---|---|
| {{pagina_ent.webhooks}} | Que otro sistema ponga en marcha un flujo: {{enterprise.nuevo_webhook}} y copia su dirección |
| {{pagina_ent.email}} | Plantillas de correo y qué se ha enviado |
| {{pagina_ent.integraciones}} | Herramientas de trabajo: {{pagina_ent.configurar}}, {{pagina_ent.probar}} y {{pagina_ent.sync}} |
| {{pagina_ent.mk_pestana}} | Contabilidad, RR. HH. y otros: eliges {{pagina_ent.mk_sentido}} y {{pagina_ent.mk_frecuencia}} |
| {{pagina_ent.auditoria}} | Comprobar que nadie ha tocado el registro: {{enterprise.cadena_verificar}} |
| {{pagina_ent.api_keys}} | Dar una clave a otro programa: {{enterprise.nueva_api_key}}. Cópiala, solo se ve una vez. {{pagina_ent.revocar}} la anula |

### Corregir lo que ya está puesto

- **Una plantilla de correo tuya** se edita y se borra; las de serie, no.
- **La dirección de un webhook** se cambia con {{pagina_ent.rotar_direccion}} si crees que la tiene quien no debe. La antigua deja de valer al momento.
- **Una clave para otro programa** puede llevar un {{pagina_ent.limite_por_dia}} y una fecha en {{pagina_ent.caduca_el}}.
- **Una integración** se edita sin volver a escribir su clave: si dejas el hueco vacío, se conserva.
- **El flujo de un webhook** se edita desde su tarjeta en {{pagina_ent.webhooks}}, con el lápiz Editar el flujo. Puedes cambiar el nombre, la descripción y el {{pagina_ent.flujo_estado}}. Debajo, en {{pagina_ent.flujo_reintentos_por_paso}}, cada paso tiene sus {{pagina_ent.flujo_reintentos}}, la {{pagina_ent.flujo_espera}} y {{pagina_ent.flujo_modo_espera}}: siempre igual, lineal o exponencial. Pulsa {{common.save}}.
- **Todos los flujos de automatización** salen en {{pagina_ent.flujos_titulo}}, debajo de los webhooks, también los que no dispara ninguno ({{pagina_ent.flujos_sin_webhook}}). Cada fila dice su estado, los pasos, el webhook que lo dispara y la {{pagina_ent.flujos_col_ultima}}. Con sus botones lo editas, lo pones en marcha con {{pagina_ent.flujos_ejecutar_boton}}, ves su historial de ejecuciones o lo eliminas; ejecutar y eliminar piden confirmación y quedan en la auditoría.

## {{ajustes.s_webhook_log}}: ver si los avisos llegan

Abre [{{ajustes.s_webhook_log}}](app:/settings/webhook-log) y elige {{webhook_log_page.solo_fallidas}}. Abre una línea para ver qué se envió y qué contestó el otro sistema. Si uno se paró por fallar muchas veces, arréglalo y pulsa {{webhook_log_page.reactivar}}.

### Crear un aviso a otro sistema

1. Pulsa {{webhook_log_page.nuevo_webhook}}, ponle nombre y pega la dirección que te ha dado el otro sistema.
2. Elige los {{webhook_log_page.eventos}} que le interesan y guarda.
3. Pulsa {{webhook_log_page.probar}}. Si llega, ya funciona.

Se puede editar, poner en pausa o eliminar cuando quieras.

## {{ajustes.s_developer}}: registrar tu aplicación

1. Abre [{{ajustes.s_developer}}](app:/settings/developer) y pulsa {{developer.new_app_btn}}.
2. Escribe el nombre y la dirección de vuelta, y marca solo los permisos que necesita.
3. Pulsa {{developer.create_btn}} y copia el secreto.

Si lo pierdes, {{developer.credentials_btn}} y {{developer.rotate_secret_btn}}: el antiguo deja de valer al momento.

## {{ajustes.s_mcp}}: trabajar desde tu editor

Permite que OpenCode o Claude Code lean y actualicen tus tareas con tus mismos permisos.

1. Dirección abre [{{ajustes.s_mcp}}](app:/settings/mcp), marca {{mcp.servidor_encendido}} y pulsa {{mcp.guardar}}. Con {{mcp.modo_escritura}} apagado, solo pueden leer.
2. Diego escribe un nombre en {{mcp.credenciales_titulo}}, elige {{mcp.alcance_read}} y los días que dura.
3. Pulsa {{mcp.generar}} y copia la clave.
4. Sigue los pasos de {{mcp.conectar_titulo}}.

## {{ajustes.s_ticket_a_pr}}: que la IA proponga el arreglo

Un agente lee el código del cliente, propone un plan y, si alguien lo aprueba, prepara el cambio. Nunca lo publica solo.

1. Abre [{{ajustes.s_ticket_a_pr}}](app:/settings/ticket-a-pr) y marca {{ticket_pr.modulo_encendido}}.
2. En {{ticket_pr.motor_titulo}}, elige el motor y el {{ticket_pr.proveedor_ia}}.
3. En {{ticket_pr.credenciales_titulo}}, pon el acceso a GitHub o GitLab.
4. En {{ticket_pr.repos_titulo}}, elige proyecto y repositorio. Pulsa {{ticket_pr.anadir_repo}}.
5. En {{ticket_pr.seguridad_titulo}}, deja marcado {{ticket_pr.plan_otra_persona}}. Guarda.
6. En {{ticket_pr.prueba_titulo}}, pulsa {{ticket_pr.probar}}. Todo debe salir bien.

Lo que gasta cada proyecto está en {{ticket_pr.costes_titulo}}.

Un repositorio ya añadido se edita en la lista; no hay que quitarlo para cambiar un dato.

## {{ajustes.s_import}}: traer tus datos

Desde aquí se importan desde Excel, todas en un sitio, las altas que puedes hacer a mano: clientes y contactos, personas, proyectos y tareas, elementos del inventario, horas y gastos.

1. Abre [{{ajustes.s_import}}](app:/settings/import). En {{importar.lanzador_titulo}} pulsa {{importar.boton}} en la fila de lo que quieras traer.
2. Pulsa {{importar.descargar_plantilla}}, rellénala sin cambiar los títulos de las columnas y súbela con {{importar.elegir_fichero}}.
3. Pulsa {{importar.revisar}}. Todavía no se guarda nada: cada fila sale como {{importar.estado_nueva}}, {{importar.estado_repetida}} o {{importar.estado_error}}.
4. Sin errores, pulsa el botón de importar.

Empieza por las personas y los proyectos: las tareas, las horas y los gastos los necesitan. Los pasos con detalle están en [Importar desde Excel](manual:importar-desde-excel).

![Importar datos desde un fichero](captura:admin-integraciones-importar)

En el {{importar.historial}}, abre una importación para ver qué se dio de alta y por qué fallaron las filas con errores. La importación antigua por CSV ya no existe.

## {{ajustes.s_bi_incrustacion}}

Para enseñar los indicadores dentro de otra herramienta, como una pestaña de Teams, SharePoint o la intranet. Abre {{ajustes.s_bi_incrustacion}} en Configuración. Lo hace quien administra los indicadores.

1. Marca {{dataplatform.incr_propia}} si quieres que funcione también dentro de la aplicación.
2. En {{dataplatform.incr_sitios}}, escribe las direcciones de los sitios que pueden incrustarlos. Se suman a los que ya permite la instalación.
3. En {{dataplatform.incr_origenes}}, escribe las páginas que cargan los indicadores con el SDK de JavaScript.
4. Para que la gente entre con la cuenta de otro proveedor de identidad, enciende {{dataplatform.incr_sso}}. Pulsa {{dataplatform.incr_anadir_emisor}} y rellena el {{dataplatform.incr_emisor}}, la {{dataplatform.incr_firma}} y el {{dataplatform.incr_secreto}} que acordasteis con ese proveedor.
5. Pulsa {{common.save}}.

El secreto no se vuelve a mostrar: al volver, sale {{dataplatform.incr_secreto_puesto}}. Si dejas el hueco vacío, se conserva el guardado. Un emisor nuevo necesita su secreto.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{settingsadvanced.conexion_fallo}} | Vuelve a copiar la clave, sin espacios. Mira si ha caducado en el otro servicio |
| {{pagina_ent.configuracion_incompleta}} | Falta un dato del proveedor: la ventana dice cuál |
| {{importar.corrige_y_vuelve}} | Corrige en tu Excel las filas que se indican y vuelve a subirlo |
| Los cambios de código no salen en la tarea | El código de la tarea no está en la rama ni en el título |
| {{pagina_m365.no_configurado}} en Microsoft 365 | Pide a quien lleva el servidor que siga la {{m365.guia_de_configuracion}} |
