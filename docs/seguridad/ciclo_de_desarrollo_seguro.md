# Ciclo de desarrollo seguro de contecflow

**Fecha:** 29-11-2026. **Origen:** [CERTIFICACIONES.md](../CERTIFICACIONES.md) §14 (fase 4) y
decisión 3: alcance SaaS e instalado en cliente; revisión independiente **por versión** antes de producción (no por
commit), SBOM y versiones firmadas; en el día a día se sigue en `main` sin ramas. **Sin hooks ni CI:** cada paso lo
lanza una persona.

Normas: IEC 62443-4-1 (prácticas SM, SR, SD, SI, SVV, DM, SUM y SG), ISO/IEC 27001:2022 A.8.25 a A.8.32 y gestión
de cambios de SOX/SOC 1 a nivel de versión. Programa que lo evidencia: «contecflow como proveedor» en
Certificaciones (§7). Guía operativa del despliegue: [DESPLIEGUE.md](../DESPLIEGUE.md) §D.

---

## 1. Alcance y papeles

| Alcance | Qué se entrega | Qué controla este ciclo |
|---|---|---|
| SaaS | La etiqueta `vX.Y.Z` desplegada por contecnova (DESPLIEGUE A/B) | Todo el ciclo y la operación |
| Instalado en cliente | `contecflow-vX.Y.Z.tar.gz` + `SHA256SUMS` + `MANIFIESTO.json` + SBOM | El ciclo hasta la entrega; la operación es del cliente (guías, §6) |

| Papel | Quién | Qué hace |
|---|---|---|
| Autor | quien escribe y confirma en `main` | Cambios con prueba general manual antes de subir (regla de la casa) |
| Revisor | **otra persona**: ni autora, ni coautora (`Co-Authored-By`), ni quien confirmó ningún commit de la versión | Revisa el diff completo desde la versión anterior y registra el resultado |
| Publicador | cualquiera con acceso al repositorio | SBOM, análisis, manifiesto, etiqueta y despliegue |
| Responsable de seguridad del producto | dirección | Acepta riesgos (`--aceptar-riesgo`), avisos de seguridad, firmantes permitidos |

## 2. Proceso de versión

```
main (sin ramas) ──► release estado ──► release revisar <v>  (OTRA persona)  ──► release <v> ──► push etiqueta ──► despliegue
                                       └ versiones/revisiones/<v>.json            └ SBOM, pip-audit, npm audit,
                                         confirmado por el revisor (firmado)        ruff S, tar.gz, manifiesto,
                                                                                    etiqueta firmada con su huella
```

Comandos (los tres hacen lo mismo; lógica única en `scripts/release.py`):

| Paso | Windows | Linux/macOS | make |
|---|---|---|---|
| Estado | `setup.bat release estado` | `./setup.sh release estado` | `make release-estado` |
| Revisión | `setup.bat release revisar v1.4.0 --resultado aprobada --notas "..."` | `./setup.sh release revisar ...` | `make release-revisar VERSION=v1.4.0 NOTAS="..."` |
| Publicar | `setup.bat release v1.4.0 [--aceptar-riesgo "..."] [--exigir-firmas]` | `./setup.sh release v1.4.0` | `make release VERSION=v1.4.0 [RIESGO="..."]` |
| Verificar | `setup.bat release verificar v1.4.0` | `./setup.sh release verificar v1.4.0` | `make release-verificar VERSION=v1.4.0` |

Herramientas: `requirements-release.txt` (`cyclonedx-bom`, `pip-audit`, `ruff`; se instalan solas la primera vez)
y `npx @cyclonedx/cyclonedx-npm@1.19.3` para el SBOM del frontend (versión fija, `CYCLONEDX_NPM_VERSION` la
cambia; no va en `package.json` para no alterar el `package-lock.json` que describe). Necesitan red.

**Aceptación (UAT) antes de publicar** (15-12-2026): cada versión pasa la prueba de aceptación de
[`docs/uat/`](../uat/README.md): la pasada automática extremo a extremo (`setup e2e`, copia aislada) y los casos
manuales de las áreas tocadas, siempre ROL y SEG completos. El registro de la pasada
([99_registro_de_ejecucion.md](../uat/99_registro_de_ejecucion.md)) se adjunta a la revisión de la versión. Criterio:
ningún KO en roles ni seguridad, ninguno bloqueante en el resto, y cada KO restante con su ticket.

