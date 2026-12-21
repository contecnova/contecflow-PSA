---
titulo: Configurar la seguridad
resumen: Contraseñas, revisión de accesos, separación de funciones, retención, permisos temporales, clasificación, cifrado y chat.
---
## Antes de empezar

Esta página es para dirección. Dos apartados los usa más gente: cualquier persona del equipo pide permisos temporales, y cada responsable revisa los accesos de su gente.

Cada cambio queda registrado. Muchos necesitan que **otra persona** de dirección los apruebe: ten al menos dos cuentas de administración.

## {{ajustes.s_seguridad_cuentas}}

### Cambiar las normas de contraseñas y acceso

Ejemplo: obligar a todo el mundo a usar la verificación en dos pasos.

1. Abre [{{ajustes.s_seguridad_cuentas}}](app:/settings/seguridad-cuentas), en {{seguridad_cuentas.p_politica}}.
2. Cambia el ajuste de verificación en dos pasos. Debajo de cada uno está el valor recomendado.
3. Escribe el {{seguridad_cuentas.motivo}} y pulsa el botón de guardar, que dice cuántos cambios llevas.

Sale {{seguridad_cuentas.guardado}}, o {{seguridad_cuentas.pendiente_de_aprobacion}}. En ese caso, otra persona entra en {{seguridad_cuentas.p_aprobaciones}} y pulsa {{seguridad_cuentas.a_aprobar}}. Si nadie decide, caduca a los 7 días.

> [!ojo] Si limitas desde qué direcciones de red se entra, incluye la tuya.

![Las normas de acceso, con el valor recomendado](captura:admin-seguridad-cuentas)

### Ayudar a alguien que no puede entrar

Ana ha fallado la contraseña varias veces.

1. Ve a {{seguridad_cuentas.p_usuarios}} y busca a Ana Torres.
2. Elige según el caso:

| Qué le pasa | Qué pulsar |
|---|---|
| Cuenta bloqueada por intentos | {{seguridad_cuentas.a_desbloquear}} |
| No recuerda la contraseña | {{seguridad_cuentas.a_temporal}}: cópiala, solo se ve una vez |
| Ha perdido el móvil | {{seguridad_cuentas.a_mfa}} |
| Crees que le han robado la cuenta | {{seguridad_cuentas.a_restablecer}}: cierra sus sesiones y le obliga a cambiarla |

En {{seguridad_cuentas.p_sesiones}} ves quién está dentro, desde qué dispositivo, y puedes cerrarle la sesión.

Antes de aprobar un cambio de otra persona, mira qué valor había y cuál pide: salen los dos juntos.

## {{ajustes.s_recertificacion}}

Dos veces al año conviene repasar quién tiene acceso a qué.

1. En [{{ajustes.s_seguridad_cuentas}}](app:/settings/seguridad-cuentas), abre {{seguridad_cuentas.p_recertificacion}}.
2. En {{seguridad_cuentas.nueva_campana}}, pon un nombre y la fecha límite. Pulsa {{seguridad_cuentas.a_abrir_campana}}.
3. Cada responsable entra en [{{ajustes.s_recertificacion}}](app:/settings/recertificacion) y decide para cada persona: {{seguridad_cuentas.decision_keep}}, {{seguridad_cuentas.decision_revoke}} o {{seguridad_cuentas.decision_modify}}. Escribe por qué.
4. Al acabar, dirección pulsa {{seguridad_cuentas.a_cerrar_campana}} y confirma con {{seguridad_cuentas.cerrar_y_revocar}}.

Las cuentas marcadas para revocar quedan desactivadas.

## {{ajustes.s_grc}}

Está en [{{ajustes.s_grc}}](app:/settings/grc).

### Que nadie apruebe lo suyo

1. Abre {{pagina_grc.segregacion_sod}} y pulsa {{grc.new_sod_rule}}.
2. Escribe el {{grc.sod_nombre}}. Es obligatorio.
3. Elige las dos acciones que no debe hacer la misma persona, por ejemplo crear un gasto y aprobarlo.
4. Elige el {{grc.risk_level}} y pulsa {{grc.create_rule}}.

Cada regla recibe un código, por ejemplo SOD-017, que no cambia. La lista sale por código, con el nombre al lado.

Si alguien intenta las dos, sale en {{pagina_grc.violaciones}} con el código y el nombre de la regla. Revísalo, pulsa {{pagina_grc.resolver_2}} y deja una nota.

### Decidir cuánto se guarda cada cosa

1. Abre {{grc.retencion_pestana}} y escribe los días del tipo que quieras.
2. Pulsa {{grc.retencion_ver_previa}}: dice cuántos registros se borrarían.
3. Si estás conforme, pulsa {{grc.retencion_activar}}.

Para un litigio, crea un {{grc.bloqueo_titulo}}: escribe la referencia del caso, elige qué registros y de quién (la persona, el cliente o el proyecto, por su nombre) y pulsa {{grc.bloqueo_crear}}. Nada de eso se borra hasta que pulses {{grc.bloqueo_levantar}}.

> [!ojo] {{grc.retencion_aplicar_ya}} borra en el acto y no se puede deshacer.

### Las demás pestañas

| Pestaña | Para qué |
|---|---|
| {{pagina_grc.matriz_de_permisos}} | Qué puede hacer cada rol. Se guarda al marcar: ver [Personas y permisos](manual:admin-personas-y-permisos) |
| {{pagina_grc.flujos_de_mitigacion}} | Quién más revisa cuando hay un conflicto que no puedes evitar |
| {{pagina_grc.audit_log}} | Quién hizo qué y cuándo |
| {{grc.acceso_pestana}} | Por qué una persona puede o no puede hacer algo: elige a la persona y el permiso por su nombre (y un proyecto, si quieres saber también qué puede en él) y pulsa {{grc.acceso_explicar}} |
| {{grc.informe_pestana}} | {{grc.informe_regenerar}} y {{grc.informe_descargar}} para el auditor |
| {{grc.evidencias_pestana}} | Pruebas de cada control: {{grc.evidencias_registrar}} |

