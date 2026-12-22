# Almacenamiento de ficheros por empresa (PENDIENTE 52, 09-12-2026; migración 284)

Cada empresa guarda sus ficheros en el **almacenamiento de la plataforma** (el S3 del entorno, `AWS_*`, o el disco
`uploads/` si no hay S3) o en **su propio S3 compatible** (AWS S3, MinIO, Ceph, Wasabi, versitygw…). Se configura en
**Configuración › Empresa › Almacenamiento** (administración de la empresa, `org.administrar`).

## 1. Qué ficheros cubre

Todo lo que pasa por el almacén común `app/services/s3_service.file_storage`, es decir, todas las versiones de
`document_versions` con `almacen = 'documentos'`:

| Origen | Dónde se sube |
|---|---|
| Gestor documental (subidas, versiones nuevas) | `app/api/v1/endpoints/documents.py` |
| Adjuntos de los módulos (justificantes de gastos, documentos de ausencias, de demanda, del portal del proveedor) | `gastos_avanzados.py`, `ausencias/documentos.py`, `demanda/documentos.py`, `proveedores/portal.py` |
| Evidencias de auditoría | `auditorias/evidencias.py` |
| Adjuntos del cuaderno | `cuaderno/adjuntos.py` |
| Adjuntos de tickets por correo y por canal (Slack, Teams, WhatsApp…) | `service_desk/inbound_mail.py`, `service_desk/adjuntos_de_canal.py` |
| Actas (reuniones, ALM) | `reuniones/servicio.py`, `alm_actas.py` |

**Fuera (medido el 09-12-2026, siguen en el almacén de la plataforma):** los adjuntos y grabaciones de los chats
(`almacen = 'chat'`, `app/services/collaboration/_storage.py`, con su propio `COLLAB_STORAGE_BACKEND`), los trozos de
audio del asistente de reuniones (`app/services/reuniones/almacen.py`, disco local con retención corta) y las copias de
la base de datos de las actualizaciones (son de la instalación, no de una empresa: `docs/DESPLIEGUE.md`).

## 2. Configuración

- **Destino propio** (registro de credenciales cifrado por empresa, `integration_credentials`, proveedor
  `almacen_empresa`): `bucket`, `region`, `endpoint_url` (vacío = AWS), `force_path_style`, `access_key` y `secret_key`
  (secretos: cifrados en reposo, nunca se devuelven) y `kms_key_id` (para SSE-KMS). **Sin respaldo**: ni del `.env`
  ni de la fila global (`_SIN_RESPALDO_GLOBAL`). `endpoint_url` pasa el guardia SSRF al guardarse (un host interno
  legítimo va en `OUTBOUND_PRIVATE_HOSTS_ALLOWED`).
- **Modo y cifrado** (`almacenes_de_empresa`, una fila por empresa): `modo` = `plataforma` | `propio` (dónde se
  escriben los ficheros NUEVOS) y `cifrado` = `AES256` (SSE-S3) | `aws:kms` (SSE-KMS) | vacío (el del bucket). Por
  defecto, `ALMACEN_CIFRADO_POR_DEFECTO`.
- **Prueba de conexión** (`POST /settings/almacen/probar`, o «Probar conexión» del editor): de verdad, no un
  `head_bucket`: comprueba el bucket, escribe un objeto con el cifrado elegido, lee el cifrado que aplicó el servidor y
  lo borra. Guarda la fecha y el resultado.
- **Pasar a `propio`** exige el destino completo, distinto del bucket de la plataforma (migrar borraría lo copiado) y
  la última prueba buena **posterior al último cambio** del destino (`almacen_sin_verificar`).

La plataforma: `AWS_S3_SSE` / `AWS_S3_SSE_KMS_KEY_ID` (vacío por defecto: algunos compatibles, como el versitygw del
stack Docker, no aceptan la cabecera; AWS cifra por defecto con SSE-S3).

**Enlaces de descarga y vista previa (15-12-2026).** Con cualquier destino S3 el enlace que recibe el navegador es,
por defecto, el corto de la API (`/api/v1/documents/file/<clave>?access=<token de 1 h>`,
`s3_service.url_por_la_api`), igual que con disco: el endpoint interno del stack (`http://s3:9000`) no lo alcanza el
navegador, y así cada entrega pasa por permisos, marca de agua y auditoría. `AWS_S3_DESCARGA_DIRECTA=true` vuelve al
enlace firmado de S3 (solo si su endpoint es alcanzable desde los navegadores, p. ej. AWS).

