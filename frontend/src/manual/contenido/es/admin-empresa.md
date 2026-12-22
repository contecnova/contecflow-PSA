---
titulo: Configurar la empresa
resumen: Por dónde empezar a implantar, y todos los ajustes de la empresa: datos, marca, sedes, departamentos, numeración, documentos y almacenamiento.
---
## El orden recomendado

Si acabas de instalar, sigue este orden. Cada paso usa lo del anterior y así no tendrás que volver atrás.

1. **La empresa.** Moneda, zona horaria, sedes y departamentos: en esta página.
2. **Las personas.** Usuarios, roles, jornadas y vacaciones: [Personas y permisos](manual:admin-personas-y-permisos).
3. **Los proyectos.** Tipos, plantillas y estados: [Configurar los proyectos](manual:admin-proyectos).
4. **Los clientes.** Da de alta los primeros en [Clientes](manual:clientes) y pon las tarifas en [Configurar las finanzas](manual:admin-finanzas).
5. **Las aprobaciones.** Quién autoriza gastos, horas y ausencias: [Aprobaciones y políticas](manual:admin-aprobaciones-y-politicas).
6. **Lo demás, cuando haga falta:** el [Service Desk](manual:admin-service-desk), la [inteligencia artificial](manual:admin-ia-e-idiomas), las [conexiones con otras herramientas](manual:admin-integraciones) y el [portal](manual:admin-portal).

Antes de dar acceso a todos, deja puesta la política de contraseñas en [Seguridad](manual:admin-seguridad).

## Antes de empezar

Lo hace quien administra la empresa. RR. HH. puede cambiar los departamentos, y los jefes de proyecto, los tipos de documento.

Todo está en [Ajustes](app:/settings). Si no encuentras algo, escribe una palabra en {{ajustes.buscar}}

## {{ajustes.s_setup}}: qué falta

1. Abre [{{ajustes.s_setup}}](app:/settings/setup). Cada punto dice {{puesta.hecho}} o {{puesta.pendiente}}.
2. Pulsa {{puesta.configurar}} en el primero que falte.
3. Vuelve aquí: lo que has completado ya sale hecho.

No se marca a mano: la aplicación lo comprueba. Acaba los necesarios antes de abrir la aplicación al resto; los recomendados pueden esperar.

![La lista de puesta en marcha](captura:admin-empresa-puesta-en-marcha)

## {{ajustes.s_general}}: moneda, hora e idioma

Ejemplo: la empresa está en Canarias y trabaja siete horas y media al día.

1. Abre [{{ajustes.s_general}}](app:/settings/general).
2. Elige la {{settings.currency}}, la {{settings.timezone}} y el {{settings_sections.idioma}}.
3. Escribe 7,5 en {{settings.work_hours}}.
4. Pulsa {{common.save}}. Sale {{i18n.saved}}.

Desde ese momento, los días de trabajo se calculan con esa jornada y las horas se enseñan en esa zona. El idioma es el de las personas nuevas; las que ya entraron conservan el suyo.

Debajo puedes encender el {{settings.cierre_de_sesion_por_inactividad}} y elegir a los cuántos minutos. Se guarda al pulsar, y avisa un minuto antes de cerrar.

## {{ajustes.s_branding}}: tu logotipo y tus colores

1. Abre [{{ajustes.s_branding}}](app:/settings/branding).
2. Pulsa {{marca.logotipo_subir}} y elige la imagen: PNG, JPEG o WebP, con el tamaño máximo que dice el texto de debajo. Mejor con fondo transparente y más ancha que alta.
3. Escribe el {{marca.nombre}} y elige los colores de {{marca.primary_color}}, {{marca.accent_color}} y {{marca.text_color}}. Debajo ves cómo queda.
4. Pulsa {{marca.guardar}}.

El logotipo sale enseguida en la cabecera de la aplicación, en las facturas e informes en PDF y en el portal de tus clientes (si su empresa no tiene logotipo propio). Para cambiarlo, {{marca.logotipo_cambiar}}; para dejar de usarlo, {{marca.logotipo_quitar}} y todo vuelve a salir como antes. El nombre y los colores cambian las facturas e informes que se generen desde ahora; el resto del aspecto del portal se cambia aparte, en [Gestionar el portal](manual:gestionar-el-portal).

> [!ojo] Un SVG no se admite: expórtalo antes a PNG.