## 3. Cómo se impone la revisión independiente

Se eligió lo más simple y auditable: **un fichero de revisión confirmado en el propio repositorio por quien
revisa**. No hace falta otra herramienta ni otra base de datos; el historial de git es la traza y la firma del
commit, la prueba de identidad.

`release revisar <v>` (lo ejecuta el revisor):

1. exige árbol limpio (se revisa lo confirmado) y que la etiqueta no exista;
2. calcula el rango desde la última etiqueta `v*` hasta `HEAD` (sin contar commits que solo tocan
   `versiones/revisiones/`);
3. **se niega** si el correo o el nombre de `git config user.*` aparece como autor, coautor (`Co-Authored-By`) o
   quien confirmó alguno de esos commits (`git log`; se ignora el confirmador neutro de la forja);
4. escribe `versiones/revisiones/<v>.json` (revisor, fecha UTC, desde/hasta, commits con autor, autores,
   resultado `aprobada|rechazada`, notas obligatorias si se rechaza, declaración de alcance) y lo confirma como
   commit propio, con `-S` si hay `user.signingkey`.

`release <v>` (lo ejecuta quien publica) **no publica** si:

- no hay `versiones/revisiones/<v>.json` confirmado en `HEAD`, o no es de esa versión, o no está `aprobada`;
- el commit revisado no está en la historia de `HEAD`, o la revisión no parte de la última versión publicada;
- hay cambios entre lo revisado y `HEAD` fuera de `versiones/revisiones/` («hay que revisar otra vez»);
- el revisor aparece en los commits del rango, o el commit de la revisión no lo hizo el revisor;
- el commit de la revisión está firmado por otra persona (con `gpg.ssh.allowedSignersFile` el firmante es el
  correo de `versiones/firmantes_permitidos`);
- con `--exigir-firmas`: la revisión o la etiqueta no van firmadas.

**Firmas: obligatorias en producción, opcionales en desarrollo (decisión del 30-11-2026).** «Producción» se
decide con el mecanismo de entorno que ya existe: `ENVIRONMENT` (variable de entorno o `.env`; sin valor cuenta como
producción, igual que `setup.sh`) y `ENTORNOS_SEGUROS` de `app/core/entornos_admitidos.py` (`development`, `dev`, `local`,
`test`, `testing`, `demo`); todo lo demás es producción. En producción `revisar` y `publicar` **se niegan** si:
no hay clave de firma; `versiones/firmantes_permitidos` no tiene ningún firmante real (solo comentarios);
el commit de revisión no pasa `git verify-commit` (firmante de `versiones/firmantes_permitidos`, con
`gpg.ssh.allowedSignersFile`); o la etiqueta no pasa `git tag -v` (si falla, se borra la etiqueta recién creada).
`verificar` da la versión por no válida si la firma de la etiqueta no lo es. El mensaje de error dice qué falta y
cómo arreglarlo (§4). En desarrollo, sin clave o sin firmantes el proceso funciona, avisa y deja «sin_firma» en el
manifiesto: la identidad del revisor es entonces solo la de `git config` (declarativa). `--exigir-firmas` sigue
sirviendo para obligar también en desarrollo (p. ej. ensayo para la auditoría externa). El manifiesto guarda
`firmas_obligatorias` y `entorno`.

## 4. Firmas

SSH (lo más simple):

```
git config gpg.format ssh
git config user.signingkey ~/.ssh/id_ed25519.pub
git config gpg.ssh.allowedSignersFile versiones/firmantes_permitidos
```

y una línea `correo clave-pública` por persona en `versiones/firmantes_permitidos` (cambiarlo es un cambio más:
entra en la revisión de la versión). GPG: `git config user.signingkey <id>`. La etiqueta se crea con `git tag -s`
cuando hay clave y, solo en desarrollo, si no la hay, con `git tag -a` y aviso (en producción no se crea). Su mensaje lleva revisor, publicador, huella SHA-256 del
manifiesto, riesgo aceptado y la lista `SHA256SUMS`: **la firma de la etiqueta cubre el manifiesto y, con él, cada
artefacto**.