## 3. Cómo se leen y escriben (el enrutador)

`file_storage` es `AlmacenPorEmpresa`, con el mismo contrato que antes (`upload_file`, `get_file_bytes`,
`generate_presigned_url`, `get_file_size`, `delete_file`, `put_bytes`):

- La empresa de un fichero sale de su clave: `documents/<empresa>/<carpeta>/v<n>/<uuid>.<ext>`. Toda subida la lleva
  (se corrigieron las siete que no pasaban `organization_id`). Las claves antiguas sin empresa son de la plataforma.
- **Escribe** en el destino activo. **Lee, firma y mide** en el activo y, si no está, en el otro: lo aún no migrado
  sigue funcionando. **Borra en los dos**: el borrado RGPD, la retención, la papelera y la baja de un módulo alcanzan al
  destino de la empresa.
- Cada destino propio tiene su cliente (`S3Service(propio=True)`); nunca se muta el de otra empresa. La configuración
  se recuerda `ALMACEN_CACHE_SEGUNDOS` por proceso y se olvida al guardar en ese proceso (los demás, al caducar).
- Si la configuración no se puede leer, se usa la plataforma y queda en el log (nunca se pierde una subida).

## 4. Migración entre destinos

`POST /settings/almacen/migraciones {destino}` crea `MIG-0001` (`almacen_migraciones`) y la manda al worker
(`app.services.almacen_migracion:ejecutar`, en `FUNCIONES_ENCOLABLES`). Recorre las versiones de la empresa por lotes
de `ALMACEN_MIGRACION_LOTE` ordenadas por id y, al final de cada lote, confirma el progreso y el **cursor**.

Por fichero: clave con la empresa (las antiguas se renombran y la versión se actualiza; la URL firmada guardada se
olvida) → si ya está en el destino con el mismo tamaño, `omitido`; si no, se copia con el cifrado del destino y se
comprueba el tamaño (`copiado` o `fallido`, que no toca el origen) → se borra del origen.

- **Reanudable:** si el proceso muere queda `interrumpida` con su cursor; «Reanudar» sigue desde ahí. Con fallos queda
  `fallida`; «Reanudar» repasa todo y lo ya movido sale `omitido`. Repetir una migración nunca duplica.
- **Bloqueo legal** (`app/db/bloqueo_legal.documento_retenido`): lo retenido no se copia, ni se renombra, ni se borra
  (`retenido`); sigue legible donde está. Al levantar el bloqueo, repetir la migración lo mueve.
- **Retención:** la migración no cambia fechas ni políticas; lo que la retención borre se borra en los dos destinos.
- Volver a la plataforma: la misma operación con `destino = plataforma`. **Antes de quitar las claves del destino
  propio, migrar de vuelta**: sin claves, lo que siga allí deja de poder leerse.

## 5. Auditoría, privilegios, multitenant y RGPD

- **Auditoría** (cadena HMAC `audit_logs`): `TEST almacen_de_empresa` (resultado y pasos), `UPDATE
  almacen_de_empresa` (modo y cifrado antes/después), `CREATE almacen_migracion`, un `UPDATE` por lote (recuentos,
  cursor y versiones renombradas) y otro con el resultado; las credenciales, con su rastro de siempre
  (`set_credential`).
- **Privilegios:** las 5 rutas con `org.administrar` (`RUTAS_ESPERADAS` +4, 1561 → 1565, las de escritura).
- **Multitenant:** las dos tablas con `organization_id` NOT NULL en cascada y RLS; todo sobre la empresa de la sesión.
  El enrutador lee la configuración con una sesión propia en el contexto de esa empresa.
- **RGPD:** los ficheros pueden llevar datos personales; el borrado alcanza a los dos destinos y la migración borra el
  origen tras copiar (ninguna copia olvidada). El destino propio lo elige y responde de él la empresa (encargo de
  tratamiento con su proveedor de S3).
- **Baja de la empresa (PENDIENTE 99, 21-12-2026):** la purga tras la cuarentena borra también sus ficheros
  (`app/services/ficheros_de_empresa.py`). Antes de borrar las filas fija sus destinos con su sesión
  (`file_storage.destinos_de_empresa(org, db=db)` → `almacen_por_empresa.destinos_con_sesion`, sin caché: después su
  configuración ya no existe) y recoge las claves de `COLUMNAS_CON_FICHERO`; tras el `commit` borra cada clave en los
  dos destinos (`delete_file(..., estricto=True)`: en S3 el fallo sube y se cuenta) y barre `documents/<empresa>/` y
  `portal_valor/<empresa>/` con `delete_prefix` (disco: la carpeta; S3: `list_objects_v2` paginado y `delete_objects`).
  Detalle en docs/INVENTARIO_GRC_BPM.md §7.52.

