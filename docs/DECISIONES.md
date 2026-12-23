# Decisiones del usuario y especificaciones aprobadas

Registro único de lo que el usuario ha decidido o aprobado, con fecha y el motivo en una línea. Lo que falta por
hacer está en [`docs/auditoria/PENDIENTE.md`](auditoria/PENDIENTE.md). Las decisiones numeradas de cada módulo
(D1–D15 del gestor documental, D1–D14 de Auditorías, D1–D9 del motor analítico) se detallan en su propuesta
(`docs/propuestas/`, sección «Decisiones del usuario»).

## 1. Forma de trabajar (reglas permanentes)

| Fecha | Decisión | Motivo |
|---|---|---|
| 22-11-2026 | Máximo 3 agentes a la vez; el siguiente solo cuando acaba uno. | Con 7 se cortaron todos al llegar al límite de uso de 5 h. |
| 22-11-2026 | Sin tests mientras se trabaja; prueba general final obligatoria siempre antes de subir o dar algo por hecho. | Una sola pasada, medida, en vez de pruebas sueltas. |
| 02-12-2026 | Pruebas eficientes: medir la RAM antes, `-n 2`, una pasada y luego solo los ids fallados, con límite de tiempo y sin procesos colgados. | Evitar bloqueos de la máquina. |
| 30-11-2026 | Documentación, GRC (auditoría, RGPD, retención, privilegios, SoD) y BPM al día en cada cambio, también en lo antiguo. | «Todo siempre ha de estar en GRC y BPM además de la documentación.» |
| 30-11-2026 | Nunca identificadores en pantalla ni en salidas (UUID, ids, `*_id`, nombres técnicos): siempre código y nombre. | Un identificador no le dice nada a la persona. |
| 24-11-2026 | Diseño estándar: lo mismo igual en todas partes; se arregla en el kit y su vigilante, nunca solo en la captura. | Coherencia y que no vuelva a romperse. |
| 24-11-2026 | Enlaces a Configuración desde otras pantallas con `AvisoDeConfiguracion`: con permiso, aviso y enlace; sin permiso, «Pídeselo a tu administrador». | Evitar enlaces que acaban en 403. |
| 29-11-2026 | `.env` solo en local, nunca en GitHub; se versiona `.env.example`; no hay `.env.produccion`. Los secretos que estuvieron en el historial se cambian. | Cambia la decisión anterior de versionarlo. |
| 02-12-2026 | Commit y push solo cuando el usuario lo pide; directo a `main`, sin ramas ni copias de repositorios. | Un solo desarrollador, un solo árbol. |
| 01-12-2026 | «Nada parcial, no inventar ni mentir»: lo que no está completo y probado no está hecho; se mide, no se supone. | Fiabilidad del estado que se informa. |
| 23-11-2026 | Cambios estándar del CAB: catálogo de modelos preaprobados. Fuentes de Google en local. Oportunidades canceladas como en el mercado (fuera del pipeline y de la tasa de éxito, mostradas aparte). | Estándar de mercado y sin dependencias externas en el navegador. |
| 22-11-2026 | Operadores es/en/zh obligatorios; el portal de clientes con 8 idiomas (es, en, fr, de, pt, it, pl, zh). Orden del idioma: usuario, empresa, navegador, inglés. | Alcance de los clientes; ver [`I18N.md`](I18N.md). |
| 02-12-2026 | Los lanzadores `setup.bat` y `setup.sh` son la entrada, iguales y siempre al día, con una sola cabeza de Alembic; Docker por defecto (= producción). | Que funcionen igual en cualquier máquina. |
| 17-12-2026 | **Todo se abre, se edita y se enlaza.** Toda fila o tarjeta se abre; lo que el servidor deja editar se edita en su pantalla; nada que parezca pulsable está muerto; lo relacionado son enlaces con código y nombre; los indicadores filtran. Detalle en §13. | El usuario: «no puedo mirar en profundidad nada ni editar»; «revisa todo para que esto no pase en ninguna parte». |