## 5. Artefactos de cada versión (`versiones/<v>/`)

| Fichero | Contenido | ¿En git? |
|---|---|---|
| `sbom-backend.cdx.json` | SBOM CycloneDX JSON de `requirements.lock` (cyclonedx-py; también las dependencias indirectas) | sí (commit de evidencias) |
| `sbom-frontend.cdx.json` | SBOM CycloneDX JSON de `frontend/package-lock.json` (cyclonedx-npm) | sí |
| `auditoria-pip.json` | pip-audit (OSV/PyPI) | sí |
| `auditoria-npm.json` | npm audit | sí |
| `sast-ruff.json` | ruff `--select S` (equivalente a bandit), informativo | sí |
| `contecflow-<v>.tar.gz` | `git archive` del commit etiquetado | no (`.gitignore`); se entrega al cliente |
| `MANIFIESTO.json` | versión, commit, revisión (con su SHA-256 y firma), análisis, riesgo aceptado, artefactos con SHA-256 | sí |
| `SHA256SUMS` | formato `sha256sum -c` | sí |

Criterio del análisis: bloquea con vulnerabilidades en pip-audit, con críticas o altas en npm audit o si una
herramienta no corrió; `--aceptar-riesgo "motivo"` lo permite y deja motivo, persona, fecha y problemas en el
manifiesto y en la etiqueta. El SAST no bloquea (hay deuda conocida); su tendencia se revisa en la revisión.

## 6. Correspondencia con IEC 62443-4-1

| Práctica | Qué se hace | Evidencia |
|---|---|---|
| **SM** Gestión de la seguridad (SM-1 a SM-13) | Este documento, papeles (§1), alcance SaaS/instalado, proceso documentado y mejorado con CAPA; integridad de los artefactos y protección de claves (SM-8, SM-9, SM-12) | este fichero; `scripts/release.py`; `versiones/firmantes_permitidos`; programa «contecflow como proveedor» |
| **SR** Requisitos de seguridad | Contexto de seguridad del producto y requisitos por módulo en los documentos de diseño (`docs/*.md`), revisados en la revisión de versión | `docs/` y [modelado_de_amenazas.md](modelado_de_amenazas.md) (STRIDE, 09-12-2026) |
| **SD** Diseño seguro | Defensa en profundidad documentada (aislamiento por empresa, capacidades, ABAC, cadena de auditoría) | `docs/seguridad/*.md`; carencia pendiente de revisión de diseño formal |
| **SI** Implementación segura | Reglas de codificación (ruff, errores con código, sin `eval`), revisión por versión del diff completo, SAST informativo | `ruff.toml`; `sast-ruff.json`; revisión |
| **SVV** Verificación y validación | Prueba general manual antes de subir; tests de aislamiento, guardas y rutas anónimas; análisis de dependencias por versión; **independencia** de quien revisa (SVV-5) | `tests/`; `auditoria-*.json`; `versiones/revisiones/` |
| **DM** Gestión de defectos | SECURITY.md (recepción, plazos), incidencias del Service Desk, CAPA del módulo de Certificaciones, avisos | `SECURITY.md`; `docs/seguridad/avisos_de_seguridad.md` |
| **SUM** Gestión de actualizaciones | Cada corrección sale como versión revisada, con SBOM y firmada; el cliente la verifica | `release verificar`; DESPLIEGUE §D |
| **SG** Guías de seguridad | Despliegue, configuración, endurecimiento, rutas anónimas, controles complementarios del cliente (CUEC) | `docs/DESPLIEGUE.md`; `docs/CONFIGURACION.md`; `docs/seguridad/` |

## 7. ISO/IEC 27001:2022 A.8.25–A.8.32 y SOX/SOC 1