En {{pagina_grc.audit_log}}, {{grc.ver_detalle}} enseña qué ponía antes y qué pone después. En un conflicto, {{grc.ver_regla}} te lleva a la norma que se ha incumplido.

## {{ajustes.s_certificaciones}}

Marca los plazos de [Certificaciones](manual:certificaciones). Ejemplo: que avise antes de que caduque la ISO 27001.

1. Abre [{{ajustes.s_certificaciones}}](app:/settings/certificaciones).
2. Escribe los días en {{cert.cfg_aviso_certificado}}.
3. Revisa {{cert.cfg_caducidad_evidencia}} y {{cert.cfg_acceso_max}}, que limita lo que dura el acceso de un auditor de fuera.
4. Si os afecta la directiva europea de ciberseguridad, rellena el bloque {{cert.cfg_nis2}}, con la {{cert.cfg_autoridad}} a la que se avisa de un incidente.
5. Pulsa {{cert.guardar}}.

## {{ajustes.s_elevaciones}}: un permiso para un rato

Marta necesita hacer algo que su rol no permite, solo hoy.

1. Marta abre [{{ajustes.s_elevaciones}}](app:/settings/elevaciones).
2. En {{pam.pedir_titulo}}, marca lo que necesita y escribe el {{pam.motivo}} y los {{pam.minutos}}.
3. Pulsa {{pam.pedir}}.
4. Otra persona de dirección lo ve en {{pam.todas}} y pulsa {{pam.aprobar}}.

Marta tiene el permiso durante ese tiempo y después lo pierde solo. Si acaba antes, pulsa {{pam.terminar}}.

## {{ajustes.s_clasificacion}}

Los niveles dicen lo reservado que es un proyecto o un ticket, y si puede salir en exportaciones o llegar a una IA externa.

1. Abre [{{ajustes.s_clasificacion}}](app:/settings/clasificacion) y pulsa {{clasificacion.nuevo}}.
2. Ponle nombre, «Solo dirección», y elige en qué nivel se basa.
3. Apaga {{clasificacion.exportable}} si nunca debe salir de la aplicación.
4. Pulsa {{clasificacion.guardar}}.

Ya se puede elegir en los proyectos y los tickets. Los niveles de serie se renombran, pero no se borran.

## {{ajustes.s_cifrado}}

Guarda los secretos y ficheros con una clave propia de tu empresa. Hazlo con quien lleva los sistemas.

1. Abre [{{ajustes.s_cifrado}}](app:/settings/cifrado) y rellena {{cifrado.alta_seccion}}.
2. Pulsa {{cifrado.alta}} y después {{cifrado.comprobar}}.
3. Pulsa {{cifrado.recifrar}} para pasar lo antiguo a la clave nueva.

Una vez al año, pulsa {{cifrado.rotar}}. En {{cifrado.informe}}, {{cifrado.generar}} prepara un documento firmado para auditorías.

> [!ojo] Si se pierde la clave maestra, lo cifrado no se puede leer.

## {{ajustes.s_chat_admin}}

Está en [{{ajustes.s_chat_admin}}](app:/settings/chat-admin). Para borrar los mensajes antiguos:

1. En {{chat_admin.tab_retention}}, ve a {{chat_admin.new_policy}}.
2. Escribe el nombre y los {{chat_admin.retention_months_label}}, por ejemplo 24.
3. Pulsa {{chat_admin.create_policy}}.

| Pestaña | Para qué |
|---|---|
| {{chat_admin.tab_legal_hold}} | Que los mensajes de un caso no se borren: añade las personas y los canales por su nombre. Dura hasta que pulses {{chat_admin.release}} |
| {{chat_admin.tab_integrations}} y {{chat_admin.tab_webhooks}} | Unir el chat con otras herramientas. Para personal técnico |
| {{chat_admin.tab_audit}} | Qué se ha hecho en la administración del chat. {{chat_admin.verify_chain}} comprueba que nadie lo ha tocado |
| {{chat_admin.tab_ediscovery}} | Sacar mensajes de unas personas, por palabras y fechas, para un asunto legal: {{chat_admin.export_json}} |

Una norma de borrado se puede limitar a un equipo o a un canal: elígelo por su nombre. También se edita, se apaga y se elimina. Un bloqueo legal no se modifica: abre otro y libera el primero.

En {{chat_admin.tab_retention}} están también los {{chat_admin.ajustes_retencion}}: los {{chat_admin.meses_por_defecto}} que se guardan los mensajes sin norma propia y el {{chat_admin.meses_maximos}} que puede pedir una norma. Pulsa {{common.save}}. La aplicación no deja bajar de lo que exige la ley de la empresa ni poner los meses por defecto por encima del tope.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{seguridad_cuentas.pendiente_de_aprobacion}} | Pide a otra persona de dirección que lo apruebe. Tú no puedes |
| {{pam.ya_pendiente}} | Espera la decisión o pulsa {{pam.cancelar}} y pide otra |
| {{pam.sin_elevables}} | Dirección debe decidir qué permisos se pueden pedir |
| {{seguridad_cuentas.sin_revisiones}} | No hay campaña abierta o no tienes gente a cargo |
| {{cifrado.sin_claves}} | Es normal antes del alta: se usa la clave de la instalación |