## 2. Producto y arquitectura

| Fecha | Decisión | Motivo |
|---|---|---|
| 29-11-2026 | El núcleo analítico vive dentro de contecflow (módulo `analitica`); BI sin duplicados; Nexus lo usa. D1: híbrido, PostgreSQL en directo y almacén DuckDB por empresa con enrutado automático. Nada del producto de origen queda en la solución. | Un solo motor y una sola capa legible. |
| 30-11-2026 | Gestor documental: opción B (núcleo fusionado con Documentos, KB, wiki y Nexus; pgvector; se retira primero el conector externo; portal y medios en la última fase). | Medido: ≈ 46 % ya existía; el resto se integra sin segundo producto. |
| 30-11-2026 | Auditorías: módulo propio con un motor de formularios común que unifica Certificaciones; PWA sin conexión; GPS apagado por tipo. | Un solo sitio para todo tipo de auditoría. |
| 30-11-2026 | Todo flujo de cualquier editor aparece solo en el BPM con diagrama, versiones, responsable, cifras y enlace al editor; se unifican los motores de flujo (D-01). | Una sola vista y un solo motor. |
| 30-11-2026 | Del inventario de duplicados (44 casos) se hace todo «completo y perfecto»; se quedan con su motivo medido D-33, D-34, D-42 y D-43. | Ver `docs/propuestas/DUPLICADOS.md`. |
| 24-11-2026 | Superadmin con empresa elegida (motivo, caducidad, auditada) y registro agregado de lecturas (B2 + A3 de `docs/seguridad/multitenant.md` §5.1). | Acceso privilegiado trazable sin ahogar la auditoría. |
| 23-11-2026 | Los módulos nuevos nacen permitidos en el GRC (alta por plan o licencia, no por GRC). | Estándar del mercado. |
| 23-11-2026 | El agente de IA tiene dos bucles a propósito: SSE en el endpoint y worker en el bucle. Comparten herramientas y aprobación. | Sirven transportes distintos. |
| 23-11-2026 | La predicción de burnout es orientativa y sin decisión automatizada: no aplica el art. 22 del RGPD; la base legal y la DPIA las documenta el responsable. Se presenta como `rule_based`. | No es ML y no decide por nadie. |
| 23-11-2026 | Antivirus desactivable por configuración (resultado «skipped»); si está activado y caído, bloquea la descarga (`unavailable`). | Funcionar en desarrollo sin cerrar el hueco en producción. |
| 23-11-2026 | El cross-filter de analítica ad hoc se queda en memoria, acotado por el tope de filas. | Suficiente al volumen actual. |
| 23-11-2026 | DSR de rectificación y restricción: se confirman a mano (restricción con 422 y motivo). `httpx` directo admitido en tipos de cambio (hosts fijos BCE y OER). | Estándar y salida ya revisada. |
| 24-11-2026 | Chat del portal: llamadas y videollamadas solo las inicia el operador (`clientes.llamar`); el cliente acepta, rechaza y cuelga; sin grabación. | Control de la empresa sobre las llamadas. |
| 30-11-2026 | Firmas SSH de revisiones y versiones obligatorias en producción (opcionales en desarrollo); `scripts/release.py` se niega sin firma de un firmante permitido. | Cadena de suministro y requisito de SOX/ISO 27001/62443-4-1. |
| 30-11-2026 | «Certificar contecflow» (JIT, zonas y conductos, cierre de periodos común, amenazas, intrusión, DR): sí, como ronda completa tras el cierre. | Cierra las carencias grandes de la certificación. |
| 30-11-2026 | La sesión del móvil sin conexión no se guarda en el dispositivo (la PWA no recupera sesión recargada sin red). | Seguridad: no hay perfil fuera de memoria. |
| 30-11-2026 | Docker incluye de serie LibreOffice y la transcripción local (`CON_OFIMATICA=1`, `CON_EXTRAS_DOCUMENTOS=1`). | Documentos y medios funcionan sin pasos extra. |
| 01-12-2026 | docling descartado: mismo texto que pypdf (+2,6 %), 71 tablas, pero 32 s por página (~580×), pico de 2,5 GB y roto con los pines; sigue la opción `CONOCIMIENTO_DOCLING`. | Medido con 21 PDF públicos (96 páginas); ver `docs/DOCUMENTOS.md` §27.5.1. |
| 01-12-2026 | La IA puede proponer respuestas de cuestionarios en PIR y auditorías (desde incidente, cronología o evidencias ya subidas), siempre revisadas y confirmadas por una persona; nunca en evaluaciones de desempeño, actas ni formularios públicos. Función propia en el Hub de IA, con su gobernanza (clasificación; solo IA local por encima del tope). | Ahorra trabajo sin decidir por nadie; ver `docs/AUDITORIAS.md` §16.8.6. |
| 02-12-2026 | «Del ticket al PR»: host Docker dedicado para los agentes en producción (decisión del usuario); prueba real de punta a punta más adelante. | Aislar el código del cliente. |
| 09-12-2026 | BPM: se retiran las plantillas globales (opción a de PENDIENTE 38). Todo proceso BPM pertenece a una empresa; no existen procesos sin empresa (`bpmn_processes.organization_id` NOT NULL, migración 280). | `bpmn_process_versions` ya exigía `organization_id` NOT NULL (una global no podía tener versión) y coherencia multitenant: todo dato con empresa y RLS. |