| Control | Cómo se cumple |
|---|---|
| A.8.25 Ciclo de vida de desarrollo seguro | Este documento y el proceso de §2 |
| A.8.26 Requisitos de seguridad de las aplicaciones | Documentos de diseño por módulo; capacidades y aislamiento obligatorios (`docs/seguridad/guardas_por_capacidad.md`) |
| A.8.27 Arquitectura y principios de ingeniería segura | `docs/seguridad/*.md` (empresa obligatoria, entrada y salida, políticas de cuenta) |
| A.8.28 Codificación segura | ruff, SAST por versión, revisión |
| A.8.29 Pruebas de seguridad en desarrollo y aceptación | Prueba general obligatoria antes de subir; análisis por versión; pruebas de intrusión anuales (pendiente, §8) |
| A.8.30 Desarrollo externalizado | Los externos trabajan con las mismas reglas; sus commits entran en la misma revisión |
| A.8.31 Separación de entornos | `app/core/comprobacion_de_produccion.py` impide arrancar en producción con secretos de desarrollo; se despliega una etiqueta, no `main` |
| A.8.32 Gestión de cambios | Cambio = commit en `main`; paso a producción = versión revisada por otra persona, etiquetada y firmada; emergencia: misma revisión, pudiendo ser posterior al despliegue dentro de 2 días laborables y registrada como cambio de emergencia en el CAB |

**SOX / SOC 1 (gestión de cambios a nivel de versión):** población = etiquetas `v*` del periodo; para cada una el
auditor comprueba `versiones/revisiones/<v>.json` (aprobada, revisor ≠ autores, antes de la etiqueta),
`MANIFIESTO.json` y la firma (`git tag -v`, `git verify-commit`). Es el objetivo de control CO-2 del marco SOC 1
del programa. La aprobación independiente es por versión: los commits individuales no se aprueban uno a uno, y
así se declara en la descripción del sistema del informe SOC 1.

## 8. Medición de carencias del producto (29-11-2026)

Recorrido del código frente a la matriz del programa. La tabla viva está en
`app/data/certificaciones/contecflow_proveedor.yaml` (`cobertura` y `carencias`) y en el programa.

| Carencia (§5) | Estado | Dónde / motivo |
|---|---|---|
| Revisión periódica de accesos | Cubierta | Recertificación con campañas y medida automática |
| PAM: registro de lo que hace el superadmin | **Implementada ahora** | `app/services/accion_superadmin.py` (cada petición que modifica, `SUPERADMIN_ACTION`, sesión aparte) |
| PAM: elevación temporal (JIT) | **Implementada 09-12-2026** (PENDIENTE 54) | `app/services/pam.py`, [elevacion_temporal.md](elevacion_temporal.md) |
| Flujo NIS2 con plazos y notificación | Cubierta | Módulo NIS2 de Certificaciones |
| Clasificación de la información y prototipos | **Implementada 09-12-2026** (PENDIENTE 54) | `app/services/clasificacion.py`, [clasificacion_de_la_informacion.md](clasificacion_de_la_informacion.md) |
| Gestión de claves y cifrado en reposo demostrable | **Implementada 09-12-2026** (PENDIENTE 54); prueba con KMS real, del usuario | `app/services/cifrado/`, [cifrado_en_reposo.md](cifrado_en_reposo.md) |
| Exportación a SIEM | **Implementada ahora** | `GET /api/v1/enterprise/audit-log/siem` (ECS NDJSON o CEF, incremental por `seq`) |
| Cierre de periodos sin modificación posterior | **Implementada 09-12-2026** (PENDIENTE 54) | `app/services/cierre_de_periodos.py`, `app/db/periodos_cerrados.py`, [CIERRE_DE_PERIODOS.md](../CIERRE_DE_PERIODOS.md) |
| Vulnerabilidades y aviso a clientes | **Implementada ahora** | Análisis obligatorio por versión, `SECURITY.md`, registro de avisos, `POST /certificaciones/contecflow/avisos-seguridad` |
| Avisos de npm abiertos | Pendiente (tarea pequeña) | Revisarlos; la próxima versión no sale sin cerrarlos o aceptarlos |
| Zonas y conductos en la CMDB | **Implementada 09-12-2026** (PENDIENTE 54) | `app/services/cmdb_zonas.py`, [CMDB_ZONAS_Y_CONDUCTOS.md](../CMDB_ZONAS_Y_CONDUCTOS.md) |
| Desarrollo seguro (revisión, SBOM, firma) | **Implementada ahora** | Este documento y `scripts/release.py` |
| Modelado de amenazas, pruebas de intrusión, prueba de DR | Modelado **hecho 09-12-2026** ([modelado_de_amenazas.md](modelado_de_amenazas.md)); intrusión: plan y lista listos ([plan_de_pruebas_de_intrusion.md](plan_de_pruebas_de_intrusion.md)), **la ejecuta un tercero contratado por el usuario**; DR: [plan_de_dr.md](plan_de_dr.md) | Intrusión: trabajo de terceros |

