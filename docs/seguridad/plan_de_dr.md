# Plan y prueba de recuperación ante desastres (DR)

PENDIENTE 54 (09-12-2026). Carencia «prueba de recuperación ante desastres registrada» del programa «contecflow
como proveedor» (controles `preparacion-tic-continuidad` y `copias-seguridad`; ISO 27001 A.5.30 y A.8.13,
ISO 22301 8.5, SOC 1 CO-6). Sin migración ni tablas: el acta es un fichero con huella que se adjunta como
evidencia en Certificaciones.

## 1. Qué se copia y cómo se restaura

| Pieza | Copia (`setup backup`, `scripts/copia_docker.py`) | Restauración (`setup restore`) |
|---|---|---|
| Base PostgreSQL | `pg_dump -Fc` comprobado con `pg_restore --list` | `pg_restore --clean --if-exists --no-owner` |
| Ficheros S3 (volumen `S3_VOLUME`) | `ficheros.tar.gz` | se vacía el volumen y se descomprime |
| Ficheros de la app (`contecflow_uploads_data`) | `uploads.tar.gz` (si existe) | igual |
| Integridad | `MANIFIESTO` con SHA-256 de cada pieza y revisión de Alembic | `verificar` antes de tocar nada |

El cifrado en reposo de las copias es el del almacén donde se guardan (ver [cifrado_en_reposo.md](cifrado_en_reposo.md)).
Las copias contienen datos personales: misma retención que la base (`BACKUP_KEEP`) y fuera de git (`backups/`).

## 2. Prueba de recuperación (`setup prueba-recuperacion`)

```
./setup.sh prueba-recuperacion [<carpeta de la copia>]      setup.bat prueba-recuperacion [<carpeta>]
python scripts/prueba_recuperacion.py [<copia>] [--sin-cadena]
```

Sin carpeta usa la copia más reciente de `BACKUP_DIR` (salta las `…-antes-de-…`). **Nunca toca la base ni los
volúmenes del usuario**: crea un PostgreSQL propio `contecflow-dr-<hex>` (imagen `DR_IMAGEN_POSTGRES`, la del
compose; solo en 127.0.0.1 y en un puerto libre; datos en tmpfs) y volúmenes propios, y los borra al acabar aunque
algo falle. Si la prueba se corta de golpe (proceso matado) y no llega a borrarlos, la siguiente borra los entornos
`contecflow-dr-<hex>` de más de `DR_RESTOS_TRAS_HORAS` horas (6; desde el 14-12-2026, tras encontrar uno vivo 22 h
con la copia restaurada).

| Paso | Qué hace | Falla si |
|---|---|---|
| verificar | huellas del MANIFIESTO y paquetes (el mismo `verificar` de `setup restore`) | huella distinta o paquete dañado |
| entorno | PostgreSQL limpio y volúmenes nuevos | no arranca en `DR_ESPERA_POSTGRES_S` |
| base | `pg_restore --no-owner --no-privileges --exit-on-error` | cualquier error de restauración |
| ficheros | cada paquete a su volumen nuevo | — |
| comprobaciones | Alembic = MANIFIESTO; tablas y filas restauradas; ficheros y bytes restaurados = los del paquete; cadena HMAC de `audit_logs` de cada empresa con `app/db/cadena_auditoria.verificar` y la `SECRET_KEY` del despliegue | algo no cuadra o alguna empresa tiene la cadena rota |

**RTO medido** = desde que empieza la restauración (entorno) hasta que todo está comprobado. **RPO medido** =
antigüedad de la copia al hacer la prueba (lo que se perdería si el desastre fuera ahora; con copia diaria, ≤ 24 h).
Objetivos en el `.env`: `DR_RTO_OBJETIVO_MIN` (60) y `DR_RPO_OBJETIVO_HORAS` (24).

Resultado **apto** si cumple los dos objetivos y todas las comprobaciones; si no, **no apto** y sale con 1. Sin la
`SECRET_KEY` o sin las dependencias de la app (modo Docker sin `.venv`), la cadena sale «no verificada» con el
motivo y el resultado es no apto; `--sin-cadena` la omite (se dice en el acta).

## 3. Acta y evidencia

`<BACKUP_DIR>/actas-dr/acta-dr-<fecha>.json` y `.md`: copia, revisión, resultado, RTO/RPO con objetivo, segundos
de cada paso, tablas/filas, ficheros y bytes, cadena (empresas, filas, rotas) y la SHA-256 del JSON. Solo
recuentos: ni datos personales ni identificadores. Se adjunta en **Certificaciones › contecflow como proveedor ›
evidencias** del control `preparacion-tic-continuidad` (proceso BPM `dr_drill`). Frecuencia: una vez al año como
mínimo y tras cada cambio de infraestructura o de versión mayor de PostgreSQL.

## 4. Medido (09-12-2026, Docker 29.9.3, `pgvector/pgvector:pg16`)

`tests/docker/test_recuperacion_dr_docker.py` (2/2): origen con el esquema real (`scripts/migrar.py`, cabeza
`300_ticket_a_pr_gitlab_y_repos_grandes`), una empresa y 25 entradas encadenadas escritas con `audit_log`, y dos
ficheros (300 005 bytes); copia en el formato de `setup backup`; **se borra el origen** (contenedor y volumen); la
prueba restaura en limpio:

| Medida | Valor |
|---|---|
| Resultado | apto |
| RTO medido | 0,163 min (entorno 1,44 s · base 3,25 s · ficheros 0,53 s · comprobaciones 4,55 s) |
| RPO medido | 0,001 h (copia recién hecha) |
| Tablas / con filas / filas | 585 / 3 / 27, idénticas fila a fila al origen |
| Ficheros | 2 ficheros, 300 005 bytes → iguales |
| Cadena HMAC | 1 empresa, 25 filas, 0 rotas |
| Copia alterada (huella distinta) | no se restaura y no deja contenedores |

Con la pila real (`setup start` + `setup backup`) y la base de producción el RTO crece con el tamaño; esa medida
es la del acta anual del operador.

## 5. Procedimiento ante un desastre real

1. Aislar la causa (no restaurar sobre un sistema comprometido sin parchear).
2. Elegir la copia: la última íntegra (`python scripts/copia_docker.py verificar <copia>`).
3. `setup restore <copia>` (hace antes una copia de lo actual y pide escribir RESTAURAR).
4. `setup update` si la copia es de una versión anterior (aplica las migraciones que falten).
5. Verificar la cadena de auditoría (Configuración › Auditoría › Verificar) y abrir un PIR del incidente.