## 3. Certificaciones (24-11-2026)

| Decisión | Motivo |
|---|---|
| Catálogo: identificador de cada control con descripción redactada por nosotros; cada empresa puede importar el texto oficial con licencia; NIS2 y SOX van enteras. | ISO 27001, IEC 62443, VDA ISA y COSO tienen derechos de autor. Aviso legal en [`CERTIFICACIONES.md`](CERTIFICACIONES.md) §15. |
| Auditores externos: acceso temporal de solo lectura por el portal, limitado al programa que les toque y con todo lo que consultan auditado; también pueden recibir el paquete exportado y firmado. | Control y rastro de lo que ve un tercero. |
| Certificar contecflow: alcance SaaS e instalado en casa del cliente; revisión independiente por versión (no por commit) antes de producción, SBOM y versiones firmadas; en el día a día se sigue sin ramas. | Sin revisión independiente no se pasa SOX, ISO 27001 ni 62443-4-1. |
| Niveles: TISAX AL3 con protección de prototipos; IEC 62443 completa (2-1, 3-2, 3-3, 4-1 y 4-2) con SL objetivo configurable por zona. | Alcance pedido. |

## 4. Sistema de actualizaciones (especificación aprobada 02-12-2026; construido 09-12-2026, PENDIENTE 53)

Apartado «Actualizaciones» en Configuración. Va antes de la auditoría final.

- **Origen y vistas.** Consulta la versión publicada de verdad (GitHub Releases del repositorio u origen configurable)
  y muestra la versión instalada, las disponibles y sus mejoras (notas de la versión o CHANGELOG).
- **Política N-1.** Dos versiones mayores al año. Nunca se puede quedar a más de una versión mayor de la última
  publicada. Si hay que saltar varias, se pasa obligatoriamente por cada versión mayor intermedia (con la 5 publicada y
  la 3 instalada, primero a la 4); nunca se salta una.
- **Aceptación.** La acepta una persona autorizada (capacidad de plataforma, con SoD). Todo lo demás es automático:
  descarga y verificación de firma y huella (versiones firmadas de `scripts/release.py`), copia previa (base de datos
  y ficheros), migraciones con `scripts/migrar.py`, reinicio de servicios en local y Docker, comprobación de salud y
  vuelta atrás automática si falla.
- **Avisos.** En la aplicación cuando haya versión nueva, y aviso de obligatoriedad cuando la instalación quede fuera
  de N-1.