Arreglo de paso: `programas._medida` tenía mal sangrada la rama de `retencion_datos`, y las medidas de
recertificación, proveedores, CMDB, vulnerabilidades, CAB e incidentes no se calculaban nunca (salían «no
medible»). Corregido el 29-11-2026.

## 9. GRC de lo nuevo

- **Auditoría:** `SUPERADMIN_ACTION` (recurso `plataforma`, cadena global), `EXPORT` de `audit_siem` (formato,
  filas, cursor), `GENERATE` del programa (resumen), `NOTIFY` de `aviso_seguridad` (gravedad, versión, empresas,
  destinatarios). El proceso de versión deja su traza en git (commit de revisión, etiqueta) y en `versiones/<v>/`.
- **Retención:** los registros nuevos son filas de `audit_logs` (retención y bloqueo legal del registro de
  auditoría); las evidencias de cobertura son `cert_evidencias` (retención del módulo). Las revisiones y
  manifiestos se conservan en el repositorio sin caducidad (evidencia de la versión mientras tenga soporte y 7 años
  después, como SOX).
- **Privilegios:** exportación SIEM con `empresa.administrar` (la cadena global solo superadmin); programa con
  `certificaciones.gestionar`; aviso de seguridad solo superadmin. Las exportaciones al SIEM no llevan valores
  antiguos/nuevos ni metadatos (minimización RGPD), solo los nombres de los campos cambiados.
- **RGPD:** el revisor queda identificado (nombre y correo) en el repositorio: es un dato laboral necesario para la
  rendición de cuentas (interés legítimo, art. 6.1.f) y no se suprime mientras la versión sea evidencia.
- **BPM:** proceso `product_release` («Versión del producto: revisión independiente → SBOM → firma → despliegue»),
  ver docs/BPM.md.

## 10. Riesgos y límites

- Sin firmas configuradas, la identidad del revisor es declarativa (`git config`); un autor podría hacerse pasar
  por otro. Mitigación: en producción las firmas SSH con `firmantes_permitidos` son obligatorias (`release` se niega sin ellas); en desarrollo la identidad sigue siendo declarativa.
- La comprobación de independencia compara correos y nombres: un mismo humano con dos identidades no se detecta.
  Mitigación: firmantes permitidos (una clave por persona) y revisión del fichero en la auditoría interna.
- Quien tiene acceso de escritura a `main` puede saltarse el proceso desplegando `main` en lugar de la etiqueta.
  Es un control **manual** por decisión (sin hooks ni CI): la medida es la auditoría (etiqueta desplegada =
  etiqueta con revisión) y se comprueba en la revisión trimestral de cambios.
- `pip-audit` y `npx` necesitan red; sin ella hay que aceptar el riesgo con motivo o repetir.
- **Vulnerabilidades aceptadas (PENDIENTE 103, 22-12-2026).** Una CVE sin corrección publicada cuyo código no usa
  contecflow se acepta en `docs/seguridad/vulnerabilidades_aceptadas.json`: motivo, nombres que no pueden usarse
  (`sin_uso`), versión del lock y `revisar_antes` (máx. 90 días). `release.py` la deja en el informe
  (`aceptadas`) sin bloquear; `ci_local.sh` y `make pip-audit` la ignoran con `--ignore-vuln` solo mientras está
  vigente. `tests/test_vulnerabilidades_aceptadas_103.py` falla si caduca más allá de 90 días, si cambia la versión del
  lock o si alguien empieza a usar el código vulnerable. `python scripts/vulnerabilidades_aceptadas.py --listar`.
- El SBOM del backend describe `requirements.lock` (todo lo que se instala, con hashes; desde el 04-12-2026), y
  `pip-audit` revisa ese mismo lock; el de frontend, el `package-lock.json`.
