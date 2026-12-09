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

## 6. Pruebas

`tests/test_almacen_por_empresa_pendiente52.py`, con un doble de S3 propio (moto no está en las dependencias):
enrutador, prueba de conexión, activación, cifrado, borrado en los dos destinos, migración (renombrado, bloqueo legal,
lotes, auditoría, interrupción y reanudación, fallos, vuelta a la plataforma), guardas de la API y migración 284 ida y
vuelta en SQLite.
