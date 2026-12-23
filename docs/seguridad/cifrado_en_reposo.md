# Cifrado en reposo demostrable con KMS por empresa

PENDIENTE 54 (09-12-2026), migración 288. Carencia «gestión de claves y cifrado en reposo demostrable» del programa
«contecflow como proveedor» (controles `uso-criptografia` y `proteccion-claves-firma`; ISO 27001 A.8.24, TISAX 5.1.1,
IEC 62443-4-2 CR 4.1/4.3, SOC 1 CO-5).

## 1. Capas

| Capa | Qué cifra | Con qué | Evidencia |
|---|---|---|---|
| Secretos de la empresa (`integration_credentials.value_encrypted`) | tokens, contraseñas y claves de integraciones, conexiones e internos | **sobre** con la clave de datos de la empresa (`env1:`) si tiene clave; si no, `encrypt_value` (SECRET_KEY, como hasta ahora) | informe: secretos por formato |
| Ficheros del almacén local (`uploads/`) | todo lo que sube el gestor documental y los módulos | **sobre** con la clave de la empresa (cabecera `CFENV1`) si tiene clave y `CIFRADO_FICHEROS_LOCALES` | informe: muestra de ficheros con cabecera |
| Ficheros en S3 | lo mismo con almacén S3 (el de la plataforma o el propio de la empresa, PENDIENTE 52) | cifrado del lado del servidor de S3 en cada `put_object`: `AWS_S3_SSE`/`AWS_S3_SSE_KMS_KEY_ID` de la plataforma o el que elige la empresa en Configuración › Almacenamiento | informe: modo del destino activo de la empresa |
| Base de datos | todo | cifrado del volumen o del servicio gestionado (RDS/Azure/Cloud SQL con KMS, LUKS…): lo pone la infraestructura | informe: `CIFRADO_BD_EVIDENCIA` declarada |
| Copias | `scripts/backup.sh`, `copia_local.py` | las del volumen o del almacén de copias | procedimiento de DR (docs/seguridad/plan_de_dr.md) |

La base no se cifra columna a columna: el cifrado en reposo de PostgreSQL es del volumen o del servicio, y la
aplicación lo **declara** con evidencia (`CIFRADO_BD_EVIDENCIA`); el informe avisa si falta (`bd_sin_evidencia`).

## 2. Proveedores KMS (`app/services/cifrado/proveedores.py`)

| Proveedor | Clave maestra (`referencia`) | Credenciales | Notas |
|---|---|---|---|
| `local` | — (`KMS_LOCAL_MASTER_KEY` del `.env`, 32 bytes en base64) | ninguna | AES-256-GCM. `setup` la genera si falta y **nunca** cambia una existente. Al rotarla, la anterior en `KMS_LOCAL_MASTER_KEY_PREVIOUS` |
| `aws` | ARN o alias de la clave | las de boto3 (`AWS_*`, rol de la instancia); región `AWS_KMS_REGION` | `Encrypt`/`Decrypt` |
| `azure` | URL de la clave del Key Vault | `DefaultAzureCredential` | `wrap_key`/`unwrap_key` con `KMS_AZURE_ALGORITMO` (RSA-OAEP-256). SDK opcional `azure-identity azure-keyvault-keys` (422 `kms_sdk_no_instalado`) |
| `gcp` | recurso `projects/…/cryptoKeys/…` | credenciales por defecto de Google | `encrypt`/`decrypt`. SDK opcional `google-cloud-kms` |

`proveedores.registrar(nombre, fabrica)` conecta otro (un HSM, Vault…) con el mismo contrato `envolver`/`desenvolver`;
las pruebas conectan así un **KMS doble**. **La prueba con un KMS real (AWS, Azure o GCP) la hace el usuario**
(PENDIENTE 54): dar de alta la clave en pantalla con la referencia real, «Comprobar con el KMS» y generar el informe.

## 3. Sobres (`app/services/cifrado/sobres.py`)

- Clave de datos (DEK): 32 bytes aleatorios por versión y empresa; se guarda **solo envuelta** por el KMS
  (`claves_de_cifrado.dek_envuelta`) con su **huella** (HMAC-SHA256 de un texto fijo con la DEK) para comprobar que lo
  desenvuelto es correcto sin revelarla (502 `kms_huella_no_coincide` si no).
- Cifrado: AES-256-GCM, nonce de 12 bytes, con `empresa:versión` como dato asociado: un criptograma copiado a otra
  empresa o a otra versión no se abre (422 `kms_sobre_no_valido`).
- Texto: `env1:<empresa>:<versión>:<base64(nonce‖cifrado)>`; `decrypt_value` lo reconoce, así que todo lector de
  secretos existente lo abre sin cambios. Ficheros: `CFENV1` + empresa + versión + nonce + cifrado;
  `LocalFileStorage.get_file_bytes` descifra (el tamaño en disco es el cifrado: +58 bytes) y `put_bytes` (la migración
  entre destinos de PENDIENTE 52) cifra con la empresa de la clave.
- Caché en memoria de las DEK desenvueltas (`KMS_CACHE_SEGUNDOS`, 300 s) para no llamar al KMS en cada lectura; se
  vacía al rotar.