- **GRC, BPM y documentación.** Auditoría de cada consulta, aceptación y actualización; registro de versiones; control
  de cambios (CAB) opcional; BPM del proceso; DESPLIEGUE, README y manual de usuario; es/en/zh; multitenant (la
  versión es de la instalación y solo decide la plataforma).
- **Prueba.** De punta a punta con dos versiones reales de prueba.

## 5. Igualar el gestor documental con el producto de referencia (03-12-2026, pendiente, ~3-4 jornadas)

Medido el 03-12: el índice usa TF-IDF (no hay vectores; búsqueda solo por texto), sin visión (imágenes solo con OCR) y
el vídeo solo con audio. **Regla (usuario, 03-12-2026): contecflow es agnóstico de IA**, como el gestor documental de referencia: cada empresa
elige entre todos los proveedores que existan (nube o local) para chat, agentes (también del ticket al PR), vectores,
visión, voz a texto y cualquier uso futuro de IA en toda la plataforma, con la lista de
modelos pedida al proveedor; ningún paso de abajo impone un proveedor, los locales son una opción más y el camino para lo
confidencial. Orden aprobado:

0. Catálogo único de proveedores igual al del gestor documental de referencia (~20 + cualquier compatible con OpenAI + locales) con
   descubrimiento de modelos, y vectores con todos los que los ofrecen. **Hecho 04-12-2026** (PENDIENTE 8): 25 tipos en
   `ai_models.json` `_proveedores`; también voz a texto, ticket al PR y pantalla; vigilante `test_ia_agnostica_vigilante.py`.
1. Servicio de IA local Ollama en el stack (contenedor, volumen persistente de modelos, descarga una vez, controles de
   memoria y disco, sin internet). Medido: con 4 procesos de API y 4 de worker, cargar el modelo en cada uno serían
   ~18 GB con bge-m3; Ollama lo carga una vez y cuenta como IA local para lo confidencial (`proveedores.es_local`).
2. Vectores multilingües bge-m3 vía Ollama como valor por defecto local (cambiable por cualquier otro proveedor), reindexar,
   medir memoria y tiempo, prueba real; decidir si `sentence-transformers`/`torch` salen de la imagen.
3. IA local Qwen2.5 (7B/3B) para responder sobre lo confidencial sin salir de la empresa.
4. Visión Qwen2.5-VL: describir imágenes y fotogramas e indexar la descripción.
5. CLIP: vectores de imagen para buscar fotos por texto y por parecido.
6. Tablas de PDF: volver a medir docling en contenedor aparte o buscar alternativa.
7. Detección de datos personales (PII) antes de indexar (RGPD).

Cada paso: medir antes y después, GRC (nada confidencial a IA externa), es/en/zh, docs (DOCUMENTOS, DESPLIEGUE,
README) y tests.

## 6. Orden de la cola (02 y 03-12-2026)

Completar todo lo parcial; IA que propone respuestas (§2); certificar contecflow; sistema de actualizaciones (§4);
auditoría completa final (código, código muerto, arquitectura, seguridad, usabilidad, hardcodeado y diseño, con la
revisión uno a uno de los hallazgos de la línea base multitenant, la revisión de seguridad de
`TenantSession.execute` y la de capacidades y SoD); refactor de las funciones de complejidad > 10 registradas en
`tests/test_complejidad_no_empeora.py` (lo último); prueba completa de la suite en una pasada y corregir; subir. El
detalle y el estado están en [`auditoria/PENDIENTE.md`](auditoria/PENDIENTE.md).

## 7. Privilegios y SoD: cerrar todos los huecos de la revisión (09-12-2026)

Decisión del usuario (09-12-2026) sobre la revisión del PENDIENTE 59 (`docs/seguridad/guardas_por_capacidad.md`
§«Revisión del 09-12-2026»): **cerrar todos los huecos**, aunque cambie quién ve o aprueba.