## 5 bis. Respaldo local: límites, cuota y migración a S3 (PENDIENTE 76, 13-12-2026)

Regla: **todo fichero va por `app/services/s3_service.py`** (`file_storage`) y se entrega con **URL firmada** con
caducidad (en S3, la del bucket; en local, la de la API con token). Ningún módulo nuevo escribe en disco por su cuenta
(los del portal —formación, certificados, alertas— usan `portal_servicio.comun.guardar_fichero`/`url_firmada`).

Sin S3 configurado, los ficheros van al **respaldo local** `uploads/` (cifrados en sobre, PENDIENTE 54) con límites
(`app/services/almacen_local.py`, llamado por `LocalFileStorage.upload_file` y `put_bytes` antes de escribir):

| Límite | Ajuste (solo `.env`: el disco es de la plataforma) | Si se pasa |
|---|---|---|
| Por fichero y tipo (vídeo, presentación, documento, imagen, otro) | `ALMACEN_LOCAL_MAX_MB_POR_TIPO` (`video:200,presentacion:50,documento:50,imagen:10,otro:25`) | 413 `almacen_local_fichero_grande` (`{max_mb}`, `{tipo}`) |
| Cuota total de `uploads/` (sin `collaboration/`) | `ALMACEN_LOCAL_CUOTA_MB` (2048; 0 = sin cuota) | 507 `almacen_local_lleno` (`{usado_mb}`, `{cuota_mb}`) |
| Aviso | `ALMACEN_LOCAL_AVISO_PCT` (80) | aviso en Configuración › Empresa › Almacenamiento |

La carpeta es `UPLOAD_DIR` (`uploads` por defecto; relativa, desde la raíz del proyecto). El uso se mide recorriéndola
en un hilo aparte, como mucho cada 60 s (o 20 veces lo que tardó el recorrido, si es más), y se suma lo escrito; quien
sube no espera (15-12-2026: con una carpeta grande esperaba 51 s). Solo la primera medida se aguarda, 2 s como mucho:
hasta tenerla la cuota no se comprueba y `usado_mb` es `null` (la pantalla dice «Midiendo…»). `almacen_por_empresa.estado()` devuelve
`local: {local, usado_mb, cuota_mb, pct, aviso_pct, aviso, lleno, limites_mb}` y la pantalla lo pinta (uso frente a
cuota, límites por tipo y cómo migrar).

**Migración del respaldo local a S3/MinIO**: `setup.sh migrar-almacen-s3` / `setup.bat migrar-almacen-s3`
(`scripts/migrar_almacen_a_s3.py`; con el stack Docker arrancado se ejecuta dentro de `contecflow-api`, que tiene el
volumen `uploads_data`). Por cada fichero: lee y descifra, SHA-256, sube con **la misma clave** (las referencias de la
base no cambian), **relee de S3 y compara la huella**, olvida la URL firmada local guardada (`document_versions.s3_url`
y `s3_url_expires_at` a NULL) y **solo entonces** borra lo local. Idempotente (lo que ya está en S3 con la misma huella
no se vuelve a subir) y reanudable (`uploads/.migracion_s3/estado.json` tras cada fichero); informe JSON en la misma
carpeta y una entrada por empresa en la cadena de auditoría (`MIGRATE almacen_local`). Opciones: `--simular`,
`--sin-borrar`, `--limite N`, `--prefijos documents,portal_valor`, `--local`. Salida 0 bien, 1 con fallos (lo local de
lo fallido no se toca), 2 sin S3. Un fichero con bloqueo legal no se pierde: se copia y verifica antes de borrar la copia
local.

## 6. Pruebas

`tests/test_almacen_por_empresa_pendiente52.py`, con un doble de S3 propio (moto no está en las dependencias):
enrutador, prueba de conexión, activación, cifrado, borrado en los dos destinos, migración (renombrado, bloqueo legal,
lotes, auditoría, interrupción y reanudación, fallos, vuelta a la plataforma), guardas de la API y migración 284 ida y
vuelta en SQLite.
