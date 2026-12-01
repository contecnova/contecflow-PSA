# Propuesta: gestor documental que entiende lo que guarda (¿traer el producto hermano de documentos?)

**Estado:** decisiones del usuario tomadas el 30-11-2026 (§7: opción B). **F0 hecha el 30-11-2026** (conector retirado,
migración `223_retira_gestor_externo`). **F1 hecha el 30-11-2026** (gestor, backend, migración `222_gestor_documental`; manual técnico [docs/DOCUMENTOS.md](../DOCUMENTOS.md), sin probar: tests en `tests/test_gestor_documental_f1.py`). **F2 hecha el 30-11-2026** (índice de conocimiento y preguntas con cita, backend, migración `224_indice_de_conocimiento`; [docs/DOCUMENTOS.md](../DOCUMENTOS.md) §15-§24, sin probar: tests en `tests/test_indice_de_conocimiento_f2.py`; el «6 sitios de vectores → 1» de F4 se hizo ya en F2). **F3 hecha el 30-11-2026** (pantallas; [docs/DOCUMENTOS.md](../DOCUMENTOS.md) §25, sin probar: tests en `frontend/src/__tests__/gestorDocumentalPantallas.test.tsx`). **F4 hecha el 30-11-2026** (fusión: KB, wiki, lecciones y cuaderno —opt-in del dueño— en el índice común; una sola KB; D13; migración `226_fusion_de_conocimiento`; [docs/DOCUMENTOS.md](../DOCUMENTOS.md) §26, sin probar: tests en `tests/test_fusion_de_conocimiento_f4.py`). **F5 hecha el 30-11-2026** (portal, medios con cita por segundo, marca de imágenes y ofimática sin descarga directa, citas en Nexus y NexusAssist, ficha de hito, retirada de la compatibilidad, cola `documentos`, docling y texto por idioma; migración `228_documentos_f5`; [docs/DOCUMENTOS.md](../DOCUMENTOS.md) §27, sin probar: tests en `tests/test_gestor_documental_f5.py`). Todas las fases hechas. Propuesta redactada el 30-11-2026,
con mediciones hechas ese mismo día.
**Pregunta del usuario:** igual que con el motor analítico (`docs/propuestas/MOTOR_ANALITICO.md`), ¿traemos dentro
de contecflow el producto hermano de gestión documental? ¿Todo, una parte o lo dejamos conectado?
**Criterios del usuario:** sin duplicados, sin hardcodear, multitenant (`organization_id` NOT NULL más RLS), medido
(no supuesto), por orquestación de servicios (Celery más el planificador espejo), documentado, BPM y GRC. Si se
trae, en contecflow no quedan ni el conector ni el nombre del producto de origen.

> En este documento, al producto de origen se le llama **«el origen»**. §6 es la lista (con fichero:línea, medida
> antes de retirar nada) de lo que lo nombraba en contecflow; el nombre ya no está escrito en ningún sitio.

Cómo se ha medido:
- Líneas: `wc -l` sobre `.py` / `.ts` / `.tsx` (sin `node_modules`, sin `dist`). Rutas: decoradores
  `@router.<método>(`. Tablas: `__tablename__`. Referencias: `git grep -n -i`.
- El origen se leyó donde está (el repositorio hermano, en su carpeta), sin copiarlo.
- El reparto por módulo del backend del origen sale de un clasificador por nombre de fichero (script fuera del
  repositorio, en el directorio temporal de la sesión). Es orientativo en ±5 % por módulo: algunos ficheros
  sirven a dos módulos.
- No se ha ejecutado ninguna prueba ni se ha tocado código de contecflow.
- Otros dos agentes trabajan a la vez en contecflow (BI y superadmin): algunas cifras de contecflow pueden moverse
  unas decenas de líneas mientras tanto.

---

## Resumen