## {{ajustes.s_offices}}: dónde trabajáis

Sirven para los festivos y la hora de cada lugar. Ejemplo: abrís en Sevilla.

1. Abre [{{ajustes.s_offices}}](app:/settings/offices).
2. Escribe el {{settings.nombre_de_la_sede}}, el país, la ciudad y la zona horaria.
3. Pulsa {{settings.anadir}}.

Sevilla aparece en la lista y ya puedes asignarle personas y festivos locales en Ausencias.

## {{ajustes.s_depts}}

1. Abre [{{ajustes.s_depts}}](app:/settings/depts).
2. En {{settings.departments}}, escribe el nombre, por ejemplo «Calidad», y pulsa {{settings.anadir}}.
3. Si llevas presupuesto conjunto de varios departamentos, crea un grupo en {{settings.areas}} y elígelo en cada departamento.

«Calidad» se puede elegir ya en la ficha de cada persona. Antes de borrar un departamento, mueve a su gente a otro.

## {{ajustes.s_numbering}}: cómo se llaman las cosas

Decide si tus tickets se llaman TK-0001 o SOP-2026-0001.

1. Abre [{{ajustes.s_numbering}}](app:/settings/numbering) y busca la fila.
2. Cambia el {{settings_sections.prefijo}}, el separador, los {{settings.digitos}} o marca {{settings.incluir_ano}}.
3. Sal del campo: se guarda solo y la muestra enseña el próximo número.

Los que ya existen no cambian de nombre.

> [!ojo] No pulses {{settings_sections.resetear}} en las facturas: el contador vuelve a cero y la numeración de facturas tiene que ser seguida. Elige el formato antes de emitir la primera y no lo toques.

## {{ajustes.s_documentos}}: tipos y reglas

Cada tipo decide cuánto se guarda un documento y quién lo aprueba. Ejemplo: los contratos se guardan seis años y alguien tiene que aprobarlos.

1. Abre [{{ajustes.s_documentos}}](app:/settings/documentos) y pulsa {{documentos.nuevo_tipo}}.
2. Escribe el nombre en español, inglés y chino, y la {{documentos.clave}}: una palabra corta, en minúsculas.
3. Pon 2190 en {{documentos.retencion_dias}} y marca {{documentos.requiere_aprobacion}}.
4. Si quieres pedir más datos, como la fecha de firma, pulsa {{documentos.anadir_campo}}.
5. Pulsa {{documentos.guardar}}.

Los contratos nuevos nacen en borrador hasta que alguien los aprueba. En {{documentos.cfg_carpetas}} haces que todo lo que se suba a «Contratos» sea de ese tipo sin tener que elegirlo.

Además, en esta pantalla:

- {{documentos.cfg_ajustes}}: cuántos días se puede recuperar algo borrado y qué documentos no pueden salir nunca hacia una inteligencia artificial externa.
- {{documentos.cfg_salud}}: si alguien no encuentra un documento que existe, mira aquí si falló y pulsa {{documentos.reindexar_todo}}.

## {{ajustes.s_almacenamiento}}: dónde se guardan los ficheros

Si no tocas nada, los guarda la plataforma y está bien así. Cámbialo solo si tu empresa exige tenerlos en un almacén propio; pide los datos a quien lleva los sistemas.

1. Abre [{{ajustes.s_almacenamiento}}](app:/settings/almacenamiento) y rellena {{almacen.destino}}.
2. Guarda y prueba la conexión. Espera a ver la fecha de la prueba correcta.
3. En {{almacen.modo}}, elige {{almacen.modo_propio}}. Los ficheros nuevos van ya allí.
4. Pulsa {{almacen.migrar_a_propio}} para llevarte los antiguos. Puedes seguir trabajando mientras tanto.

Aquí también ves cuánto espacio ocupáis. Cuando se llena, no se puede subir nada más.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| No encuentras un ajuste | Puede que sea de otro papel. Solo ves los que te corresponden |
| El correo saliente sigue pendiente | Se configura al instalar: díselo a quien mantiene el servidor |
| Las horas salen cambiadas | Revisa la zona horaria de la empresa, la de la sede y la de tu propia cuenta |
| {{almacen.aviso_incompleto}} | Completa los datos y repite la prueba |
| {{almacenLocal.lleno}} | Borra lo que sobre y avisa a quien mantiene el servidor |
