---
titulo: Mi empresa
resumen: Pide accesos, servicios u horas, conecta tus herramientas y descarga lo que pide tu auditor.
---
## Antes de empezar

Aquí se gestiona la relación de tu empresa con nosotros. Lo que puedes hacer depende de tu papel:

| Papel | Qué añade |
|---|---|
| {{portal:ps.srv.papel_administrador}} | Da los papeles, aprueba las peticiones y conecta herramientas |
| {{portal:ps.srv.papel_usuario_clave}} | Os representa en el día a día |
| {{portal:ps.srv.papel_responsable_formacion}} | Sigue los cursos de vuestra gente y pide formación |

Cualquiera puede hacer una petición. Si no sabes quién es vuestro administrador, míralo en {{portal:ps.srv.usuarios}}.

## Pedir un acceso, un servicio o más horas

Ejemplo: Acme Industries tiene una persona nueva en compras.

1. Abre [{{portal:ps.srv.nav_autoservicio}}](portal:autoservicio) y la pestaña {{portal:ps.srv.peticiones}}.
2. En {{portal:ps.srv.tipo}}, elige {{portal:ps.srv.tipo_alta_usuario}}.
3. Escribe su nombre y su {{portal:ps.srv.correo}}, y elige su {{portal:ps.srv.papel}}.
4. Pulsa {{portal:ps.srv.pedir}}. La petición sale en la lista con su número.

![Peticiones de tu empresa](captura:portal-mi-empresa-peticiones)

Igual se pide una baja, un servicio del catálogo o más horas. Cambian solo los datos que hay que rellenar. Los cursos los pide vuestro responsable de formación.

> [!importante] Cuando alguien se vaya de tu empresa, pide su baja ese mismo día. Mientras tanto seguirá viendo vuestros datos.

### Qué pasa después

| Estado | Qué significa |
|---|---|
| {{portal:ps.srv.estado_pendiente_cliente}} | Un administrador de tu empresa tiene que autorizarla |
| {{portal:ps.srv.estado_pendiente}} | La tenemos nosotros |
| {{portal:ps.srv.estado_en_curso}} | Estamos con ella |
| {{portal:ps.srv.estado_hecha}} | Terminada |

Mientras no hayamos empezado, puedes pulsar {{portal:ps.srv.cancelar}}.

## Aprobar lo que piden tus compañeros

**Lo hace un administrador de tu empresa.** Si la petición es tuya, la aprueba otro administrador.

1. En {{portal:ps.srv.peticiones}}, busca las que esperan vuestra aprobación.
2. Comprueba el importe y pulsa {{portal:ps.srv.aprobar}} o {{portal:ps.srv.rechazar}}.

## Dar un papel a alguien

1. Abre {{portal:ps.srv.usuarios}}.
2. Busca a la persona y marca su papel. Se guarda al momento; para quitárselo, vuelve a pulsarlo.

Conviene tener al menos dos administradores: si uno está de vacaciones, el otro puede aprobar.

En {{portal:ps.srv.adopcion}} ves cuánta gente usa el portal.

## Recibir los avisos en Teams o Slack

**Lo hace un administrador**, mejor con la ayuda de vuestro informático.

1. Abre [{{portal:ps.srv.nav_integraciones}}](portal:integraciones).
2. En {{portal:ps.srv.conectar}}, elige el tipo, pon un nombre y pega la dirección que te da Teams o Slack.
3. Marca los {{portal:ps.srv.eventos}} y pulsa {{portal:ps.srv.conectar_boton}}.
4. Pulsa {{portal:ps.srv.probar}}. Tiene que llegar un mensaje a tu canal.

Si otro programa vuestro necesita leer los datos, escribe el {{portal:ps.srv.nombre_de_la_clave}} y pulsa {{portal:ps.srv.crear_clave}}. Cópiala en ese momento: no se vuelve a mostrar.

Para llevarte los datos a una hoja de cálculo, pulsa {{portal:ps.srv.exportar_csv}}.

## Preparar una auditoría

En [{{portal:ps.srv.nav_cumplimiento}}](portal:cumplimiento) lo tienes sin pedírnoslo:

- El {{portal:ps.srv.certificado}} de cada mes, con lo que se resolvió a tiempo.
- La prueba de qué alertas se leyeron y qué medidas se aplicaron: {{portal:ps.srv.evidencia_alertas}}.
- Los cursos que ha hecho tu gente: {{portal:ps.srv.evidencia_formacion_pdf}}.
- Cuánto tiempo guardamos cada dato, en {{portal:ps.srv.retencion}}.

![Certificados y pruebas para tu auditor](captura:portal-mi-empresa-cumplimiento)

## Contestar encuestas y cuestionarios

- En [{{portal:nav_surveys}}](portal:surveys) nos cuentas qué tal lo hacemos. Puntúa cada aspecto y pulsa {{portal:clientstabs.enviar_respuesta}}. Se tarda un minuto. La respuesta se guarda con tu nombre y la puede ver el equipo.
- En [{{portal:nav_autoevaluaciones}}](portal:autoevaluaciones) están los cuestionarios que te pedimos rellenar. Pulsa {{portal:autoeval.aud.ext_empezar}}, contesta y pulsa {{portal:autoeval.aud.ext_enviar}}. Después ya no se pueden cambiar.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{portal:ps.srv.solo_admin_papeles}} | Pídeselo a un administrador de tu empresa |
| {{portal:ps.srv.solo_admin_integraciones}} | Pídeselo a un administrador de tu empresa |
| {{portal:ps.srv.catalogo_vacio}} | Abre un [ticket](portal:support) y cuéntanos qué necesitas |
| No llega el mensaje de prueba | Revisa que la dirección esté completa y empiece por https:// |
| {{portal:autoeval.aud.ext_completa_antes}} | Mira qué preguntas están marcadas y contéstalas |
