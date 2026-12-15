# 00 · Preparación (área PRE)

Cómo dejar el entorno listo para una pasada del UAT, manual o automática.

## Dos maneras de pasar el UAT

| | Manual (este documento) | Automática (`python scripts/e2e.py`) |
|---|---|---|
| Qué es | Una persona sigue los casos paso a paso y marca OK/KO | Un navegador real (Chromium) ejecuta los **flujos de negocio completos** de `e2e/` |
| Dónde | La aplicación de pruebas (nunca la de producción) | Una copia aislada que el script crea y borra: PostgreSQL efímero, API y web propias |
| Datos | Demo (`setup demo`) | Demo sin la historia (o con ella: `--historia`) |
| Resultado | [99_registro_de_ejecucion.md](99_registro_de_ejecucion.md) | `e2e/resultados/ultima_pasada.md` (casos UAT comprobados, KO y errores de consola) |

La automática no sustituye a la manual en lo que necesita ojo humano (aspecto, textos, comodidad), pero sí demuestra
en cada pasada que los flujos de negocio funcionan de punta a punta con cada rol.

## UAT-PRE-001 · Levantar la aplicación de pruebas con la demo
- **Ruta:** — · **Rol:** responsable del UAT · **Tipo:** preparación
- **Precondición:** Docker Desktop arrancado. **Nunca** sobre la base de producción: la demo rehace la base.
- **Pasos:**
  1. En la carpeta del repositorio: `setup.bat demo` (Windows) o `./setup.sh demo` (Linux/Mac).
  2. Esperar al mensaje final con las direcciones (web en `http://localhost:8080`).
  3. Anotar la contraseña de los usuarios de la demo que imprime la siembra.
- **Esperado:**
  - La web abre la pantalla de entrada en castellano; `http://localhost:8080/health` responde.
  - La siembra termina sin errores (incluida la historia de 10 años).
- **Resultado:** ☐ OK ☐ KO — notas:

## UAT-PRE-002 · Usuarios de la pasada
- **Ruta:** `/login` · **Rol:** todos · **Tipo:** preparación
- **Pasos:**
  1. Comprobar que se puede entrar con cada usuario de la tabla de [01_roles_y_accesos.md](01_roles_y_accesos.md).
  2. Crear los que faltan (Team Lead y Externo) con UAT-ROL-001.
- **Esperado:**
  - Todos entran; los que deben cambiar la contraseña la cambian la primera vez.
- **Resultado:** ☐ OK ☐ KO — notas:

## UAT-PRE-003 · Navegadores y dispositivos
- **Ruta:** — · **Rol:** responsable del UAT · **Tipo:** preparación
- **Pasos:**
  1. Preparar Chrome/Edge y Firefox de escritorio (ventana de 1440×900 y de 1280×720) y un móvil o la vista móvil del
     navegador (390×844).
- **Esperado:**
  - Los casos transversales de [03_transversales.md](03_transversales.md) se pasan en los tres.
- **Resultado:** ☐ OK ☐ KO — notas:

## UAT-PRE-004 · Cómo registrar un KO
- **Ruta:** — · **Rol:** responsable del UAT · **Tipo:** preparación
- **Pasos:**
  1. Marcar KO en la casilla del caso y en el registro de la pasada.
  2. Anotar: pasos exactos, qué se esperaba, qué pasó, captura y hora (para buscarlo en la auditoría y en los logs).
  3. Abrir un ticket en Service Desk enlazando el identificador del caso.
- **Esperado:**
  - Cada KO tiene su ticket y el caso se vuelve a pasar cuando el ticket se resuelve.
- **Resultado:** ☐ OK ☐ KO — notas:

## UAT-PRE-005 · Pasada automática extremo a extremo
- **Ruta:** — · **Rol:** responsable del UAT · **Tipo:** automática
- **Precondición:** Docker Desktop arrancado; el repositorio con `setup` hecho (entorno `.venv` y `frontend/node_modules`).
- **Pasos:**
  1. `python scripts/e2e.py` (con `--ver` para seguirlo en un navegador visible; `-k ausencias` para un solo flujo).
  2. Al terminar, abrir `e2e/resultados/ultima_pasada.md`.
- **Esperado:**
  - El script crea su propia copia (contenedor `contecflow-e2e-pg-…`, puertos libres) y la borra al acabar, también si
    falla: no queda ningún proceso ni contenedor suyo y la aplicación de producción no se toca.
  - El informe lista cada flujo, los casos del UAT que comprueba, OK/KO, el tiempo y los errores de consola o 5xx.
- **Resultado:** ☐ OK ☐ KO — notas:
