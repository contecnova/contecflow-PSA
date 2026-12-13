# Portal del cliente: de portal de servicio a portal de valor

**Fecha:** 13-12-2026. **Encargo del usuario:** «cómo enriquecerías el portal, mucho más potente funcionalmente y
mucho más apetecible para el cliente, que haga que la herramienta se venda sola… hazlo todo». Seguimiento: fila
**76** de [`PENDIENTE.md`](../auditoria/PENDIENTE.md). Depende de la fila 75 ([`FDE.md`](FDE.md)), de la que reutiliza
valor entregado, despliegues y salud de la cuenta.

**Qué tiene hoy el portal** (servicio):
- solicitudes y tickets;
- UAT con firma y usuarios;
- conversaciones y chat;
- KB con asistente IA;
- demanda, auditorías, NPS y avisos;
- grabación de llamadas;
- 8 idiomas;
- marca blanca (`white_label`/`branding`).

**Objetivo:** que el cliente entre porque le da valor y lo enseñe a su dirección.

**Reglas del repo:**
- Reutilizar lo que hay; no crear un segundo portal.
- Textos en los 8 idiomas del portal.
- Nunca identificadores en pantalla.
- Permisos de `client_users` y RLS por cliente.
- Cadena de auditoría.
- Kit de componentes.
- Migraciones a partir de la siguiente libre tras las del FDE.

## Bloques (en este orden)

### 1. Valor e informe ejecutivo
- **«Lo que hemos conseguido juntos»:** es la portada del portal.
  - Valor entregado frente a prometido, con los indicadores de partida, objetivo y real con gráfico (de
    `valor_resultados`/`valor_mediciones`).
  - ROI acumulado y tiempo hasta el primer valor.
  - Solo lo que el FDE publica.
- **Informe ejecutivo mensual:**
  - Con la marca del cliente, en PDF y como enlace firmado con caducidad.
  - Contenido: avance, valor, incidencias resueltas, SLA cumplido, presupuesto y próximos hitos.
  - Redacción con IA a partir de los datos: modelo del catálogo, IA agnóstica.
  - Revisión y publicación por el FDE con un clic.
  - Envío programado a los destinatarios que elija el cliente.

### 2. Aprobaciones, firma, facturas y pagos
- **Bandeja de aprobaciones del cliente:**
  - Qué aprueba: presupuestos y cambios de alcance, hitos facturables, actas y pases a producción (CAB).
  - Firma con `esign`, desde el móvil.
  - Usa el motor de aprobaciones común (`approval_engine`) con un tipo de aprobador externo; no se crea un motor
    nuevo.
- **Facturas:**
  - Listado, descarga, estado de cobro y previsión por hitos.
  - Pago online mediante pasarela configurable (interfaz con doble para pruebas, sin credenciales reales).

### 3. Salud del servicio y transparencia
- **Página de estado privada:**
  - Despliegues del cliente (`cliente_despliegues`) con semáforo.
  - Disponibilidad.
  - Incidencias en curso con tiempo estimado.
  - Mantenimientos programados y su historial.
- **Proyecto en vivo:**
  - Roadmap (en curso, próximo, entregado) con demos y vídeos por entrega.
  - Presupuesto consumido frente a previsto con previsión al cierre.
  - Riesgos en lenguaje de negocio.

### 4. Asistente de la cuenta y votación
- **Asistente sobre los datos de SU cuenta:**
  - Ejemplos de lo que responde: incidencias, gasto por fase, decisiones de reuniones.
  - Abre peticiones en lenguaje natural.
  - Solo herramientas de lectura acotadas por cliente, con permisos y auditoría.
  - Reutiliza el asistente del portal y MCP.
- **Votación de peticiones:** el cliente vota peticiones de su empresa y ve en qué versión entran, con aviso al salir.
  Alimenta «necesidades de producto» del FDE.

### 5. El resto
- **Documentación viva compartida:** actas, arquitectura, manuales y runbooks, con versiones, comentarios y búsqueda
  semántica.
- **Reuniones:**
  - Agenda y reservas con el equipo.
  - Videollamada y grabación con consentimiento (ya existe).
  - Actas con decisiones y tareas generadas por IA, que se convierten en peticiones o tareas.
- **Formación y adopción:** cursos y vídeos por rol, certificados y % de adopción de sus usuarios.
- **Autoservicio:**
  - Alta y baja de usuarios con su SSO.
  - Catálogo de servicios con precio y plazo.
  - Pedidos de horas o bolsas con aprobación interna del cliente.
- **Integración con sus herramientas:**
  - Avisos a Teams o Slack.
  - Sincronización con su Jira o ServiceNow.
  - API y webhooks del cliente.
  - Exportación a su BI.
- **Cumplimiento para su auditor:** SLA certificados, informes de seguridad, RGPD (sus datos, retención y exportación)
  y evidencias descargables.
- **Apariencia:**
  - Marca blanca completa (dominio y correos con su imagen).
  - Primer acceso guiado, sin pantallas vacías.
  - PWA instalable con notificaciones.
  - Comparativa anónima con clientes similares (mínimo de clientes para que sea anónima, configurable).
- **Modo demostración para ventas:** con los datos de la demo de 10 años (fila 74).

### 6. Centro de alertas (seguridad y avisos)

**En el back:**
- **Contenido de cada alerta:**
  - tipo: `amenaza`, `vulnerabilidad`, `phishing`, `mantenimiento`, `novedad` o `buenas_practicas`;
  - gravedad: `info`, `aviso` o `critica`;
  - título y cuerpo en los 8 idiomas, con traducción asistida;
  - pasos para el usuario y enlaces;
  - vigencia desde/hasta y fuente (CVE, CERT, fabricante o equipo propio).
- **Destinatarios:**
  - todos los clientes o una lista de clientes;
  - los clientes con un producto o despliegue afectado (`cliente_despliegues` del FDE y productos de la CMDB);
  - un rol dentro del cliente;
  - personas concretas.
- **Circuito obligatorio:** borrador → revisión → **aprobación** → publicada → caducada o retirada. Va con el motor
  de aprobaciones común, en un tipo nuevo, con SoD: quien redacta no aprueba. **Nada llega al portal sin aprobar.**
- **Entrada automática opcional:** de fuentes de amenazas (CVE/NVD, CERT, fabricantes, configurables). Entran solo
  como **borradores**, cruzadas con la CMDB de cada cliente para proponer destinatarios.

**En el portal:**
- **Dónde se ve:** banner si es crítica, campana (bandeja común `notifications`) y sección «Alertas» con las vigentes
  y el historial.
- **Acuse de cada usuario:** «leída» y, si se pide, «medida aplicada».
- **Seguimiento en el back:** de lectura y aplicación por cliente y por persona, con reenvío a quien no la ha visto.

### 7. Formación del portal (gestión en el back, por cliente y por usuario)

- **Reutiliza** `Course`, `CourseEnrollment` y `Certification`, ampliados con destinatario cliente o usuario del
  portal.
- **Tipos de contenido:** curso, documento, presentación, vídeo, enlace, cuestionario y ruta (serie ordenada).
  Cada uno lleva idioma, duración, nivel, etiquetas, versión y caducidad.
- **Circuito de publicación con aprobación:** borrador → aprobado → publicado.
- **Asignación en 4 niveles:**
  1. todos los clientes;
  2. un cliente;
  3. un grupo o rol del cliente (p. ej. usuarios clave o administradores);
  4. una persona.

  Cada asignación es **recomendada u obligatoria**, con plazo.
- **Reglas automáticas:**
  - ruta de bienvenida al dar de alta un usuario del portal;
  - curso asociado a una alerta (p. ej. phishing);
  - formación de uso al crear un despliegue.
- **Seguimiento:**
  - avance por persona y por cliente;
  - notas de cuestionarios;
  - certificados emitidos y caducados;
  - recordatorios.
- **Informe por cliente:** sirve de evidencia para su auditor y alimenta la «adopción» del bloque 5.
- **En el portal, «Mi formación»:**
  - primero lo obligatorio con su plazo, después lo recomendado;
  - visor integrado de documentos, presentaciones y vídeos con avance guardado;
  - cuestionarios, certificados descargables y «Mis certificados».
- **Responsable de formación del cliente:** ve el avance de su gente y puede pedir formación.
- **Capacidades:**
  - `portal.alertas.gestionar`, `portal.alertas.aprobar` y `formacion.gestionar`;
  - en el cliente, el papel «responsable de formación».

### Almacenamiento de contenidos (regla para todo el portal)

**Todo fichero va por `app/services/s3_service.py`.** Eso incluye vídeos, presentaciones, documentos, adjuntos,
informes ejecutivos, certificados y evidencias. Nunca se escribe directo a disco desde un servicio nuevo.
- **Con S3 configurado** (`AWS_S3_*`, incluido `AWS_S3_ENDPOINT_URL` para MinIO u otro S3 compatible):
  - todo va al bucket;
  - la descarga y el *streaming* de vídeo se hacen con URL firmada y caducidad (`S3_URL_EXPIRATION_HOURS`), sin pasar
    por la API.
- **Sin S3:** respaldo local en `uploads/`, solo para pruebas y demo, con:
  - límite de tamaño por fichero y por tipo, desde ajustes;
  - **cuota total local** con aviso al llegar a un % configurable y rechazo con código de error al superarla, para
    que el disco no se llene;
  - aviso visible en Configuración de que se está en almacenamiento local.
- **Paso a S3 en cuanto se pueda:**
  - herramienta de migración idempotente (`scripts/migrar_almacen_a_s3.py` y opción en `setup`) que sube lo de
    `uploads/` al bucket;
  - verifica el *checksum*, actualiza las referencias y borra lo local solo tras verificar;
  - reanudable y con informe.
- **Demo:** ficheros pequeños generados (PDF y PPTX ligeros). Los vídeos van como enlaces o clips mínimos; nada de
  binarios grandes.

## Demo

La siembra de 10 años añade, para cada cliente de ejemplo:
- valor publicado e informes ejecutivos de meses anteriores;
- aprobaciones de cliente;
- facturas con cobros;
- estado y mantenimientos;
- votos;
- cursos y adopción;
- alertas de 10 años (amenazas de cada época) con acuses;
- catálogo de formación con asignaciones en los 4 niveles, avance y certificados por usuario del portal.

## Documentación

Documento del portal, CHANGELOG, PENDIENTE 76, `docs/INVENTARIO_GRC_BPM.md` y `docs/BPM.md`. Procesos nuevos:
- aprobación por el cliente;
- pago online;
- informe ejecutivo;
- votación.

RGPD:
- votos, uso y adopción son datos personales de usuarios del cliente;
- la retención se fija en ajustes;
- exportación en «mis datos».