## 4. Alta, rotación y recifrado

- **Alta / rotación** (`POST /cifrado/claves`): nueva versión con el KMS elegido; la activa anterior pasa a
  `retirada` y **sigue descifrando** lo suyo. Auditoría `CREATE` o `ROTATE` (versión, proveedor, referencia
  enmascarada, 16 primeros de la huella; nunca la DEK ni el sobre).
- **Recifrar** (`POST /cifrado/claves/recifrar`): pasa los secretos de la empresa a la versión activa (los de SECRET_KEY
  y los de versiones retiradas). Auditoría `REENCRYPT` (recifrados, ilegibles). La rotación automática de secretos
  (`key_management`) también pasa los sobres a la clave activa de **su** empresa y nunca convierte un sobre en `v2:`.
- **Comprobar** (`POST /cifrado/claves/comprobar`): desenvuelve cada versión con su KMS y compara la huella. `VERIFY`.
- Los ficheros ya subidos se quedan con la versión con que se cifraron (la retirada los sigue abriendo).

### 4.1 Llavero de los campos cifrados sin KMS (PENDIENTE 140, 22-12-2026)

Lo que se cifra con `encrypt_value` sin KMS (secretos de integraciones, MFA, licencias, sesiones de voz, columnas
`TextoCifrado`) usaba una clave derivada de `SECRET_KEY`: quien tuviera `SECRET_KEY` (firma de sesiones, presente en
cada proceso) tenía también esos secretos, y cambiarla sin `SECRET_KEY_PREVIOUS` los dejaba ilegibles.

- `FIELD_ENCRYPTION_KEYS` (lo genera `setup`): claves de 32 bytes en base64; la primera cifra (`v3:<id>:<sal>.<token>`,
  HKDF por fila), todas descifran. Lo anterior (`v2:`, v1) se sigue leyendo con `SECRET_KEY`/`SECRET_KEY_PREVIOUS`.
- `python scripts/recifrar_campos.py` cuenta lo que falta por pasar al llavero; `--aplicar` lo recifra (la rotación
  de siempre y las columnas `TextoCifrado` en crudo; lo ilegible no se toca). Con la cuenta a 0, `SECRET_KEY` ya no
  descifra nada guardado.
- Rotar: clave nueva DELANTE, `--aplicar`, comprobar 0 y quitar la vieja.
- Los prefijos de lo cifrado están en un solo sitio (`app.core.encryption.PREFIJOS_CIFRADOS`).

## 5. Informe verificable (`POST /cifrado/informe`)

JSON `contecflow-cifrado-en-reposo/v1`: claves (versión, proveedor, referencia enmascarada, estado, huella corta,
fechas), comprobación de cada versión con su KMS, versión activa, secretos por formato (`sobre`, `secret_key`,
`kms_global`, `otro`), muestra de ficheros (hasta `CIFRADO_INFORME_MAX_FICHEROS`) o modo SSE de S3, evidencia de la
base y **avisos** (`sin_clave_activa`, `secretos_sin_sobre`, `ficheros_sin_cifrar`, `s3_sin_cifrado_servidor`,
`bd_sin_evidencia`, `clave_no_comprobada`). Firmado **Ed25519** con la clave de exportación de la auditoría y con la
clave pública dentro: el auditor lo comprueba sin acceso al sistema como la exportación de la cadena
(`app.db.cadena_auditoria.comprobar_firma(doc)` o cualquier verificador Ed25519 sobre el JSON canónico sin
`signature`). Auditoría `GENERATE` con la huella SHA-256 del documento.

## 6. Pantalla

Configuración › Seguridad › **Cifrado en reposo** (`CifradoSection.tsx`, kit): alta y rotación, versiones con su
estado y huella, comprobar, recifrar, generar y descargar el informe firmado. Capacidad `cifrado.administrar` (admin).

## 7. GRC

- **Auditoría:** `CREATE`, `ROTATE`, `REENCRYPT`, `VERIFY`, `GENERATE` en `claves_de_cifrado`, cadena de la empresa.
- **RGPD:** no hay datos personales en la tabla de claves (solo quién la creó). Cifrar no cambia la retención ni el
  bloqueo legal de lo cifrado. **Atención:** borrar la empresa o bajar la migración 288 borra las claves envueltas y
  deja ilegible lo cifrado con ellas (es el «borrado criptográfico»); la copia de seguridad de la base debe incluir
  la tabla y la clave maestra local debe guardarse aparte.
- **Privilegios:** `cifrado.administrar` (admin de la empresa). La DEK, el sobre y la clave maestra no salen nunca por
  la API.
- **BPM:** proceso `encryption_key_rotation`, ver docs/BPM.md.

## 8. Límites

- Sin clave de empresa todo sigue como antes (SECRET_KEY): es opcional por empresa y se activa al darla de alta.
- La caché de DEK vive en la memoria del proceso; con varios procesos, una rotación tarda como mucho
  `KMS_CACHE_SEGUNDOS` en verse en todos (lo antiguo se sigue abriendo igual).
- Las URL prefirmadas de S3 entregan el objeto tal cual: por eso en S3 el cifrado es el del servidor de S3, no el sobre.