- Lecturas: SOC (12) → `soc.administrar`; ABAC (3) → `gobierno.administrar`; tarifas (3) → `tarifas.gestionar`;
  hitos de rentabilidad → `finanzas.gestionar`; rendimiento por agente → `sd.gestionar`; sesiones de voz (2) →
  `sd.administrar`; histórico 360 → `_can_view_subject` (la persona, su responsable directo, RRHH, admin).
- SoD (quien prepara no aprueba): aceptar la discrepancia de una factura de ALM (no quien la registró); aprobar una
  línea base de software (ni quien la creó ni quien cambió sus reglas; en la instancia, no quien cargó la
  configuración); aceptar o rechazar un entregable (no quien lo entregó, `delivered_by`, migración 285); aprobar el
  análisis de causa (no el responsable del problema); rechazar una solicitud RGPD (ni el interesado ni quien la registró).
- Cada intento bloqueado deja rastro en la cadena de auditoría común aunque la empresa no tenga regla SoD de ese módulo.


## 8. Sin credenciales ni servidores externos: solo Docker en la máquina del usuario (09-12-2026)

Decisión del usuario (09-12-2026): «no te puedo dar más que levantes dockers en mi máquina, nada más; hay que hacerlo».
No habrá cuentas, tokens, servidores, red corporativa con proxy, KMS de nube, empresa de pruebas de intrusión ni entorno
de recuperación. Lo que dependía de eso se hace **con emuladores en Docker** (en la máquina del usuario o, si el entorno
del agente tiene Docker, allí) y, cuando no existe emulador fiel, **con dobles en los tests y el código listo** para que
baste con meter la credencial en el registro cifrado de la empresa. Ningún punto queda parado esperando credenciales.

| Punto | Cómo se cierra sin credenciales |
|---|---|
| 44 | Proxy con inspección TLS emulado con `mitmproxy` en Docker (CA propia) + repositorio Git local (Gitea en Docker) para ver salir el PR |
| 45 | Código de GitLab completo (MR en borrador, estados, token) probado contra GitLab CE en Docker; repositorio grande generado |
| 46 | El «host dedicado» es un Docker aislado en la máquina del usuario (red propia, sin acceso a la base de datos), con su guía de despliegue |
| 47 | Con emulador en Docker: Alertmanager/Prometheus, IMAP (GreenMail), SSH (OpenSSH), WinRM no (solo dobles), k8s (kind/k3s), STT (Whisper local), BCE (red pública sin clave), NVD/OSV/EPSS/KEV (red pública). Sin emulador fiel, con dobles y código listo: Jira, Xero, QuickBooks, Qualys, Tenable, Salesforce, Graph/M365, Twilio, Teams, EDR, vSphere, Azure, GCP, OpenExchangeRates |
| 48 | Playwright contra la aplicación en Docker (no necesitaba credenciales) |
| 54 | Código completo (agente U); KMS probado con LocalStack (AWS KMS) y HashiCorp Vault en Docker; pruebas de intrusión **automáticas** (OWASP ZAP y nuclei en Docker) en lugar de una empresa externa; prueba de recuperación real con Docker (copia, borrado, restauración, RTO/RPO medidos) |

Lo que solo puede dar alguien de fuera (prueba de intrusión manual por terceros, cuentas reales de cada proveedor) queda
anotado como **mejora futura opcional**, no como pendiente que bloquee.


## 9. Idioma por defecto — **DECIDIDO por el usuario el 10-12-2026** (propuesta medida, PENDIENTE 55 [A3], 09-12-2026)

**Decisión (10-12-2026, palabras del usuario):** «hemos de ser coherentes, si por localización está en España pero el
navegador está en inglés pues en inglés, pero siempre damos la posibilidad de que el operador ponga el idioma que
quiera; esto ha de ser muy user oriented». Valor de fábrica de `DEFAULT_LANGUAGE`: **`en`**.