| Cifra | Valor |
|---|---|
| Backend del origen | **161.053 líneas** Python en `app/` (api, services, core, tasks, models, schemas, db, config_parts). **604 rutas** (el README del origen dice 610 operaciones contando las montadas por otras vías). **125 tablas**, 75 con `tenant_id` propio. 151 migraciones |
| Frontend del origen | 415 ficheros, 135.446 líneas, de las que **44.499 son tipos generados** de OpenAPI y 54.870 son los 6 ficheros de idiomas. Pantallas: 30 páginas más **109 de administración**. React 18 / Vite 8 / Tailwind 3 / React Query 5 (la misma familia que contecflow, pero **sin su kit**) |
| Pruebas del origen | 493 ficheros `test_*.py`, 4.440 funciones de prueba (9.426 casos recogidos según su README), 85 pruebas de navegador (vitest) y 12 de Playwright. 102.273 líneas de pruebas. 24 documentos (23.588 líneas) y 5 auditorías propias |
| Lo que el origen hace y contecflow **no** | Árbol de carpetas con política heredada, tipos documentales con metadatos tipados, papelera, **índice de fragmentos** (troceado, OCR, figuras, vídeo) y **preguntas sobre documentos con cita** (página, párrafo o segundo) con los mismos permisos |
| Lo que el origen hace y contecflow **ya tiene** | Autenticación (OIDC, SAML, WebAuthn, MFA), multitenant, ajustes en caliente, proveedores de IA por función, motor de aprobaciones, BPM, auditoría encadenada, retención y bloqueo legal, RGPD, bot de Teams, transcripción, almacenamiento S3, MCP. Es el **≈ 45 %** del backend del origen (§3) |
| Documentos en contecflow hoy | Módulo Documentos: **2.319 líneas**, 22 rutas, 5 tablas, sin carpetas, sin tipos, sin índice de contenido; el resumen con IA lee solo las 10 primeras páginas (8.000 caracteres) |
| Conocimiento en contecflow hoy | KB del Service Desk 1.395 líneas (21 rutas, 5 tablas, vector opcional en pgvector); wiki 18 rutas y 5 tablas; cuaderno 3.649 líneas, 52 rutas, 9 tablas; colaboración (chat) 11.774 líneas. **Dos KB** en paralelo (`sd_kb_articles` y `ai_kb_articles`, deuda #62) y **6 sitios** que calculan vectores cada uno por su cuenta |
| Conector actual con el origen | 2.465 líneas propias (backend 1.168, frontend 863, test 383, migración 74), 15 rutas, 3 tablas, 8 ajustes, 1 credencial. **Nunca verificado de extremo a extremo** con una aplicación real dada de alta (README §9.5) |
| Restos del origen en contecflow | **344 apariciones en 80 ficheros** (`git grep -i`), más 6 ficheros que usan sus piezas sin nombrarlo (§6) |
| Recomendación | **Opción B**: traer el núcleo de valor (≈ 25.000 líneas de referencia en el origen, que se **reescriben** en ≈ 11.000 de backend y ≈ 5.000 de frontend sobre contecflow) y fusionarlo con Documentos, KB, wiki y Nexus. Retirar el conector. **6 fases, 2–3 agentes, ≈ 3 rondas** (§5) |

---

## 1. Inventario medido del origen

Raíz: `origen/app`. Decisión: **T** se trae (la pieza, adaptada a `organization_id` y al estilo de
contecflow), **A** se adapta (la idea se trae, la pieza se reescribe sobre lo que contecflow ya tiene), **N** no se
trae, **Y** contecflow ya lo tiene.

### 1.1 Backend por módulo

| # | Módulo | Ficheros | Líneas | % | Rutas | Tablas | Decisión global |
|---|---|---|---|---|---|---|---|
| 01 | Gestor documental: árbol, documentos, tipos, metadatos, versiones, papelera, reserva, tachado, favoritos, etiquetas, compartir | 65 | 14.754 | 9 % | 100 | 17 | **A** (núcleo) |
| 02 | Control documental, aprobaciones, GRC, cumplimiento, retención, bloqueo legal, auditoría, registros, formularios, BPMN | 83 | 18.565 | 12 % | 114 | 26 | **Y** casi todo; **A** control documental y disposición |
| 03 | Ingesta: troceado, analizadores, OCR, visión, figuras, vídeo, transcripción, buzones de correo | 47 | 13.114 | 8 % | 6 | 6 | **A** el mínimo (texto, OCR, troceado); **N** visión local y vídeo de URL |
| 04 | Preguntas con cita: RAG, recuperación, búsqueda, conversaciones en streaming, agente, BM25, vectores | 118 | 27.500 | 17 % | 65 | 15 | **A** núcleo (≈ 8.000); **N** el resto |
| 05 | Mejora de respuestas: correcciones, evaluaciones, muestreo, sugerencias, anotaciones | 51 | 10.370 | 6 % | 56 | 11 | **Y** (KB: correcciones, huecos, valoración) |
| 06 | «Studio»: audio, briefings, mapas mentales, quiz, rutas de aprendizaje, cronología, personas, plantillas, transformaciones, notas, TTS | 77 | 15.203 | 9 % | 69 | 14 | **N** |
| 07 | Inteligencia del conocimiento: deriva, contradicciones, grafos, mapas de vectores, ROI, KPIs, salud del índice | 58 | 9.925 | 6 % | 22 | 6 | **N**, salvo salud del índice (**A**, ≈ 300) |
| 08 | Integraciones: Teams, Microsoft Drive, fuentes externas, conectores, webhooks, aplicaciones anfitrionas | 49 | 10.642 | 7 % | 43 | 11 | **N** (contecflow tiene las suyas) |
| 09 | Plataforma: auth, tenants, usuarios, SSO, MFA, ajustes (936), proveedores de IA, observabilidad, colas | 190 | 40.980 | 25 % | 129 | 19 | **Y** / **N** |
| | **Total** | **738** | **161.053** | | **604** | **125** | |

Subpiezas medidas (líneas):

| Subpieza | Ficheros principales | Líneas | Decisión |
|---|---|---|---|
| Núcleo de recuperación y cita | `services/rag*.py`, `services/retrieval/*`, `core/bm25.py`, `core/embeddings.py`, `core/vectors*.py`, `core/reranker.py`, `conversations/confidence.py`, `search/evidence.py` | 7.940 | **A**: búsqueda híbrida sobre PostgreSQL (texto completo más pgvector), citas con página/párrafo/segundo, confianza y «no tengo información suficiente» |
| Conversaciones y streaming | `services/conversations/*`, `api/conversations*.py` | 5.289 | **N**: Nexus ya tiene conversación, streaming y valoración |
| Ingesta (analizar, trocear, encolar, reintentar) | `core/parser*.py`, `core/chunking.py`, `tasks/parse_index*.py`, `tasks/indexing/*`, `core/index_*.py`, `tasks/ingest_dlq.py`, `tasks/reaper.py` | 5.331 | **A**: tarea Celery por versión, con cola de errores y reintento |
| Figuras y visión | `core/figures.py`, `services/vision*.py`, `core/providers/vision_local.py`, `core/images.py` | 3.779 | **N** en la primera entrega (la visión por proveedor que ya usa el resumen de Documentos basta para imágenes sueltas) |
| Vídeo y audio | `core/ytdlp.py`, `core/transcribe.py`, `api/documents_medios.py` | 948 | **A** solo la idea (cita por segundo) con la transcripción que ya tiene contecflow (`app/services/stt/`, 700 líneas); **N** yt-dlp (SSRF reconocido por el propio origen) |
| TTS (8 motores) | `core/providers/tts/*` | 1.565 | **N** |
| Proveedores de IA | `core/providers/*`, `core/llm*.py`, `core/model_router.py` | 5.189 | **Y** (`ai_provider_service`, proveedor por función, tope diario) |
| Ajustes en caliente | `services/runtime_settings*.py`, `config_parts/*` | 9.117 | **Y** (Config. dinámica de contecflow) |
| Autenticación y SSO | `api/auth.py`, `saml.py`, `webauthn.py`, `oauth.py`, `core/oidc.py`, `services/mfa.py`… | 4.251 | **Y** |
| Teams | `services/teams*`, `teams_bot/*` | 4.871 | **Y** (`app/services/teams_bot.py`) |
| Motor de aprobaciones | `services/approval_engine/*` | 3.985 | **Y** (`app/services/approval_engine`, BPM) |
| Control documental | `services/document_control.py`, `doc_versions.py`, `documents_bloqueo.py` | 1.077 | **A**: estados de versión (borrador → en revisión → vigente → obsoleta) sobre `document_versions` |
| Carpetas y permisos heredados | `services/folder*.py`, `services/acl.py`, `api/folders*.py` | 2.801 | **T/A**: el árbol con política heredada y sujetos (persona, grupo, rol) |
| Tipos documentales y metadatos | `services/document_types*.py`, `api/document_types.py`, `api/document_metadata.py` | 1.656 | **T/A** |
| Retención por carpeta y disposición | `services/legal_hold.py`, `folder_policy.py`, `tasks/barrido_de_disposicion.py` | 583 | **A** sobre `app/services/retencion.py` y `app/db/bloqueo_legal.py` |
| Auditoría | `services/audit.py`, `models/audit_event.py`, `exports_auditoria.py` | 1.331 | **Y** (cadena HMAC y exportación Ed25519 de contecflow) |
| GRC y cumplimiento | `services/grc*.py`, `compliance*.py`, `regulatory*.py` | 3.268 | **Y** (GRC, Certificaciones) |
| Almacenamiento | `core/storage.py` (local, S3, GCS, Azure) | 744 | **Y** (`app/services/s3_service.py`, S3 compatible) |
| PII | `services/pii.py`, `sensitive_policy.py` | 411 | **A** la política «qué no sale a un proveedor externo» con la clasificación (§5.9) |

### 1.2 Dependencias externas pesadas del origen

| Dependencia | Para qué | Fichero de requisitos | En contecflow | Decisión |
|---|---|---|---|---|
| Qdrant (servidor) | Vectores con filtro por tenant y área | `requirements.txt` (`qdrant-client`) | No | **N**: pgvector en el mismo PostgreSQL, bajo el mismo RLS. Ojo: el compose usa `postgres:16-alpine`, **sin** pgvector (D3) |
| fastembed / transformers / huggingface | Vectores locales | `requirements.txt` | `sentence-transformers` en `requirements-ml.txt` (opcional) | **A**: un solo servicio de vectores (D5) |
| docling 2.132 (+ docling-core) | Analizar PDF/Office con tablas y estructura | `requirements.txt` | No (`pypdf`, `pypdfium2`, `python-pptx`, `openpyxl`) | **N** en F2; opcional después si se mide que las tablas lo piden (D4) |
| rapidocr / onnxruntime / ocrmac / easyocr | OCR | `requirements.txt`, `-ocr-extra` | `pytesseract` (respaldo del resumen) | **A**: `pytesseract` ya está; no se añade otro OCR |
| faster-whisper, yt-dlp | Vídeo y audio, también de URL | `requirements.txt` | `app/services/stt/` (Azure, Google, OpenAI, Whisper local) | **A** STT propio; **N** yt-dlp |
| torch, qwen-vl, accelerate | Visión local | `-vision-local` | No | **N** |
| kokoro, gTTS, ElevenLabs, Azure/Google TTS | Audio overview | `-tts-*` | No | **N** |
| presidio + spaCy | PII por NER | `-pii-extra` | No | **N** (D6 cubre lo que importa con la clasificación) |
| python3-saml, webauthn | SSO y llaves | `-saml-extra`, `-webauthn-extra` | Sí | **Y** |
| google-cloud-storage, azure-storage-blob | Almacenamiento | `-storage-extra` | S3 compatible | **N** |
| botbuilder | Teams | `-teams` | Sí | **Y** |
| trafilatura, Brave, Tavily | Artículos y búsqueda web | `requirements.txt` | No | **N** |
| Extensión de navegador | Preguntar desde cualquier página | `extension/` (5 ficheros, 356 líneas, MV3, guarda el token en `chrome.storage`) | No | **N** |
| Widget empotrable | Chat en otras webs | `packages/origen-widget` (321 líneas) | El portal de clientes ya es el canal externo | **N** |

### 1.3 Multitenant y autenticación propios del origen

- **Tenant → Dominio → Área → Carpeta → Documento.** `tenant_id` en 75 de 125 tablas; el resto se acota por su
  padre o por usuario. Dos capas automáticas: `app/db/tenant_guard.py` (criterio ORM por `session.info`) y RLS
  (`0119_rls.py`, `0127_rls_fail_closed.py`). Comparten el mismo punto ciego (tablas sin `tenant_id` propio), que
  el origen documenta y cubre con un test de contrato. El índice vectorial lleva `tenant_id` en cada punto.
- **Roles:** `system_admin` (sin tenant), `tenant_admin`, `curator`, `user`, más miembros por área y permisos por
  carpeta y documento (persona, grupo). **Aplicaciones anfitrionas:** credencial de aplicación y canje por token
  delegado (lo que hoy usa el conector).
- **Nada de esto se trae:** contecflow tiene `organization_id` NOT NULL, RLS, capacidades, ABAC y alcance de datos
  por persona. Lo que sí se trae es el **modelo de permisos por carpeta con herencia**, expresado con los sujetos de
  contecflow (persona, equipo, rol, departamento).

### 1.4 Madurez

- **Pruebas:** 9.426 casos pytest, 85 de navegador, 12 Playwright; guardianes de calidad propios
  (`docs/QUALITY_GATES.md`). Cinco auditorías (31-08, 02-09 ×2, 12-10-2026 y hallazgos en JSON).
- **Documentación:** manual en 6 partes (23.588 líneas), diseños por bloque (`DESIGN_gestor_documental.md`: bloques
  1–9 y 12 hechos, firma y edición en sitio pendientes).
- **Estado declarado:** «Producción». 937 commits. Reconoce límites: SSRF de yt-dlp, PII solo por regex, «sin APIs
  públicas» no es el modo por defecto.
- **Consecuencia:** el diseño del núcleo es fiable como **referencia**; el código no se puede trasladar tal cual
  (otro multitenant, otra auth, otros ajustes, otra cola, Qdrant, sin el kit de diseño ni los idiomas de contecflow).

---

## 2. Inventario medido de lo equivalente en contecflow

| Pieza | Ficheros | Líneas | Rutas | Tablas | Qué hace y qué le falta |
|---|---|---|---|---|---|
| **Documentos** (`/documents`, README §18.5) | `services/documents_service.py`, `endpoints/documents.py`, `models/documents.py`, `schemas/documents.py`, `services/reserva_de_documentos.py` | 2.319 | 22 | 5 (`documents`, `document_versions`, `document_permissions`, `document_tags`, `document_access_logs`) | Categoría fija (enum de 8), etiquetas, versiones en S3, permiso lector/editor/admin **por documento**, aprobación por flujo de su categoría, reserva, resumen con IA (10 páginas, 8.000 caracteres, OCR `pytesseract` de respaldo), archivar. **Sin carpetas, sin tipos ni metadatos, sin papelera, sin índice del contenido, sin preguntas.** Enlaza a proyecto, cliente, hito, tarea y ticket con 5 columnas FK |
| Documentos colaborativos | `documents_collab_service.py`, `endpoints/documents_collab.py` | 200 | 3 | 1 (`document_collab_snapshots`) | Instantáneas CRDT (Yjs) de un documento |
| Pantallas de Documentos | `pages/DocumentsPage.tsx`, `pages/documentos/*`, `components/DocumentsPanel.tsx` | 283 + 1.230 + 257 | | | Lista con tarjetas y cajón; panel en fichas |
| **KB del Service Desk** (§24.10) | `service_desk/kb_service.py`, `kb_calidad.py`, `kb_sugerencias.py`, `kb_vectores.py`, modelos | 1.395 | 21 | 5 (`sd_kb_articles`, `sd_kb_article_versions`, `sd_kb_corrections`, `sd_kb_gaps`, `sd_kb_findings`) | Artículos con revisión y versiones, citas `[KB-0001]`, correcciones de experto, preguntas sin respuesta con dueño, caducados y contradictorios. Vector opcional: pgvector si la base lo tiene (migración 116), si no, en Python |
| KB de IA (duplicada) | `models/ai_chat.py:332` (`AIKBArticle`), `services/ai_modules/kb.py` | 137 + modelo | | 1 (`ai_kb_articles`) | Deuda #62 escrita en el propio modelo: dos KB en paralelo |
| **Wiki** (§20.4) | `services/epics_service.py` (parte de sus 934 líneas), `endpoints/epics.py`, `models/epics.py`, `pages/WikiPage.tsx` | parte de 1.506 + 742 | 18 | 5 (`wiki_spaces`, `wiki_pages`, `wiki_versions`, `wiki_templates`, `wiki_comments`) | Espacios, páginas por bloques, versiones, búsqueda, edición simultánea; páginas publicadas al portal |
| **Mi cuaderno** (§19) | `services/cuaderno/*`, `endpoints/cuaderno.py`, `models/cuaderno.py` | 3.649 | 52 | 9 | Tipo OneNote, privado por defecto, adjuntos, IA, RGPD propio |
| **Nexus** (§38) | `services/ai_chat/*`, `endpoints/ai_chat.py`, `ai_chat_service.py`, `ai_tools.py` | 5.680 | 19 | | Chat con contexto de pantalla y **de la KB** (`core_service.py:108-115` usa `kb_calidad.contexto`); agente con herramientas por capacidad (`tool_execution/*`, 17 ficheros); analítica por el motor nuevo. **No lee documentos** |
| Motor analítico | `services/analitica/*`, `endpoints/analitica.py` | 6.585 | | `analitica_*` | Preguntas a datos con métrica certificada y recibo. No tiene ruta documental (el «rag» del origen analítico no se trajo) |
| Motor semántico de tickets | `semantic_engine_service.py`, `semantic_classifier.py`, `endpoints/semantic_engine.py` | 1.999 | 15 | `sem_*` | Asignación por vectores; contiene el cargador del modelo de frases que reutilizan otros |
| Vectores | `semantic_classifier.py:77`, `kb_sugerencias.py:27`, `kb_calidad.py:72`, `lecciones.py:80`, `ai_modules/_base.py:107`, `incident_intelligence_service.py:75` | | | | **6 sitios** que llaman a `encode` por su cuenta |
| Búsqueda (`/search`) | `pages/SearchPage.tsx` | 292 | | | Búsqueda de entidades más el grupo de documentos del conector |
| Retención y bloqueo legal (§15.2) | `services/retencion.py`, `db/bloqueo_legal.py` | 865 | | | 57 tipos (entre ellos `documents` archivados y `connector_calls`); bloqueo por `before_flush` |
| Auditoría encadenada (§15.1) | `services/audit.py`, `db/cadena_auditoria.py`, `db/auditoria_inmutable.py` | 498 | | `audit_logs` | HMAC por empresa, exportación Ed25519, triggers de solo añadir |
| RGPD (§15.3) | `supresion_service.py`, `cab_service/gdpr.py` y un `rgpd.py` por módulo (cuaderno, portal, pir, reuniones, certificaciones) | 656 + ≈ 650 | | | Acceso, rectificación, supresión, portabilidad |
| Firma electrónica | `esign_service.py`, `esign_providers.py`, `signature_pdf.py`, `endpoints/esign.py` | 2.312 | 18 | | Firma de PDF con proveedores |
| Almacenamiento y subida | `s3_service.py`, `core/uploads.py`, `collaboration/_storage*.py`, `_text_extract.py` | 1.177 | | | S3 compatible (versitygw en el compose); validación de tipo, bytes mágicos y tamaño |
| Transcripción | `services/stt/*` | 700 | | | Azure, Google, OpenAI, Whisper local |
| Ficheros guardados en otros módulos | `expense_attachments`, `absence_documents`, `demand_documents`, `notebook_attachments`, adjuntos de chat del portal y del canal de Soporte, grabaciones, documentos de proveedor | | | ≥ 9 tablas | Cada uno con su acceso. **No se fusionan** (D7): se enlazan desde el gestor solo si el usuario lo decide. **Revisado el 01-12-2026 (D-27, migración 257):** los adjuntos de gastos, cuaderno, chat interno, chat del portal, chat en vivo, los documentos del portal del cliente y los de proveedor (y los enlaces de ALM) SÍ pasan al gestor como documentos **propiedad de su módulo** (`documents.modulo`), con el acceso de su módulo y fuera de las listas y del índice del gestor ([DOCUMENTOS.md](../DOCUMENTOS.md) §28). `demand_documents` (fichero propio) y las grabaciones siguen en su módulo (fuera del encargo D-27); los documentos de ausencia ya guardaban su fichero en el gestor |
| Conector con el origen | §6 | 2.465 | 15 | 3 | Panel de documentos en 7 fichas, búsqueda, preguntar a la carpeta de una ficha |

Contexto: contecflow tiene 323.735 líneas Python en `app/`, 586 tablas, 167 migraciones y 1.481 rutas
(`tests/test_guardas_deniegan.py:286`).

---

## 3. Matriz de solapes por función

| Función | contecflow | Origen | Decisión | Motivo |
|---|---|---|---|---|
| Repositorio de documentos y versiones | Documentos (`documents`, `document_versions`) | `documents`, `document_version`, control documental | **Fusionar** en Documentos | Ya existe la tabla y su GRC; se amplía, no se duplica |
| Árbol de carpetas con política heredada | No (el conector crea `carpetas_documentales` en el origen) | `folder*` (2.801) | **Traer** | Es lo que convierte la lista en gestor; valor alto en proyectos, contratos y cumplimiento |
| Tipos documentales con metadatos tipados | Categoría enum fija (8) | `document_types*` (1.656) | **Traer**, sustituye el enum | Quita un valor fijo en código; da retención, clasificación y flujo por tipo |
| Papelera con restauración y purga | Archivar (sin purga) | `papelera_guard`, `documents_ciclo` | **Traer** | Coste bajo; encaja con retención y bloqueo legal |
| Reserva (check-out) | Sí (`reserva_de_documentos.py`, traída del origen en 11-2026) | Sí | **Mantener** contecflow | Ya está |
| Permisos | Por documento (lector/editor/admin) | Por área, carpeta y documento; persona y grupo | **Fusionar**: herencia por carpeta con sujetos de contecflow | Mismos permisos para ver, buscar y citar |
| Aprobación de documentos | `approval_engine` + flujo por categoría | `approval_engine` propio (3.985) | **Mantener** contecflow; el disparador pasa a ser el tipo documental | Duplicado puro |
| Estados de versión (vigente/obsoleta) | No | `document_control.py` | **Adaptar** | Necesario para ISO/TISAX (documento vigente) |
| Tachado (redacción) | No | `tachado.py` (161) | **Traer** en F5 (opcional) | Útil para RGPD al compartir; coste bajo |
| Favoritos | No | `favoritos.py` | **Traer** (pequeño) | Usabilidad del gestor |
| Compartir por enlace / espacio público | Portal de clientes, estado público | `share_space`, `share_tokens` | **No traer** | El portal ya es el canal externo, con su RGPD |
| Extraer texto y OCR | Resumen con IA: `pypdf` + `pytesseract` en `documents_service.py:487-500` | parser + docling + rapidocr | **Fusionar**: extracción común con lo que ya hay | Sin dependencias nuevas pesadas |
| Troceado e índice de fragmentos | No (solo KB entera como un vector) | `chunking`, `parse_index*` | **Traer** como servicio común | Base de todo lo demás |
| Vectores | 6 sitios con `encode`; pgvector opcional en KB | fastembed + Qdrant | **Fusionar** en un servicio de vectores y una tabla de fragmentos en pgvector | Quita duplicados internos de contecflow además de no traer Qdrant |
| Búsqueda híbrida (palabras + significado) | KB: vector o palabras; chat: `to_tsvector` | BM25 en proceso + Qdrant + reordenador | **Adaptar** a texto completo de PostgreSQL + pgvector | Mismo RLS, sin otro servicio |
| Preguntas con cita | KB con citas `[KB-xxxx]` | Página, párrafo, segundo; confianza; abstención | **Traer** el núcleo (≈ 8.000 de referencia) | Valor principal pedido |
| Conversación y streaming | Nexus | `conversations/*` (5.289) | **Mantener** Nexus | Duplicado |
| Correcciones de experto, preguntas sin respuesta, valoración | KB calidad (traída del origen en 11-2026) | `corrections`, `gap_tasks`, `feedback` | **Mantener** contecflow y extender a documentos | Ya está, con dueño y tarea |
| Evaluaciones automáticas, torneos, reconocimiento | No | `eval*`, `tournament`, `recognition` (≈ 3.500) | **No traer** | Coste alto, valor bajo para un PSA/ITSM |
| Deriva, contradicciones, grafos, mapas | KB: caducados y contradictorios | `drift`, `contradiction_scanner`, `doc_graph*` | **No traer** | La KB ya cubre lo útil |
| Salud del índice (vectores perdidos) | No | `health_monitor_vectores` | **Adaptar** (≈ 300) | Operación: un índice sin vigilancia se degrada en silencio |
| Studio (audio, quiz, mapas, rutas…) | No | 15.203 | **No traer** | No es de un PSA/ITSM (ya se descartó en §9.5) |
| Wiki | Sí (18 rutas) | No (notas y plantillas) | **Mantener**; se indexa en el índice común | Una sola búsqueda y una sola cita |
| Cuaderno | Sí (privado) | `notes.py` | **Mantener**; indexar solo si su dueño lo activa | Privacidad por defecto (D8) |
| Retención y bloqueo legal | 57 tipos; bloqueo por campo | Por carpeta, con disposición | **Fusionar**: retención por tipo documental y carpeta sobre `retencion.py` | Una sola pieza de retención |
| Auditoría encadenada | Sí (HMAC + Ed25519) | Sí | **Mantener** contecflow | Duplicado |
| RGPD | Sí | Parcial | **Mantener** y añadir fragmentos y preguntas a acceso y supresión | |
| Clasificación de la información | No (solo en textos de Certificaciones) | `sensitive_policy`, nivel por carpeta | **Traer** como campo y política (D6) | TISAX lo exige; decide qué puede ir a un proveedor de IA |
| Firma electrónica | Sí (`esign`) | Pendiente en el origen (bloque 10) | **Mantener** y enlazar desde la versión | |
| Correo entrante como ingesta | Correo entrante del Service Desk | `buzones` | **No traer** en la primera entrega | El buzón de SD ya crea tickets con adjuntos |
| Microsoft Drive / SharePoint | M365 para BI | `microsoft_drive*` | **No traer** (posible después) | |
| Teams, extensión, widget, aplicaciones anfitrionas | Bot de Teams, portal, MCP | Sí | **No traer** | Duplicado o fuera de alcance |
| Auth, tenants, ajustes, proveedores, observabilidad | Sí | 40.980 líneas | **No traer** | Duplicado puro |

Suma de lo que el origen tiene y contecflow **ya tiene** (Y en §1.1): módulos 02 (salvo control documental y
disposición, ≈ 16.900), 05 (10.370), 08 (≈ 6.000 de Teams y webhooks) y 09 (40.980): **≈ 74.000 líneas, el 46 %**.

---

## 4. Tres opciones

### Opción A — traerlo todo

- **Qué es:** el backend del origen (161.053 líneas, 125 tablas, 604 rutas) y su frontend (≈ 36.000 líneas útiles
  más 109 pantallas de administración) dentro de contecflow.
- **Pros:** todas las funciones el primer día (Studio, vídeo, visión, evaluaciones, grafos); 9.426 pruebas como
  red de referencia.
- **Contras medidos:**
  - **≈ 74.000 líneas duplicadas** con lo que contecflow ya tiene (auth, tenants, 936 ajustes, aprobaciones, BPMN,
    auditoría, Teams, proveedores de IA). Va contra «sin duplicados»; habría que reescribirlas igualmente para
    que usen `organization_id`, capacidades y RLS de contecflow: no hay ahorro real frente a B.
  - 50 de las 125 tablas no llevan tenant propio: cada una hay que llevarla a `organization_id` NOT NULL (regla de
    contecflow) o justificarla.
  - Infraestructura nueva: Qdrant, y además torch/transformers, docling, faster-whisper, yt-dlp, presidio/spaCy,
    8 motores de TTS. La imagen del backend crece varios GB; yt-dlp trae un SSRF reconocido.
  - 109 pantallas de administración sin el kit de diseño ni es/en/zh con las claves de contecflow: todo
    reescrito (regla «diseño siempre estándar»).
  - Coste estimado: **> 15 rondas de agente**; riesgo alto de romper multitenant y la prueba general.
- **Nexus / analítica / portal / GRC:** lo mismo que B, pero con dos de cada (dos chats, dos auditorías, dos motores
  de aprobación) hasta que se depure, que es hacer B por el camino largo.

### Opción B — traer el núcleo de valor y fusionarlo (recomendada)

- **Qué es:** el gestor (árbol, tipos con metadatos, papelera, permisos heredados, estados de versión) sobre el
  módulo Documentos que ya existe, más un **índice de conocimiento común** (fragmentos con página, párrafo o
  segundo, búsqueda híbrida, preguntas con cita y abstención) que sirve a Documentos, KB, wiki, cuaderno (si su
  dueño quiere), lecciones y Nexus. Se retira el conector.
- **Referencia en el origen:** ≈ 25.000 líneas (gestor 6.000, control documental 1.100, ingesta 5.300, recuperación
  y cita 7.900, retención/disposición 600, salud del índice 300, más pantallas del gestor ≈ 3.800).
- **Construcción estimada en contecflow:** ≈ 11.000 líneas de backend, ≈ 5.000 de frontend con el kit, ≈ 4.000 de
  tests; 1 migración por fase (≈ 8 tablas nuevas, 3 retiradas). **≈ 3 rondas con 2–3 agentes.**
- **Pros:**
  - Sin duplicados: reutiliza auth, capacidades, ABAC, RLS, S3, Celery, `ai_provider_service`, aprobaciones, BPM,
    auditoría, retención, RGPD, STT, kit e i18n.
  - **Quita duplicados internos** que hoy ya tiene contecflow: 6 sitios de vectores → 1; dos KB → una búsqueda;
    categoría fija → tipos editables; 5 FK de enlace → una tabla de enlaces.
  - Los permisos son los de contecflow en todos los caminos (lista, búsqueda, cita, Nexus, portal): no hay canje de
    identidad entre productos.
  - Sin infraestructura nueva salvo la extensión `vector` en PostgreSQL (D3).
- **Contras medidos:**
  - Se pierde lo que no se trae: Studio, vídeo de URL, visión local, evaluaciones, grafos, extensión, widget,
    Drive. Ninguno es trabajo diario de un PSA/ITSM (ya descartados en README §9.5).
  - pgvector exige cambiar la imagen de PostgreSQL (`docker-compose.yml:95`, `postgres:16-alpine`) y los
    instaladores; sin él, la búsqueda queda en texto completo (degradación medida, no rota).
  - Calidad de extracción sin docling: tablas complejas en PDF salen peor. Se mide en F2 con documentos reales antes
    de decidir añadirlo.
  - Toca ficheros comunes que otros agentes también tocan (`worker.py`, routers, i18n, `capacidades.py`): hay que
    ordenar las fases (§5.13).
- **Nexus:** herramientas `buscar_documentos` y `preguntar_documentos` en `app/services/ai_chat/tool_execution/`
  (un fichero nuevo), con la misma capacidad y el mismo filtro de permisos que la pantalla. El contexto de KB que hoy
  mete `core_service.py:110` pasa a salir del índice común (KB y documentos citados igual: `[DOC-…]` con página).
  Cada pregunta deja auditoría (quién, qué documentos se citaron, versión).
- **Motor analítico:** **no se fusionan los motores** (uno calcula cifras gobernadas, otro cita texto; mezclar
  rompe el recibo de la cifra). Se unifican la interfaz y el enrutado: Nexus decide herramienta (métrica o
  documentos) y puede responder con ambas fuentes en el mismo mensaje, cada una con su recibo o su cita (D9).
- **Portal de clientes:** fase F5. Preguntas del cliente sobre lo que ya ve (KB publicada, páginas de wiki
  publicadas, documentos publicados al portal en `client_portal_service/documentos.py`), con cita, acotado a su
  empresa y cliente. Nunca documentos internos.
- **GRC:** clasificación de la información de 4 niveles (TISAX), retención por tipo documental y carpeta sobre
  `retencion.py`, bloqueo legal extendido a papelera y fragmentos, RGPD (acceso y supresión cubren fragmentos y
  preguntas), auditoría encadenada de cada acción y de cada cita, documento vigente/obsoleto para ISO 27001 y
  TISAX (encaja con `docs/propuestas/CERTIFICACIONES.md`: las políticas de `app/data/certificaciones/documentos/`
  pueden vivir como documentos con tipo «Política», versión vigente y aprobación).

### Opción C — mantenerlo conectado

- **Qué es:** lo de hoy (README §9.5): panel de documentos en 7 fichas, búsqueda y preguntas a la carpeta de una
  ficha, con canje de identidad.
- **Pros:** coste cero ahora; el origen sigue evolucionando aparte con su equipo; todas sus funciones disponibles
  para quien lo despliegue.
- **Contras medidos:**
  - **Dos repositorios de documentos** a la vez (Documentos de contecflow y el origen): va contra «sin duplicados»;
    el usuario no sabe dónde subir.
  - El cliente tiene que desplegar y operar otro producto (PostgreSQL, Qdrant, Redis, MinIO, su auth) y dar de alta
    la aplicación; **no se ha hecho ni una vez** de extremo a extremo (README §9.5 «No verificado»).
  - Límites del origen que contecflow no controla: no se puede subir versión nueva por integración; `/qa` y `/ask`
    sobre todo el corpus están cerrados (solo carpeta de la ficha).
  - Nexus no puede citar documentos sin otra integración; los permisos se deciden en otro producto (dos verdades).
  - GRC partido: retención, bloqueo legal, RGPD y auditoría de los documentos viven fuera de la auditoría encadenada
    de contecflow; para TISAX hay que evidenciar dos sistemas.
  - 2.465 líneas propias más 344 menciones que mantener, y deuda en auditoría (`docs/auditoria/2026-11-22/02_servicios_a_l.md:177`:
    `base_url` sin SSRF, caché de tokens sin tope).

### Comparativa

| | A — todo | B — núcleo fusionado | C — conectado |
|---|---|---|---|
| Líneas nuevas en contecflow | ≈ 160.000 (o reescribir ≈ 90.000) | ≈ 16.000 (+ 4.000 tests) | 0 |
| Duplicados | ≈ 74.000 líneas | Ninguno; quita 4 internos | 2 repositorios de documentos |
| Infra nueva | Qdrant + modelos pesados | Extensión `vector` | Otro producto entero |
| Nexus cita documentos con mismos permisos | Sí, tras depurar | **Sí** | No |
| Portal | Sí | Sí (F5) | No |
| GRC en un solo sitio | Tras depurar | **Sí** | No |
| Riesgo | Alto | Medio | Bajo ahora, alto para TISAX |
| Rondas | > 15 | ≈ 3 | 0 |

---

## 5. Recomendación: opción B, y su diseño

**Por qué:** es la única que cumple a la vez «sin duplicados», «mismos permisos» y «GRC en un sitio», y la que da a
Nexus la capacidad que falta (responder sobre documentos con cita). A cuesta diez veces más para acabar en B;
C deja dos repositorios de documentos y un GRC partido justo cuando se prepara TISAX. Lo que B deja fuera (Studio,
vídeo de URL, visión local, grafos) ya se había descartado por no ser de un PSA/ITSM.

### 5.1 Nombre y ubicación

| Pieza | Ubicación | Notas |
|---|---|---|
| Gestor documental | `app/services/documentos/` (paquete nuevo): `carpetas.py`, `tipos.py`, `permisos.py`, `papelera.py`, `versiones.py` (estados), `enlaces.py`, `servicio.py` | Absorbe `documents_service.py` y `reserva_de_documentos.py` (se mueven, no se copian). Rutas siguen en `/api/v1/documents` |
| Índice de conocimiento | `app/services/conocimiento/`: `extraer.py`, `trocear.py`, `vectores.py` (**el único** servicio de vectores), `indice.py`, `buscar.py`, `preguntar.py`, `citas.py`, `fuentes/` (un adaptador por fuente: documento, kb, wiki, cuaderno, lección), `salud.py` | Lo usan Documentos, KB, wiki, cuaderno, lecciones, Nexus y portal |
| Rutas | `/api/v1/documents/...` (gestor) y `/api/v1/conocimiento/{buscar,preguntar}` | |
| Pantallas | `frontend/src/pages/DocumentsPage.tsx` (rehecha), `components/documentos/*` | `DocumentosDeFicha` pasa de `components/conectores/` a `components/documentos/` |
| Nexus | `app/services/ai_chat/tool_execution/documentos.py` | |

### 5.2 Modelo de datos (todas con `organization_id` NOT NULL, FK a `organizations`, RLS y alta en `scripts/tenant_audit_baseline.txt`)

| Tabla | Columnas clave | Sustituye |
|---|---|---|
| `documentos_carpetas` | `padre_id`, `nombre`, `ruta` (materializada, para herencia y filtro), `tipo_por_defecto_id`, `clasificacion`, `retencion_dias`, `entidad`/`entidad_id` (carpeta de una ficha), `eliminado_en` | `carpetas_documentales` (conector) |
| `documentos_permisos` | `carpeta_id` o `documento_id`, `sujeto_tipo` (persona, equipo, rol, departamento), `sujeto_id`, `nivel` (lector, editor, admin), `hereda` | Generaliza `document_permissions` (se migra) |
| `documentos_tipos` | `nombre` (traducible), `campos` (JSON Schema de metadatos), `retencion_dias`, `clasificacion_minima`, `requiere_aprobacion`, `flujo_bpm_id`, `revision_meses` | El enum `DocumentCategory` (se siembran los 8 actuales como tipos) |
| `documents` (+ columnas) | `carpeta_id`, `tipo_id`, `metadatos` (JSON validado contra el tipo), `clasificacion`, `eliminado_en`, `eliminado_por`, `estado_indice` | |
| `document_versions` (+ columnas) | `estado` (borrador, en revisión, vigente, obsoleta), `vigente_desde`, `huella` (SHA-256), `paginas` | |
| `documentos_enlaces` | `documento_id`, `entidad` (ticket, proyecto, contrato, artículo, lección, gasto, presupuesto, hito, tarea, cliente), `entidad_id` | `enlaces_documentales` y, en F4, las 5 FK de `documents` |
| `documentos_favoritos` | `user_id`, `documento_id` o `carpeta_id` | |
| `conocimiento_fragmentos` | `fuente` (documento, kb, wiki, cuaderno, leccion), `fuente_id`, `version_id`, `orden`, `texto`, `pagina`, `parrafo`, `segundo_ini`/`segundo_fin`, `tsv` (tsvector generado), `embedding vector(n)` (si hay pgvector), `clasificacion`, `ruta_permiso` (copia de la ruta de carpeta o del ámbito de la fuente), `idioma`, `huella` | La columna `sd_kb_articles.embedding_vec` y el JSON `embedding` de KB y `ai_kb_articles` |
| `conocimiento_preguntas` | `user_id`, `canal` (pantalla, nexus, portal, mcp), `pregunta` (ya redactada por las políticas de entrada), `citas` (JSON: fuente, versión, página), `abstencion`, `proveedor`, `ms` | Generaliza la parte de citas de KB; huecos y correcciones siguen en `sd_kb_gaps`/`sd_kb_corrections` ampliadas con `fuente` |
| Retiradas | `conector_llamadas`, `enlaces_documentales`, `carpetas_documentales` (datos migrados a las nuevas) y, en F4, `ai_kb_articles` (deuda #62) | |

Una sola cabeza de Alembic: **una migración por fase**, escrita solo por el agente de esa fase (§5.13).

### 5.3 Permisos (los mismos en todos los caminos)

- Capacidades nuevas en `app/core/capacidades.py`: `documentos.ver` (internos), `documentos.gestionar`
  (crear carpetas y tipos: dirección y PM), `documentos.administrar` (políticas, papelera de la empresa,
  clasificación: dirección), `conocimiento.preguntar` (internos). `colaboracion.ver` deja de cubrir documentos.
- Una sola función `documentos.permisos.legibles(db, user)` devuelve el predicado SQL (rutas de carpeta y documentos
  con permiso directo, más el alcance de datos por proyecto/cliente de contecflow). La usan la lista, la búsqueda,
  el índice (**filtra antes de ordenar por similitud**, nunca después), Nexus, MCP y la exportación. Un test de
  contrato comprueba que no hay otra.
- Fuentes no documentales: KB (estado publicado o permiso de SD), wiki (permiso del espacio), cuaderno (solo su
  dueño y compartidos), lección (`lecciones._puede_ver`). Cada adaptador de `fuentes/` expone su predicado.
- RLS por `organization_id` en todas las tablas, también en `conocimiento_fragmentos`.

### 5.4 Almacenamiento

- Ficheros: `s3_service.file_storage` (ya existe), clave `org/<id>/documentos/<doc>/<versión>`. Sin tablas de
  ficheros nuevas.
- Texto extraído: en `conocimiento_fragmentos` (no se guarda el texto completo aparte).
- Vectores: pgvector con índice HNSW por dimensión (patrón ya probado en `kb_vectores.py`). Sin pgvector, `tsv`
  solamente; la pantalla lo avisa (como hoy el motor semántico sin librería de vectores).

### 5.5 Orquestación y colas (Celery más el planificador espejo)

| Tarea | Disparo | Qué hace |
|---|---|---|
| `conocimiento-indexar` | Evento tras subir versión, publicar artículo o página, activar cuaderno | Extraer (pypdf/pdfium; OCR `pytesseract` si no hay texto; Office con `python-pptx`/`openpyxl` y, para Word, `python-docx` ligero, D4) → trocear → vectores → reemplazo atómico de los fragmentos de esa versión |
| `conocimiento-reintentar` | Cada 15 min | Reintenta lo fallido con tope; tras N fallos, `estado_indice = fallido` visible en la pantalla |
| `conocimiento-salud` | Diaria | Compara fragmentos esperados y presentes; propone reindexar (adaptado de la salud de vectores del origen) |
| `documentos-purgar-papelera` | Diaria | Borra lo que lleva más de `DOCUMENTOS_PAPELERA_DIAS` en la papelera, respetando bloqueo legal |
| `documentos-revision-periodica` | Diaria | Abre la revisión BPM de los documentos vigentes cuyo tipo tiene `revision_meses` vencido |
| Retención | La tarea `aplicar-retencion` existente | Tipos nuevos: `documents` por tipo/carpeta y `conocimiento_preguntas` |

Cola propia `documentos` para que una subida masiva no frene las tareas del resto. Todo parámetro es ajuste de
Config. dinámica (`DOCUMENTOS_*`, `CONOCIMIENTO_*`: tamaño de fragmento, solape, top-k, umbral de abstención,
modelo de vectores, días de papelera), sin números en código.

### 5.6 IA

- Llamadas por `ai_provider_service` con función propia (`conocimiento.preguntar`, `documentos.resumir`), proveedor
  por función, respaldo y tope diario que ya existen.
- Respuesta solo con lo recuperado; si la confianza no llega al umbral, «no tengo información suficiente» y hueco
  (`sd_kb_gaps` con `fuente`). Temperatura 0 por ajuste.
- **Clasificación manda:** un fragmento con clasificación por encima de `CONOCIMIENTO_MAX_CLASIF_EXTERNA` no sale a
  un proveedor externo; si solo hay proveedor externo, la respuesta da las citas sin redactar (D6).

### 5.7 i18n

es/en/zh obligatorios en `frontend/src/i18n/langs/*.mjs` con un bloque `documentos` y otro `conocimiento`; nombres
de tipos documentales sembrados traducidos; textos de error por código (`codigos_de_error.py`). El índice guarda el
idioma del fragmento; la pregunta se responde en el idioma del usuario (`_instruccion_de_idioma`).

### 5.8 Pantallas (kit y diseño estándar)

| Pantalla | Piezas del kit | Contenido |
|---|---|---|
| **Documentos** (`/documents`) | `Page`, `Toolbar`, árbol (el mismo patrón del cuaderno), `Tabla`, `Drawer`, `Tabs`, `SelectRico` | Árbol a la izquierda, lista con filtros por tipo y metadatos, cajón con Vista previa, Versiones (estado), Metadatos, Permisos, Enlaces, Actividad y **Preguntar** (con citas que abren la página). Pestañas Favoritos y Papelera |
| Panel en fichas | `DocumentosDeFicha` (movido y sin nombre de producto) | Ticket (con «documentos que pueden resolverlo»), proyecto, contrato, artículo, lección, gasto, presupuesto: carpeta de la ficha, subir, enlazar, preguntar |
| Búsqueda (`/search`) | Grupo «Documentos» con extracto y página | Desde el índice común |
| Configuración → Documentos | `Tabla`, `FormField` | Tipos documentales (campos, retención, clasificación, flujo, revisión), políticas por defecto, estado del índice |
| GRC → Retención | Existente | Tipos nuevos |
| Nexus | Componentes de chat comunes | Citas `[DOC-…]` clicables |

Todo con el vigilante de diseño; nada de estilos sueltos ni emojis.

### 5.9 GRC

- **Clasificación de la información:** 4 niveles (público, interno, confidencial, estrictamente confidencial), por
  carpeta (heredada), tipo (mínimo) y documento; marca de agua en la vista previa y la descarga para ≥ confidencial (pieza
  nueva y pequeña); filtro de proveedor de IA (§5.6). Control TISAX «clasificación de la información» y protección de
  prototipos.
- **Retención y disposición:** por tipo documental y carpeta sobre `retencion.py`; vista previa antes de activar
  (como hoy). El bloqueo legal (`bloqueo_legal.py`) cubre documentos, papelera y fragmentos (`before_flush`).
- **Auditoría encadenada:** `audit_log()` en crear, mover, versionar, cambiar estado, permisos, clasificación,
  papelera, restaurar, purgar, descargar (ya en `document_access_logs`) y en **cada pregunta con sus citas**.
- **RGPD:** acceso y portabilidad incluyen documentos creados y preguntas; supresión seudonimiza `conocimiento_preguntas`
  y respeta lo que la ley obliga a conservar; el cuaderno indexado se borra del índice al borrar la página.
- **Informe de cumplimiento:** documentos vigentes sin revisar, sin clasificación, fallidos en el índice.
- **Evidencias para Certificaciones:** las políticas de la biblioteca de Certificaciones como documentos tipo
  «Política» con versión vigente y aprobación.

### 5.10 BPM

Procesos nuevos en `PROCESS_CATALOGUE` (`bpmn_process_service.py`; se sincronizan solos al arrancar):
«Aprobación de documento» (sustituye el flujo por categoría), «Revisión periódica de documento» y «Disposición al
fin de retención» (aprobación antes de purgar lo que el tipo marque). Actualizar `docs/BPM.md`.

### 5.11 Documentación que hay que actualizar

README §9.5 (se retira), §15.2, §18.5 (reescrita como gestor), §24.10 (la KB usa el índice común), §38 (Nexus);
`docs/REFERENCIA_DE_AJUSTES.md` (fuera `CONECTOR_*`/`ORIGEN_*`, dentro `DOCUMENTOS_*`/`CONOCIMIENTO_*`),
`docs/SERVICE_DESK.md`, `docs/BPM.md`, `docs/WORKER_TASKS.md`, `docs/seguridad/entrada_y_salida.md`,
`docs/integraciones/pruebas_de_conexion.md`, `.env.example`, `setup.bat`/`setup.sh` (imagen con pgvector),
CHANGELOG y este documento (estado por fase).

### 5.12 Plan por fases

| Fase | Agente | Qué | Toca (exclusivo) | Tamaño | Depende de |
|---|---|---|---|---|---|
| **F0** retirar el conector | 1 (Sonnet, mecánico) | Todo lo de §6: código, rutas, tabla de llamadas, ajustes, credencial, prueba de conexión, textos, docs, tests; migración que borra `conector_llamadas` y conserva enlaces/carpetas hasta F1 (sin filas reales: nunca se dio de alta) | §6 | −2.500 líneas, ≈ 40 ficheros editados | — |
| **F1** gestor (backend) | A | Carpetas, permisos heredados, tipos y metadatos, papelera, estados de versión, enlaces, clasificación, retención por tipo/carpeta, BPM; migración F1; mover `documents_service.py` al paquete | `app/services/documentos/`, `models/documents.py`, `endpoints/documents.py`, migración F1 | ≈ 3.500 + 1.200 tests | F0 |
| **F2** índice y preguntas (backend) | B (en paralelo a F1) | `conocimiento/`: extraer, trocear, vectores únicos, índice, búsqueda híbrida, preguntar con cita y abstención, salud; tareas Celery; herramienta de Nexus; fuente «documento» contra la interfaz de F1 acordada | `app/services/conocimiento/`, `tool_execution/documentos.py`, migración F2 **después** de la de F1 | ≈ 4.000 + 1.500 tests | Contrato de F1 (firmas, no código) |
| **F3** pantallas | C (cuando F1 publique la API) | Documentos rehecha, `DocumentosDeFicha` interno, búsqueda, configuración de tipos, citas en Nexus; es/en/zh | `frontend/src/pages/DocumentsPage.tsx`, `components/documentos/*`, bloques i18n propios | ≈ 5.000 + tests vitest | F1 (API), F2 (preguntar) |
| **F4** fusión | A o B | KB, wiki, cuaderno (opt-in) y lecciones al índice; `kb_calidad.contexto` sobre el índice; 6 sitios de vectores → 1; `ai_kb_articles` fuera; 5 FK de `documents` → enlaces | adaptadores `fuentes/`, servicios de KB/wiki/lecciones | ≈ 2.000 (neto negativo esperado) | F2 |
| **F5** portal y medios | 1 | Preguntas en el portal sobre lo publicado; transcripciones (STT propio) como fuente con cita por segundo; tachado | portal, `fuentes/medios.py` | ≈ 2.000 | F4 |
| Cierre | quien cierre | Prueba general obligatoria, documentación, ESTADO_Y_COLA | | | todas |

Rondas: F0 sola; F1 + F2 en paralelo; F3 + F4 en paralelo; F5. **≈ 3 rondas de 2–3 agentes** (encaja con el máximo
de 3 a la vez).

### 5.13 Reglas para no pisarse

- Una migración por fase, numerada en orden (F1 antes que F2 aunque vayan en paralelo: F2 espera a que exista la de
  F1 para fijar `down_revision`). Una sola cabeza.
- Ficheros comunes (`app/worker.py`, `app/api/v1/routers/*.py`, `app/core/capacidades.py`, `app/models/__init__.py`,
  `i18n/langs/*.mjs`, `tests/test_guardas_deniegan.py`): **un bloque al final con comentario de la fase**, y solo lo
  añade el agente dueño de la fase. Coordinar con los agentes de BI y superadmin que estén vivos.
- F2 trabaja contra un contrato escrito al empezar F1 (firmas de `documentos.permisos.legibles` y del evento de
  versión), no contra código a medio hacer.

### 5.14 Riesgos

| Riesgo | Mitigación |
|---|---|
| Fuga por cita: un fragmento de un documento que el usuario no puede abrir aparece citado | Filtro de permisos en SQL antes de ordenar; test de contrato con dos usuarios y dos empresas; RLS |
| PostgreSQL sin pgvector en clientes existentes | Degradación a texto completo, medida y avisada; instaladores con imagen `pgvector/pgvector:pg16` (D3) |
| Extracción pobre en tablas o escaneados | Medir en F2 con 20 documentos reales; docling solo si se demuestra la necesidad (D4) |
| Coste y tiempo de indexar | Cola propia, troceado incremental por huella, tope por empresa, vectores locales por defecto (D5) |
| Datos clasificados enviados a un proveedor externo | Política por clasificación (§5.6) |
| Migrar documentos y permisos existentes | Migración idempotente: carpeta «Sin carpeta» por empresa, tipos sembrados desde el enum, permisos directos conservados |
| Pisarse con otros agentes | §5.13 |

---

## 6. Todo lo del origen que había en contecflow (retirado en F0, 30-11-2026)

Medido con `git grep -n -i` del nombre del producto de origen el 30-11-2026: **344 apariciones en 80 ficheros**, más 6 ficheros que usan
sus piezas sin nombrarlo (`ProjectDetailPage.tsx`, `TicketDetail.tsx`, `services/api/index.ts`, `models/__init__.py`,
`db/bloqueo_legal.py`, migración 164).

### 6.1 Código backend

| Fichero:línea | Qué |
|---|---|
| `app/services/conectores/__init__.py:1`, `anfitrion.py` (417 líneas; 1, 3, 18, 91, 94, 99, 101, 412), `origen.py` (284; 32 menciones), `fichas.py` (113; 1, 23), `estado.py` (75) | Cliente de aplicación anfitriona, operaciones, fichas, estado. **Se borra el paquete entero** (no quedan otros productos) |
| `app/api/v1/endpoints/conectores.py` (178 líneas, 15 rutas, 21 menciones) | Rutas `/api/v1/conectores/*` |
| `app/api/v1/routers/platform.py:61` | `include_router(conectores.router, prefix="/conectores", tags=["Conectores producto de origen"])` |
| `app/models/conectores.py:1-29` (77 líneas) y `app/models/__init__.py:119` | `ConectorLlamada`, `EnlaceDocumental`, `CarpetaDocumental` |
| `alembic/versions/141_conectores_contec.py` (crea las 3 tablas), `164_paridad_postgres_e_indices_de_claves_ajenas.py:160,171` | Se dejan (historia); la migración de F0/F1 las borra |
| `alembic/versions/133_…:3`, `136_…:3`, `138_…:3`, `207_conectores_y_semantico.py:3` | Comentarios de procedencia; se dejan (historia) o se neutraliza el nombre en el docstring (decisión de estilo, D12) |
| `app/core/config.py:617-626` | `CONECTOR_TIMEOUT_SECONDS`, `CONECTOR_TOKEN_TTL_SECONDS`, `CONECTOR_LOG_RETENTION_DAYS`, `CONECTOR_STATUS_WINDOW_HOURS`, `ORIGEN_WRITER_ROLES`, `ORIGEN_SUGGEST_LIMIT`, `ORIGEN_UPLOAD_MAX_MB`, `ORIGEN_ROOT_FOLDER` |
| `app/services/settings_service/_catalogo.py:338-345` | Los 8 ajustes en Config. dinámica |
| `app/services/integration_credentials_service.py:68-69` | Credencial `producto de origen` |
| `app/services/integration_test_service.py:353, 358, 383` | Prueba de conexión |
| `app/core/capacidades.py:130` | Sonda `/api/v1/conectores/origen/disponible` |
| `app/core/abac_registry.py:196-199` | Entrada ABAC de `/api/v1/conectores` |
| `app/core/codigos_de_error.py:845` | `ficha_sin_documentos_mind` |
| `app/db/bloqueo_legal.py:60-62, 375` | Tipo de retención `connector_calls` |
| `app/worker.py:270-273` | Tarea `purgar-registro-de-conectores` |
| `app/services/service_desk/ai_suggest_service.py:52-53, 96` | Contexto de documentos para la sugerencia de respuesta (pasa al índice común en F2) |
| `app/services/service_desk/kb_calidad.py:1, 371`; `app/models/service_desk/kb_calidad.py:1`; `app/models/ai_chat.py:471`; `app/services/valoracion_de_respuestas.py:1`; `app/services/reserva_de_documentos.py:1`; `app/services/puesta_en_marcha.py:1`; `app/services/teams_bot.py:3`; `app/services/ai_provider_service/gestion.py:196`; `app/api/v1/endpoints/ai_providers.py:208`; `app/db/seed_parts/core.py:178` | Comentarios «lo que el origen tenía»: se reescriben sin el nombre |

### 6.2 Frontend

| Fichero:línea | Qué |
|---|---|
| `frontend/src/components/conectores/DocumentoOrigen.tsx` (114) + `.css` (88), `DocumentosDeFicha.tsx` (198) + `.css` (156), `EstadoDeConectores.tsx` (105) + `.css` (128) | Componentes del conector |
| `frontend/src/services/api/conectores.ts` (74, 16 menciones), `services/api/index.ts:40`, `services/api/settings.ts:61`, `services/api/_core.ts:1292` | Cliente de API y tipo de credencial |
| `pages/service-desk/TicketDetail.tsx:26, 506` | Panel con sugerencias |
| `pages/ProjectDetailPage.tsx:17, 454` | Pestaña Documentos con preguntar |
| `pages/ContractsPage.tsx:9, 376-377` | Panel con preguntar |
| `pages/service-desk/ITSMKnowledgeTab.tsx:11, 758-759` | Documentos de origen del artículo |
| `components/lecciones/FichaDeLeccion.tsx:17, 82-83`; `components/gastos/DetalleDeGasto.tsx:15, 160-161`; `components/presupuestos/FichaDePresupuesto.tsx:25, 134-135` | Paneles de ficha |
| `pages/SearchPage.tsx:9, 11, 64-87` y `SearchPage.css:83` | Grupo de documentos en la búsqueda |
| `pages/settings-sections/SettingsAdvancedSections.tsx:12, 81, 332` | Sección «Conectores producto de origen» |
| `pages/settings-sections/PuestaEnMarchaSection.tsx:2`; `pages/AIHubGobierno.tsx:147`; `pages/AIHubProveedores.tsx:36`; `components/servicedesk/SeguimientoDeHueco.tsx:4` | Comentarios de procedencia |
| `frontend/src/i18n/langs/es.mjs:6773, 13971, 17098, 17326-17368, 25395-25402`; `en.mjs:8685, 14534, 17591, 17819-17861, 25888-25895`; `zh.mjs:8683, 14545, 17602, 17830-17872, 25895-25902` | 18 textos por idioma (bloque del panel, error, ajustes, título de sección) |

### 6.3 Documentación, configuración, scripts y tests

| Fichero:línea | Qué |
|---|---|
| `README.md:632, 1284, 1353-1437` | §9.5 entera y dos tablas |
| `docs/REFERENCIA_DE_AJUSTES.md:589-596, 1134-1141` | Ajustes |
| `docs/SERVICE_DESK.md:209-210, 357, 524` | Sugerencias y credencial |
| `docs/seguridad/entrada_y_salida.md:39` | Salida del conector |
| `docs/integraciones/pruebas_de_conexion.md:51` | Prueba de conexión |
| `docs/auditoria/2026-11-22/01_…:135`, `02_…:177`, `04b_…:219`, `05_…:210`, `ESTADO_Y_COLA.md:46, 160` | Histórico de auditoría (se deja; se anota la retirada) |
| `CHANGELOG.md:55` | Histórico (se añade la entrada de retirada) |
| `.env.example:596, 821`; `docker-compose.yml:13, 180, 212`; `setup.sh:419, 481, 516` | Comentarios de puertos y patrones compartidos («el mismo que usa…»): se reescriben sin el nombre |
| `scripts/codemods/errores_con_codigo/api_varios.json:379-381, 1534` | Texto del error |
| `scripts/tenant_audit_baseline.txt:1035-1040` | Líneas de base del auditor multitenant |
| `tests/test_conectores_contec_2026_11.py` (383 líneas, 48 menciones) | Se borra |
| `tests/test_conectores_y_semantico_2026_11_23.py:1, 8, 242` | Se quita la parte del conector |
| `tests/test_env_example_sincronizado.py:27` | Prefijos `CONECTOR_`, `ORIGEN_` |
| `tests/test_guardas_deniegan.py:286` | `RUTAS_ESPERADAS` (−15 rutas en F0; + las nuevas en F1/F2) |
| `tests/test_multitenant_revision_2026_11b.py:300`; `test_kb_calidad_2026_11.py:1`; `test_valoracion_respuestas_2026_11.py:1`; `test_puesta_en_marcha_2026_11.py:1`; `test_ia_hub_proveedores.py:2`; `test_superadmin_env_manda.py:3`; `test_docker_stack.py:116` | Menciones en docstrings o dobles |

### 6.4 BPM y GRC

- BPM: ningún proceso del catálogo nombra el origen (medido). En F1 entra «Aprobación de documento».
- GRC: tipo de retención `connector_calls` (`bloqueo_legal.py:375`) y la purga diaria; la auditoría encadenada
  conserva las filas históricas de enlaces (no se tocan, como en la retirada del conector de analítica,
  migración 216).

---

## 7. Decisiones del usuario (tomadas el 30-11-2026)

Todas tomadas el 30-11-2026: **D1 opción B; D2 retirar el conector primero; D3 pgvector; D10 y D11 (portal y medios) en la
última fase (F5); el resto (D4–D9, D12–D15) como recomendaba este documento.**

| # | Decisión | Tomada |
|---|---|---|
| D1 | ¿Opción A, B o C? | **B**: núcleo fusionado (§5) |
| D2 | ¿Retirar el conector primero (F0) o cuando estén las pantallas nuevas (F3)? | **Primero** (hecho el 30-11-2026, F0): como con el motor analítico, nunca se dio de alta una aplicación real, nadie pierde nada y nada nuevo nace acoplado a él |
| D3 | ¿Vectores en pgvector o Qdrant aparte? | **pgvector** (imagen `pgvector/pgvector:pg16` en compose e instaladores), con degradación a texto completo si un cliente no puede cambiar la imagen. Sin servicio nuevo, mismo RLS |
| D4 | ¿Extracción con lo que ya hay o añadir docling? | **Lo que ya hay más `python-docx`**; medir en F2 con 20 documentos reales y añadir docling como extra opcional solo si las tablas lo piden |
| D5 | ¿Vectores locales o por proveedor de IA? | **Un único servicio con ambos**, elegible por empresa en Config. dinámica; local por defecto |
| D6 | ¿Clasificación de la información de 4 niveles y que lo confidencial no salga a un proveedor externo? | **Sí**: público, interno, confidencial, estrictamente confidencial; por defecto «interno»; tope de envío externo = «interno», editable por empresa |
| D7 | ¿Fusionar en el gestor los ficheros de otros módulos? | **No**: cada uno conserva su acceso restringido; el gestor solo enlaza fichas |
| D8 | ¿Qué fuentes entran en el índice común? | **Documentos, KB, wiki y lecciones sí; cuaderno solo si su dueño lo activa** por cuaderno; chats y adjuntos no |
| D9 | ¿Fusionar el motor analítico con las preguntas a documentos? | **No fusionar motores**; Nexus enruta y puede responder con cifra (recibo) y texto (cita) en el mismo mensaje |
| D10 | ¿Preguntas en el portal de clientes? | **Sí, en la última fase (F5)**, solo sobre lo ya publicado al portal y acotado a su empresa y cliente |
| D11 | ¿Vídeo y audio como fuente? | **En la última fase (F5)**, solo grabaciones y ficheros subidos, transcritos con el STT propio; **no** URLs (yt-dlp) |
| D12 | Comentarios de procedencia en migraciones ya aplicadas (`133`, `136`, `138`, `141`, `207`) | **Neutralizar el nombre** en docstrings y comentarios (hecho en F0; no cambia el esquema); el identificador `141_conectores_contec` se queda |
| D13 | ¿Las 5 FK de `documents` pasan a la tabla de enlaces? | **Sí, en F4**, con migración de datos y compatibilidad de lectura durante una versión |
| D14 | ¿Studio, evaluaciones automáticas, grafos, extensión, widget, Drive, Teams del origen? | **No traer** ninguno (§3) |
| D15 | ¿Nombre visible del módulo? | **«Documentos»** en el menú y `/documents` (sin cambiar rutas); el motor común se llama «conocimiento» solo en código |