Cadena resultante (una sola, igual en backend y frontend): (1) el idioma que la persona eligió a mano (siempre manda y
siempre se puede cambiar) → (2) el idioma del navegador, si está entre los admitidos → (3) el de la empresa → (4)
`DEFAULT_LANGUAGE` de la instalación (`en`). Orden confirmado por el usuario el 10-12-2026. El literal queda en una
constante por lado. Se aplica en el PENDIENTE 64.

**Aplicado 10-12-2026 (PENDIENTE 64).**
- **Backend:** una constante, `formato_regional.IDIOMA_DE_RESPALDO`, que sale de `settings.DEFAULT_LANGUAGE` (el único
  literal es el default `en` de `app/core/config.py`; `textos_de_salida` la reexporta). Una función,
  `formato_regional.resolver_idioma(elegido, navegador, empresa, admitidos=...)`, y sus atajos: `idioma(db, user_id,
  org_id, navegador=...)` (el navegador solo si la persona es quien pide: para escribir a otra no cuenta),
  `idioma_de_quien_pide(db, usuario)` e `idioma_en_curso(idioma)` (sin idioma, el de la petición —`X-Idioma`, que la
  interfaz ya resolvió con la cadena, o `Accept-Language` por orden de `q`— y si no, la instalación). Empresa =
  ajuste `DEFAULT_LANGUAGE` que eligió (grupo `locale`) o, si no, `Organization.locale`.
- **56 parámetros `idioma="es"` medidos** (A3 estimó ~12): 50 (analítica, demanda, PIR, certificaciones, cuaderno,
  auditorías, `pir_combinada`) pasan a `None` resueltos con `idioma_en_curso`; se quedan 5 de
  `formularios/adaptadores.py` (copia congelada en la migración 242: ahí `es` es el idioma fuente del contenido) y 1 de
  `ausencias/ejemplos.py` (otro frente), con su motivo en el vigilante.
- **Frontend:** una constante, `IDIOMA_DE_RESPALDO = 'en'` en `frontend/src/i18n/cadenaDeIdioma.ts`, y una función,
  `resolverIdioma({elegido, navegador, empresa, instalacion}, admitidos)`; la usan los operadores (es/en/zh,
  `idiomaDeOperador`) y el portal (sus 8, `idiomaInicialDelPortal`). `/users/me/preferences` y la ficha del portal
  devuelven ahora `language` (solo lo elegido a mano) más `idioma_de_la_empresa` e `idioma_de_la_instalacion`; antes
  `language` mezclaba la elección con la empresa y la empresa tapaba al navegador.
- **El operador siempre puede cambiarlo** (Perfil › Idioma o el selector; se guarda en su perfil, normalizado:
  `pt-BR` → `pt`; vacío vuelve al automático; un código que no es idioma, 422).
- **No se toca** el castellano como idioma FUENTE de los catálogos y formularios (`IDIOMA_FUENTE`, las claves `"es"`
  de los textos, el idioma base de los formularios): es el idioma en que se escriben, no un respaldo.

Propuesta original (para el registro):

No es una decisión tomada: es la propuesta para que el usuario la confirme o la cambie. Mientras tanto no se toca nada.

**Medido hoy:** `DEFAULT_LANGUAGE=es` en `.env.example` y `config.py`; `IDIOMA_DE_RESPALDO = "es"` en dos constantes del
backend (`textos_de_salida.py`, `formato_regional.py`); 7 respaldos `|| 'es'`/`?? 'es'` en el frontend (`utils/helpers.ts`
×2, `services/api/clienteBase.ts`, auditorías ×2, `IntakeFormPage`, …); ~12 parámetros `idioma: str = "es"` en
`app/services/formularios`, `pir` y `certificaciones`; y el chunk de idioma del frontend ya trata el inglés como el
que se carga primero (A1, PENDIENTE 55). Es decir: el servidor cae al castellano y el navegador no siempre.

**Propuesta:** una sola cadena para todo — idioma de la persona → idioma de la empresa (`DEFAULT_LANGUAGE` por
empresa, ajuste en vivo del grupo `locale`) → idioma del navegador (solo en pantallas sin sesión) → `DEFAULT_LANGUAGE`
de la instalación. El literal `'es'` queda en **una** constante por lado (backend y frontend), y los ~12 parámetros
`idioma="es"` pasan a `None` resueltos por esa cadena. El valor de fábrica de `DEFAULT_LANGUAGE` sigue siendo `es`
salvo que el usuario diga otro (por ejemplo `en`, para instalaciones fuera de España).

**Qué decidir:** (1) si se acepta la cadena; (2) el valor de fábrica de `DEFAULT_LANGUAGE` (`es` o `en`).

## 10. Umbral de cobertura — **DECIDIDO por el usuario el 10-12-2026: solo informe** (propuesta medida, PENDIENTE 55 [A4], 09-12-2026)

**Decisión (10-12-2026):** «solo informe: se mide, se enseña y si baja se pregunta». Sin trinquete ni suelos que
hagan fallar nada: `./setup.sh cobertura` mide backend y frontend y, si una cifra baja respecto a la última medida
guardada, lo dice y se pregunta al usuario antes de seguir. **Ficheros nuevos y pantallas (confirmado el 10-12-2026):**
tampoco hay mínimo fijo: se informa de la cobertura de cada fichero nuevo (backend y frontend) y se pregunta qué se
quiere hacer; el porcentaje (10 % o 100 %) es decisión de quien opera, no del código.

Propuesta original (para el registro):

No es una decisión tomada: es la propuesta para que el usuario la confirme o la cambie. Mientras tanto
`./setup.sh cobertura` (`scripts/cobertura.py`) sigue sin umbrales.

**Medido hoy** (suite entera por lotes, `-n 4`, cobertura de líneas; detalle en
[`auditoria/55_TESTING_Y_USABILIDAD.md`](auditoria/55_TESTING_Y_USABILIDAD.md) §5):

| | Líneas | Cubiertas | Detalle |
|---|---:|---:|---|
| Backend (`app/`, pytest) | 194.702 | **78 %** | modelos 99,4 %, esquemas 97,9 %, `core` 88,1 %, API 79,1 %, servicios del Service Desk 75,4 %, colaboración 65,0 %; 124 ficheros de 20 o más sentencias por debajo del 50 % y 1 al 0 % |
| Frontend (`src/`, vitest) | 51.369 | **16,1 %** | `utils` 89,2 %, `lib` 76,5 %, `hooks` 44,7 %, componentes 15,2 %, páginas 9,8 % (las pantallas se prueban sobre todo con los e2e de `tests_e2e/`, que no entran en esta cifra) |

**Propuesta:** un trinquete como el de la complejidad, no un número redondo que haya que alcanzar: el suelo es lo
medido (backend 78 %, frontend 16 %), solo puede subir y se comprueba en la prueba general (punto 62) con
`./setup.sh cobertura --umbral` (sale con error si baja). Además, que lo nuevo nazca cubierto: un fichero nuevo de
`app/` de 20 o más sentencias, al menos al 80 %. Subir el suelo del frontend (páginas al 10 %) depende de cuánto
se quiera probar en vitest y no solo en los e2e.

**Qué decidir:** (1) si se acepta el trinquete con los suelos medidos; (2) el mínimo para ficheros nuevos (80 % o
otro); (3) si el frontend lleva suelo o solo informe.


## 11. Informe de cumplimiento: verificación de la cadena — **DECIDIDO por el usuario el 10-12-2026**

Propuesta de la auditoría 55 [A1] §3 (el informe GRC verificaba la cadena HMAC entera en cada apertura: ~1,7 s con 60.067 filas, creciendo). **Decisión:** punto de control verificado por el beat (cada noche) + verificación solo del tramo nuevo al abrir el informe; la evidencia indica «cadena verificada hasta la fila X (fecha) y tramo nuevo verificado ahora». Se aplica en el PENDIENTE 71. **Aplicado 10-12-2026**: tarea del beat `auditoria_verificar_cadena` (horario `AUDIT_CHAIN_CHECKPOINT_HOUR`/`_MINUTE`), tabla `audit_chain_checkpoints` (migración 309, firmada con HMAC), informe con verificación del tramo nuevo y evidencia es/en/zh; sin punto de control o con más de `AUDIT_CHAIN_CHECKPOINT_MAX_AGE_HOURS`, entera. Detalle en docs/INVENTARIO_GRC_BPM.md §7.16.


## 12. Horas facturables por defecto y estilo del manual — **DECIDIDO por el usuario el 16-12-2026**

- **Horas facturables:** encendidas por defecto en los proyectos de cliente. Regla: las horas siguen a `projects.is_billable`, y un proyecto nuevo con cliente externo nace facturable (`app/models/project.py`). Los existentes no se cambian solos.
- **Manual:** aprobado el estilo de la muestra (tono, detalle y capturas) para todas las páginas; siguen las fases 2 y 3 (PENDIENTE 82).

## 13. Todo se abre, se edita y se enlaza — **DECIDIDO por el usuario el 17-12-2026** (PENDIENTE 88)

Regla para toda pantalla, nueva o existente:

1. **Toda fila o tarjeta se abre** y enseña el registro entero, también en solo lectura para quien no puede editarlo.
2. **Lo que el servidor deja editar se edita en su pantalla.** Si algo ya no se puede cambiar (firmado, facturado,
   cerrado), la ficha lo dice y explica por qué.
3. **Nada que parezca pulsable está muerto.** Una cifra sin destino no se pinta como botón.
4. **Lo relacionado es un enlace** con código y nombre, nunca un identificador, y solo para quien puede abrirlo.
5. **Los indicadores filtran** su lista o llevan a su pantalla.

Cómo se construye: la ficha abierta va en la dirección (`useFichaEnUrl`, `?id=`), y los destinos se piden a `useIr`, que
no da enlace si la persona no tiene permiso ([GUIA_DE_DISENO.md](GUIA_DE_DISENO.md) §1 y §8.6).

Decisiones tomadas al aplicarla:

- El **importe de un hito** queda fijo desde que se pide su aprobación. El **cliente, el tipo y el inicio de un contrato**
  solo se cambian en borrador.
- El portal del cliente enseña la **descripción de los entregables**, no la de los hitos, que puede ser texto interno.
- Los **estados de proyecto y tarea** cambian de nombre, color y orden, pero no se crean: tableros y transiciones solo
  aceptan los del sistema. Las **etapas del embudo** siguen fijas.
- Vincular un análisis de contrato de la IA con un contrato real necesita una migración: no se ha hecho.

## 14. Logotipo, idiomas del portal e importación desde Excel — **DECIDIDO por el usuario el 21-12-2026** (del PENDIENTE 84)

- **Logotipo:** cada empresa sube el suyo (Ajustes > Marca) y sale en la cabecera de la aplicación, en los PDF y en el
  portal de clientes (PENDIENTE 96).
- **Idiomas:** solo los del portal de clientes se activan o desactivan por empresa (de sus 8); los de operador
  (es/en/zh) siguen siempre activos (PENDIENTE 97).
- **Importar desde Excel:** clientes y contactos, personas, proyectos y tareas, y activos de la CMDB (PENDIENTE 98).

## 15. Métricas de serie certificadas por el producto — **DECIDIDO por el usuario el 22-12-2026** (PENDIENTE 102)

Pregunta: las 287 métricas de serie nacían en borrador y el panel del empleado salía roto al instalar; D9 del motor
analítico dice «solo un administrador certifica, y nunca quien la creó». Respuesta: **las certifica el producto**
mientras sigan como vienen de fábrica (rastro `APPROVE` `analitica.certificar.sistema` en la cadena de auditoría).
D9 sigue rigiendo para las que crea o edita la empresa. La certificación a mano del punto 5 queda sin objeto.
