@echo off
setlocal EnableDelayedExpansion

:: Contecflow - Script de instalación para Windows
:: Uso (sin argumentos muestra esta lista):
:: 02-12-2026: Docker es el modo POR DEFECTO, igual que produccion (todo el stack en contenedores,
:: con controles previos, copias y actualizacion). El modo sin contenedores de app queda como
:: `setup.bat dev ...`, solo para programar con recarga en caliente, y tambien con PostgreSQL y
:: Redis en Docker (nunca SQLite). Logica en scripts\docker_stack.py y scripts\copia_docker.py.
::   setup.bat install  - controles, construye y arranca todo; si la base esta vacia pregunta demo/clean
::   setup.bat demo^|clean - igual, sembrando ese modo de datos
::   setup.bat start [demo^|clean] - arranca (reconstruye lo que haya cambiado)
::   setup.bat stop     - para todos los contenedores (conserva los datos)
::   setup.bat status   - estado de los contenedores y URLs
::   setup.bat update   - git pull, copia previa, imagenes nuevas, migraciones y salud
::   setup.bat check    - solo los controles previos (Docker, WSL2, Compose, memoria, disco, puertos)
::   setup.bat backup   - copia de la base y los ficheros del stack en backups\
::   setup.bat restore ^<carpeta^> - restaura una copia (verifica integridad antes)
::   setup.bat prueba-recuperacion [^<carpeta^>] - prueba de recuperacion en entorno limpio (RTO/RPO, acta)
::   setup.bat pruebas-intrusion ^<url^> - ZAP y nuclei en Docker; informe para CAPA
::   setup.bat migrar-almacen-s3 [--simular^|--sin-borrar^|--limite N] - ficheros locales (uploads) a S3/MinIO
::   setup.bat docker-clean - borra los volumenes regenerables (conserva PostgreSQL y S3)
::   setup.bat dev [install^|demo^|clean^|start^|stop^|update^|backup^|restore] - modo programador
::   setup.bat test-postgres / e2e / cobertura / lint-css - calidad a mano (ver README)
::   setup.bat release ...  - proceso de version (scripts\release.py)
::   SETUP_INIT_MODE=demo^|clean setup.bat start  - modo no interactivo (CI/CD)
::   BACKEND_PORT / FRONTEND_PORT / CF_POSTGRES_PORT / CF_REDIS_PORT - puertos (8000 / 3000 / 5434 / 6381)
::   BACKEND_HOST - donde escucha la API (127.0.0.1)
::   CONTECFLOW_TAREAS=auto^|celery^|integrado - como corren las tareas programadas
::   CONTECFLOW_INFRA_DOCKER=0 - modo dev con un PostgreSQL propio (no levanta el de Docker)
:: La logica comun con setup.sh vive en scripts\*.py (preparar_local, migrar, comprobar_esquema,
:: docker_stack, modo_tareas, sincronizar_contrasenas_demo, credenciales_iniciales, copia_local,
:: release...): los dos lanzadores hacen lo mismo, con los mismos pasos y mensajes.

:: La consola de Windows arranca en la pagina de codigos 850 o 1252, y el
:: sembrado imprime «checks» y avisos con caracteres fuera de ASCII: 81 `print`
:: en 14 ficheros. Sin esto, `setup.bat demo` moria con UnicodeEncodeError a
:: mitad del sembrado y dejaba la base CON CERO USUARIOS — instalacion
:: aparentemente hecha y sin forma de entrar.
::
:: `PYTHONUTF8=1` es el modo UTF-8 de Python 3.7+: afecta a todo lo que lanza
:: este script, no solo al sembrado. Se fija aqui y no con `chcp` para no
:: cambiarle la consola al usuario.
set PYTHONUTF8=1

:: Puertos: los del entorno si vienen (set BACKEND_PORT=8010 y luego setup.bat
:: start); si no, los de siempre. Igual que setup.sh. Hasta el 23-11-2026
:: estaban fijos y un "set BACKEND_PORT=..." previo se pisaba aqui.
if not defined BACKEND_PORT set "BACKEND_PORT=8000"
if not defined FRONTEND_PORT set "FRONTEND_PORT=3000"
set SCRIPT_DIR=%~dp0
set SCRIPT_DIR=%SCRIPT_DIR:~0,-1%
set REQUESTED_MODE=
set INIT_MODE=

echo.
echo  ============================================
echo    CONTECFLOW
echo    Professional Services Automation
echo  ============================================
echo  Plataforma PSA Enterprise
echo.

:: Sin argumentos se muestra la ayuda (igual que setup.sh). Antes, `setup.bat`
:: a secas lanzaba la instalacion completa con pregunta interactiva, y cualquier
:: opcion desconocida (p. ej. `setup.bat Demo2`) hacia lo mismo en silencio.
set "CMD=%~1"
set "ARG=%~2"
if "%CMD%"=="" goto :usage

if /I "%CMD%"=="help"   goto :usage
if /I "%CMD%"=="-h"     goto :usage
if /I "%CMD%"=="--help" goto :usage
if /I "%CMD%"=="/?"     goto :usage

if /I "%CMD%"=="dev"           goto :modo_dev
if /I "%CMD%"=="test-postgres" goto :calidad
if /I "%CMD%"=="e2e"           goto :calidad
if /I "%CMD%"=="cobertura"     goto :calidad
if /I "%CMD%"=="lint-css"      goto :lint_css
if /I "%CMD%"=="release"       goto :release

:: Modo por defecto: todo en Docker (scripts\docker_stack.py, el mismo que setup.sh).
:: docker / docker-start / docker-up / docker-stop / docker-status: nombres de antes del 02-12-2026.
if "%ARG%"=="" set "ARG=%SETUP_INIT_MODE%"
set "DS_ORDEN="
if /I "%CMD%"=="install"       set "DS_ORDEN=arrancar preguntar"
for %%m in (demo seed) do if /I "%CMD%"=="%%m" set "DS_ORDEN=arrancar demo"
for %%m in (clean zero cero admin-only admin_only) do if /I "%CMD%"=="%%m" set "DS_ORDEN=arrancar clean"
for %%m in (start docker docker-start docker-up) do if /I "%CMD%"=="%%m" set "DS_ORDEN=arrancar %ARG%"
for %%m in (stop docker-stop) do if /I "%CMD%"=="%%m" set "DS_ORDEN=parar"
for %%m in (status docker-status) do if /I "%CMD%"=="%%m" set "DS_ORDEN=estado"
if /I "%CMD%"=="update"        set "DS_ORDEN=actualizar"
if /I "%CMD%"=="check"         set "DS_ORDEN=comprobar"
if /I "%CMD%"=="docker-clean"  set "DS_ORDEN=limpiar"
if defined DS_ORDEN goto :docker_orden
if /I "%CMD%"=="actualizar"    goto :docker_actualizar
if /I "%CMD%"=="superadmin"    goto :superadmin
if /I "%CMD%"=="backup"        goto :docker_backup
if /I "%CMD%"=="restore"       goto :docker_restore
if /I "%CMD%"=="prueba-recuperacion" goto :docker_dr
if /I "%CMD%"=="pruebas-intrusion" goto :docker_intrusion
if /I "%CMD%"=="migrar-almacen-s3" goto :migrar_almacen_s3

echo [ERROR] Opcion desconocida: %CMD%
echo.
goto :usage

:: Modo programador (02-12-2026): la API y la web en el equipo con recarga en caliente; PostgreSQL
:: y Redis siempre en Docker (scripts\preparar_local.py infra). Son los flujos de antes del cambio.
:modo_dev
set "SUB=%~2"
set "ARG=%~3"
if "%SUB%"=="" set "SUB=start"
if /I "%SUB%"=="start"   goto :start_only
if /I "%SUB%"=="stop"    goto :stop_services
if /I "%SUB%"=="update"  goto :update_mode
if /I "%SUB%"=="backup"  goto :backup_local
if /I "%SUB%"=="restore" goto :restore_local
if /I "%SUB%"=="install" set "REQUESTED_MODE="& goto :full_install
for %%m in (demo seed) do if /I "%SUB%"=="%%m" set "REQUESTED_MODE=demo"
for %%m in (clean zero cero admin-only admin_only) do if /I "%SUB%"=="%%m" set "REQUESTED_MODE=clean"
if not "%REQUESTED_MODE%"=="" goto :full_install
echo [ERROR] Opcion de dev desconocida: %SUB%
echo.
goto :usage

:usage
echo Uso ^(todo en Docker, igual que produccion^):
echo   setup.bat install            -^> controles, construye y arranca todo; base vacia: pregunta demo/clean
echo   setup.bat demo               -^> igual, con datos demo
echo   setup.bat clean              -^> igual, con BD vacia ^(solo admin^)
echo   setup.bat start [demo^|clean] -^> arranca ^(reconstruye lo que haya cambiado^)
echo   setup.bat stop               -^> para todos los contenedores ^(conserva datos^)
echo   setup.bat status             -^> estado de los contenedores y URLs
echo   setup.bat update             -^> git pull, copia previa, imagenes nuevas, migraciones y salud
echo   setup.bat actualizar [aplicar^|vigilar^|estado] -^> aplica la version aprobada en Configuracion -^> Actualizaciones
echo   setup.bat actualizar servicio instalar^|quitar^|estado -^> "vigilar" como servicio ^(tarea al iniciar sesion^)
echo   setup.bat superadmin listar^|nombrar ^<correo^>^|retirar ^<correo^> -^> superadministradores de plataforma
echo   setup.bat check              -^> solo controles: Docker, WSL2, Compose, memoria, disco y puertos
echo   setup.bat backup             -^> copia de la base y los ficheros en backups
echo   setup.bat restore ^<carpeta^>  -^> verifica la copia, para la app y la restaura ^(pide confirmacion^)
echo   setup.bat prueba-recuperacion [^<carpeta^>] -^> restaura en un entorno limpio, mide RTO/RPO y deja el acta
echo   setup.bat pruebas-intrusion ^<url^> -^> ZAP y nuclei en Docker contra la instalacion; informe para CAPA
echo   setup.bat migrar-almacen-s3 [--simular^|--sin-borrar^|--limite N] -^> ficheros locales a S3/MinIO ^(verifica SHA-256^)
echo   setup.bat docker-clean       -^> borra los volumenes regenerables ^(conserva PostgreSQL y S3^)
echo.
echo Modo programador ^(API y web en el equipo con recarga en caliente; PostgreSQL y Redis en Docker^):
echo   setup.bat dev [install^|demo^|clean^|start [demo^|clean]^|stop^|update^|backup^|restore ^<carpeta^>]
echo.
echo   setup.bat test-postgres [args de pytest] -^> tests contra un PostgreSQL efimero en Docker
echo   setup.bat e2e [--ver] [args de pytest] -^> flujos de negocio extremo a extremo en una copia aislada (docs\uat)
echo   setup.bat cobertura [--solo backend^|frontend] [args de pytest] -^> informes en la carpeta cobertura
echo   setup.bat lint-css           -^> stylelint sobre frontend\src
echo   setup.bat release estado^|revisar^|verificar ^<v^> o release ^<v^> -^> version: revision independiente, SBOM, analisis y etiqueta firmada
echo.
echo   setup.bat help               -^> esta ayuda
echo.
echo   Alias: seed = demo; zero / cero / admin-only / admin_only = clean; docker / docker-start / docker-up = start
echo   CI/CD: set SETUP_INIT_MODE=demo^|clean ^&^& setup.bat start
echo   Puertos: set BACKEND_PORT=8010, FRONTEND_PORT=3010, CF_POSTGRES_PORT=5434 o CF_REDIS_PORT=6381 antes de setup.bat
echo   Red:     set BACKEND_HOST=0.0.0.0 abre la API a la red local ^(por defecto solo 127.0.0.1^)
echo   Tareas:  set CONTECFLOW_TAREAS=auto^|celery^|integrado ^(auto: Celery si hay Redis; si no, integrado^)
echo   Infra:   set CONTECFLOW_INFRA_DOCKER=0 modo dev con un PostgreSQL propio ^(no levanta el de Docker^)
endlocal
exit /b 1

:: Calidad a mano (24-11-2026): nunca en hooks ni CI y sin umbrales. La logica
:: vive en scripts\test_postgres.py y scripts\cobertura.py (las mismas que
:: setup.sh y make). Lo que va detras del comando se pasa tal cual (a pytest,
:: o --solo backend^|frontend a la cobertura). Ver README, "Calidad a mano".
:: `shift` no cambia %*, por eso se recogen uno a uno.
:calidad
if not exist "%SCRIPT_DIR%\.venv\Scripts\python.exe" (
    echo [ERROR] Falta el entorno virtual. Ejecuta antes: setup.bat dev install
    endlocal
    exit /b 1
)
set "CALIDAD_ARGS="
:calidad_args
shift
if "%~1"=="" goto :calidad_run
set CALIDAD_ARGS=!CALIDAD_ARGS! %1
goto :calidad_args
:calidad_run
cd /d "%SCRIPT_DIR%"
set "CALIDAD_SCRIPT=scripts\cobertura.py"
if /I "%CMD%"=="test-postgres" set "CALIDAD_SCRIPT=scripts\test_postgres.py"
if /I "%CMD%"=="e2e" set "CALIDAD_SCRIPT=scripts\e2e.py"
.venv\Scripts\python !CALIDAD_SCRIPT! !CALIDAD_ARGS!
set "CALIDAD_RC=!errorlevel!"
endlocal & exit /b %CALIDAD_RC%

:: Proceso de version (29-11-2026, docs\seguridad\ciclo_de_desarrollo_seguro.md): a mano,
:: nunca en hooks ni CI. Toda la logica esta en scripts\release.py (la misma que setup.sh y
:: make). Instala las herramientas (requirements-release.lock) si faltan.
:release
if not exist "%SCRIPT_DIR%\.venv\Scripts\python.exe" (
    echo [ERROR] Falta el entorno virtual. Ejecuta antes: setup.bat dev install
    endlocal
    exit /b 1
)
cd /d "%SCRIPT_DIR%"
.venv\Scripts\python -c "import cyclonedx_py, pip_audit" >nul 2>&1
if errorlevel 1 .venv\Scripts\python -m pip install -q --require-hashes -r requirements-release.lock
set "RELEASE_ARGS="
:release_args
shift
if "%~1"=="" goto :release_run
set RELEASE_ARGS=!RELEASE_ARGS! %1
goto :release_args
:release_run
.venv\Scripts\python scripts\release.py !RELEASE_ARGS!
set "CALIDAD_RC=!errorlevel!"
endlocal & exit /b %CALIDAD_RC%

:lint_css
cd /d "%SCRIPT_DIR%\frontend"
call npm run lint:css
set "CALIDAD_RC=!errorlevel!"
endlocal & exit /b %CALIDAD_RC%

:: Copias locales (23-11-2026). scripts\backup.sh y restore.sh solo cubrian
:: Docker; la logica comun (SQLite con la API de backup, PostgreSQL con
:: pg_dump, uploads y verificacion SHA-256) vive en scripts\copia_local.py,
:: que tambien usa setup.sh. Ver README, "Copias de seguridad".
:backup_local
if not exist "%SCRIPT_DIR%\.venv\Scripts\python.exe" (
    echo [ERROR] Falta el entorno virtual. Ejecuta antes: setup.bat dev install
    endlocal
    exit /b 1
)
cd /d "%SCRIPT_DIR%"
.venv\Scripts\python scripts\copia_local.py backup
if errorlevel 1 (
    echo [ERROR] La copia de seguridad ha fallado. Revisa el mensaje de arriba.
    endlocal
    exit /b 1
)
goto :end

:restore_local
if "%ARG%"=="" (
    echo [ERROR] Uso: setup.bat dev restore ^<carpeta de la copia en backups, o su MANIFIESTO^>
    endlocal
    exit /b 1
)
if not exist "%SCRIPT_DIR%\.venv\Scripts\python.exe" (
    echo [ERROR] Falta el entorno virtual. Ejecuta antes: setup.bat dev install
    endlocal
    exit /b 1
)
cd /d "%SCRIPT_DIR%"
:: Primero se comprueba la copia sin tocar nada; solo si es integra se para la
:: app (con la base abierta Windows no deja reemplazar el fichero SQLite).
.venv\Scripts\python scripts\copia_local.py verificar "%ARG%"
if errorlevel 1 (
    echo [ERROR] La copia no supera la verificacion de integridad: no se restaura nada.
    endlocal
    exit /b 1
)
echo [INFO] Parando la app antes de restaurar...
call :parar_procesos
.venv\Scripts\python scripts\copia_local.py restore "%ARG%"
if errorlevel 1 (
    echo [ERROR] La restauracion no se ha completado. Revisa el mensaje de arriba.
    endlocal
    exit /b 1
)
echo [OK] Restaurado. Arranca con: setup.bat dev start
goto :end

REM Orden del modo Docker (02-12-2026): scripts\docker_stack.py hace todo, igual que setup.sh.
REM parar: todos los perfiles sin -v (los datos se conservan); limpiar: solo desarrollo/pruebas.
:docker_orden
call :docker_stack_python
if errorlevel 1 goto :error
"!DS_PY!" "%SCRIPT_DIR%\scripts\docker_stack.py" !DS_ORDEN!
set "DS_RC=!errorlevel!"
endlocal & exit /b %DS_RC%

REM Actualizaciones aprobadas en Configuracion (PENDIENTE 53): scripts\actualizar.py, el mismo que setup.sh.
:docker_actualizar
set "ARG=%~2"
if "%ARG%"=="" set "ARG=aplicar"
call :docker_stack_python
if errorlevel 1 goto :error
REM PENDIENTE 160: "actualizar servicio instalar|quitar|estado" pasa tambien el tercer argumento.
"!DS_PY!" "%SCRIPT_DIR%\scripts\actualizar.py" %ARG% %3
set "DS_RC=!errorlevel!"
endlocal & exit /b %DS_RC%

REM Superadministradores desde la consola del servidor (PENDIENTE 160): scripts\superadmin.py, auditado.
REM Con el stack Docker en marcha se ejecuta dentro de la API; si no, con el venv local.
:superadmin
cd /d "%SCRIPT_DIR%"
docker ps --format "{{.Names}}" 2>nul | findstr /X /C:"contecflow-api" >nul
if not errorlevel 1 (
    docker exec -i contecflow-api python scripts/superadmin.py %2 %3
) else (
    if not exist "%SCRIPT_DIR%\.venv\Scripts\python.exe" (
        echo [ERROR] Ni el stack Docker en marcha ni el entorno virtual: setup.bat start o setup.bat dev install
        endlocal
        exit /b 1
    )
    .venv\Scripts\python scripts\superadmin.py %2 %3
)
set "DS_RC=!errorlevel!"
endlocal & exit /b %DS_RC%

REM Copias del stack Docker (02-12-2026): scripts\copia_docker.py, el mismo que setup.sh.
:docker_backup
call :docker_stack_python
if errorlevel 1 goto :error
"!DS_PY!" "%SCRIPT_DIR%\scripts\copia_docker.py" backup
set "DS_RC=!errorlevel!"
endlocal & exit /b %DS_RC%

REM Pruebas de intrusion automaticas (PENDIENTE 54): ZAP y nuclei en Docker.
:docker_intrusion
call :docker_stack_python
if errorlevel 1 goto :error
"!DS_PY!" "%SCRIPT_DIR%\scripts\pruebas_intrusion.py" %2 %3 %4 %5 %6
set "DS_RC=!errorlevel!"
endlocal & exit /b %DS_RC%

REM PENDIENTE 76 (docs/ALMACENAMIENTO.md): uploads a S3/MinIO, idempotente y reanudable; borra lo local tras verificar.
REM Con el stack arrancado corre dentro de contecflow-api (su volumen de ficheros).
:migrar_almacen_s3
call :docker_stack_python
if errorlevel 1 goto :error
"!DS_PY!" "%SCRIPT_DIR%\scripts\migrar_almacen_a_s3.py" %2 %3 %4 %5 %6
set "DS_RC=!errorlevel!"
endlocal & exit /b %DS_RC%

REM Prueba de recuperacion ante desastres (PENDIENTE 54): entorno desechable, mide RTO/RPO.
:docker_dr
call :docker_stack_python
if errorlevel 1 goto :error
"!DS_PY!" "%SCRIPT_DIR%\scripts\prueba_recuperacion.py" %2 %3 %4 %5 %6
set "DS_RC=!errorlevel!"
endlocal & exit /b %DS_RC%

:docker_restore
if "%ARG%"=="" (
    echo [ERROR] Uso: setup.bat restore ^<carpeta de la copia en backups, o su MANIFIESTO^>
    endlocal
    exit /b 1
)
call :docker_stack_python
if errorlevel 1 goto :error
"!DS_PY!" "%SCRIPT_DIR%\scripts\copia_docker.py" restore "%ARG%"
set "DS_RC=!errorlevel!"
endlocal & exit /b %DS_RC%

:: Python para scripts\docker_stack.py: el de .venv si existe; si no, el del
:: sistema (solo usa la biblioteca estandar).
:docker_stack_python
set "DS_PY="
if exist "%SCRIPT_DIR%\.venv\Scripts\python.exe" set "DS_PY=%SCRIPT_DIR%\.venv\Scripts\python.exe"
if defined DS_PY exit /b 0
for %%p in (py python3 python) do (
    if not defined DS_PY (
        where %%p >nul 2>&1
        if not errorlevel 1 (
            for /f "delims=" %%x in ('%%p -c "import sys; print(sys.executable)" 2^>nul') do if not defined DS_PY set "DS_PY=%%x"
        )
    )
)
if defined DS_PY exit /b 0
echo [ERROR] Hace falta Python 3 para el modo Docker ^(https://www.python.org/downloads/^)
exit /b 1


:full_install
call :setup_backend
if errorlevel 1 goto :error
call :setup_frontend
if errorlevel 1 goto :error
call :resolve_init_mode "%REQUESTED_MODE%"
if errorlevel 1 goto :error
call :apply_selected_data_mode
if errorlevel 1 goto :error
call :start_services
goto :end

:start_only
echo [INFO] Modo: solo arrancar
set "REQUESTED_MODE=%ARG%"
if not exist "%SCRIPT_DIR%\.venv\Scripts\python.exe" (
    call :setup_backend
    if errorlevel 1 goto :error
)
if not exist "%SCRIPT_DIR%\frontend\node_modules\vite\dist\node\cli.js" (
    call :setup_frontend
    if errorlevel 1 goto :error
)
call :preparar_base
if errorlevel 1 goto :error
:: Como `setup.sh start`: sin modo explicito (argumento o SETUP_INIT_MODE) se
:: conserva la BD. Antes preguntaba demo/clean en cada arranque y re-sembraba
:: o vaciaba la base aunque solo se quisiera arrancar.
if "%REQUESTED_MODE%%SETUP_INIT_MODE%"=="" (
    echo [INFO] Se conserva la base de datos existente
    goto :start_only_run
)
call :resolve_init_mode "%REQUESTED_MODE%"
if errorlevel 1 goto :error
call :apply_selected_data_mode
if errorlevel 1 goto :error
:start_only_run
call :start_services
goto :end

:update_mode
echo [INFO] Modo: actualizar dependencias y esquema
call :setup_backend
if errorlevel 1 goto :error
call :setup_frontend
if errorlevel 1 goto :error
echo.
echo [OK] Actualizacion completada. Ejecuta: setup.bat dev start
goto :end

:: -----------------------------------------------------------------------
:resolve_init_mode
set "INIT_MODE="
set "RAW_MODE=%~1"

if "%RAW_MODE%"=="" set "RAW_MODE=%SETUP_INIT_MODE%"

if /I "%RAW_MODE%"=="demo" set "INIT_MODE=demo"
if /I "%RAW_MODE%"=="seed" set "INIT_MODE=demo"
if /I "%RAW_MODE%"=="clean" set "INIT_MODE=clean"
if /I "%RAW_MODE%"=="zero" set "INIT_MODE=clean"
if /I "%RAW_MODE%"=="cero" set "INIT_MODE=clean"
if /I "%RAW_MODE%"=="admin-only" set "INIT_MODE=clean"
if /I "%RAW_MODE%"=="admin_only" set "INIT_MODE=clean"

if "%RAW_MODE%"=="" goto :ask_init_mode

if not "%INIT_MODE%"=="" exit /b 0

echo [ERROR] Modo de inicializacion invalido: %RAW_MODE% ^(usa demo^|clean^)
exit /b 1

:ask_init_mode
echo.
echo Inicializacion de datos
echo   1^) demo  - carga datos de demo
echo   2^) clean - base vacia salvo usuario admin
set /p MODE_CHOICE=Elige [1/2] (default 1): 
if "%MODE_CHOICE%"=="2" (
    set "INIT_MODE=clean"
) else (
    set "INIT_MODE=demo"
)
exit /b 0

:: -----------------------------------------------------------------------
:apply_selected_data_mode
if /I "%INIT_MODE%"=="clean" goto :prepare_admin_only_database
if /I "%INIT_MODE%"=="demo"  goto :prepare_demo_database
echo [ERROR] INIT_MODE no soportado: %INIT_MODE%
exit /b 1

:: -----------------------------------------------------------------------
:preparar_base
:: 01-12-2026 (cierre 3k): la misma logica que setup.sh, en scripts\preparar_local.py base:
:: SQLite con quick_check (y limpieza de -wal/-shm si falla), scripts\migrar.py (copia previa si
:: hay migraciones destructivas), scripts\comprobar_esquema.py (alembic_version puede decir head sin
:: haber ejecutado las revisiones), rol de aplicacion sin privilegios (RLS, solo PostgreSQL) y
:: estado de pgvector. Si algo falla, NO se arranca con un esquema a medias.
:: %1 = --rehacer-vacia (solo al instalar): una SQLite sin usuarios se rehace desde cero.
cd /d "%SCRIPT_DIR%"
.venv\Scripts\python scripts\preparar_local.py base %1
if errorlevel 1 exit /b 1
exit /b 0

:: -----------------------------------------------------------------------
:prepare_demo_database
echo.
echo [INFO] Inicializando base de datos con datos demo...
cd /d "%SCRIPT_DIR%"
.venv\Scripts\python -m app.db.seed
if errorlevel 1 (
        echo [ERROR] Fallo al cargar datos demo
        exit /b 1
)
echo [OK] Datos demo cargados
:: PENDIENTE 79 (13-12-2026): resumen mensual de imputaciones; si falla no para (lo rehace el worker)
.venv\Scripts\python -m app.services.resumen_de_imputaciones actualizar
if errorlevel 1 echo [AVISO] Resumen de imputaciones sin rehacer ^(lo hara el worker^)
exit /b 0

:: -----------------------------------------------------------------------
:prepare_admin_only_database
echo.
echo [INFO] Reseteando base de datos ^(solo admin^) ...
cd /d "%SCRIPT_DIR%"
.venv\Scripts\python scripts\reset_to_admin_only.py
if errorlevel 1 (
        echo [ERROR] Fallo al resetear base de datos a modo clean
        exit /b 1
)
echo [OK] Base de datos limpia con solo admin
exit /b 0

:: -----------------------------------------------------------------------
:setup_backend
echo.
echo [PASO 1/3] Configurando backend...
cd /d "%SCRIPT_DIR%"

:: Buscar Python 3.10+
set PYTHON=
for %%p in (py python3.12 python3.11 python3.10 python3 python) do (
    where %%p >nul 2>&1
    if not errorlevel 1 (
        for /f "tokens=*" %%v in ('%%p -c "import sys; v=sys.version_info; print(v.major*100+v.minor)" 2^>nul') do (
            if %%v GEQ 310 (
                if "!PYTHON!"=="" set PYTHON=%%p
            )
        )
    )
)

if "!PYTHON!"=="" (
    echo [WARN] Python 3.10+ no encontrado. Descargando Python 3.12...
    set PY_URL=https://www.python.org/ftp/python/3.12.7/python-3.12.7-amd64.exe
    set PY_INSTALLER=%TEMP%\python312.exe
    curl -L -o "!PY_INSTALLER!" "!PY_URL!"
    if errorlevel 1 (
        echo [ERROR] No se pudo descargar Python. Instalalo manualmente desde https://python.org
        exit /b 1
    )
    "!PY_INSTALLER!" /quiet InstallAllUsers=0 PrependPath=1 Include_test=0
    if errorlevel 1 (
        echo [ERROR] No se pudo instalar Python automaticamente.
        echo [ERROR] Instalalo manualmente desde https://www.python.org/downloads/ y reinicia el terminal.
        del "!PY_INSTALLER!" >nul 2>&1
        exit /b 1
    )
    del "!PY_INSTALLER!" >nul 2>&1
    set PYTHON=python

    where !PYTHON! >nul 2>&1
    if errorlevel 1 (
        echo [ERROR] Python se instalo, pero no esta en PATH en esta sesion.
        echo [ERROR] Cierra y abre el terminal, o instala manualmente desde https://www.python.org/downloads/
        exit /b 1
    )

    for /f "tokens=*" %%v in ('!PYTHON! -c "import sys; v=sys.version_info; print(v.major*100+v.minor)" 2^>nul') do set PY_VER_NUM=%%v
    if not defined PY_VER_NUM (
        echo [ERROR] No se pudo verificar la version de Python tras la instalacion.
        exit /b 1
    )
    if !PY_VER_NUM! LSS 310 (
        echo [ERROR] Python detectado no cumple version minima 3.10+.
        echo [ERROR] Instala manualmente una version compatible desde https://www.python.org/downloads/
        exit /b 1
    )
)

echo [INFO] Python encontrado: !PYTHON!
!PYTHON! --version

:: Crear entorno virtual
if not exist ".venv" (
    echo [INFO] Creando entorno virtual...
    !PYTHON! -m venv .venv
    if errorlevel 1 (
        echo [ERROR] No se pudo crear el entorno virtual
        exit /b 1
    )
)

set "REQ_HASH_FILE=.venv\.req_hash"
set "REQ_HASH="
for /f "delims=" %%H in ('powershell -NoProfile -Command "if(Test-Path 'requirements.lock'){ (Get-FileHash -Algorithm SHA256 -Path 'requirements.lock').Hash.ToLower() }"') do set "REQ_HASH=%%H"

set "NEED_PIP_INSTALL=1"
if exist "!REQ_HASH_FILE!" (
    set /p STORED_REQ_HASH=<"!REQ_HASH_FILE!"
    if /I "!STORED_REQ_HASH!"=="!REQ_HASH!" set "NEED_PIP_INSTALL=0"
)

if "!NEED_PIP_INSTALL!"=="1" (
    echo [INFO] Instalando dependencias Python...
    .venv\Scripts\python -m ensurepip --upgrade >nul 2>&1
    .venv\Scripts\python -m pip install --quiet --upgrade pip || (
        echo [WARN] No se pudo actualizar pip directamente. Reinstalando pip desde ensurepip...
        .venv\Scripts\python -m ensurepip --default-pip >nul 2>&1 || (
            echo [ERROR] No se pudo instalar pip. Abortando.
            exit /b 1
        )
        .venv\Scripts\python -m pip install --quiet --upgrade pip || (
            echo [ERROR] No se pudo actualizar pip tras ensurepip.
            exit /b 1
        )
    )
    :: PENDIENTE 9: lockfile con hashes (scriptsloquear_dependencias.py), igual que la imagen Docker.
    .venv\Scripts\python -m pip install --quiet --require-hashes -r requirements.lock
    if errorlevel 1 (
        echo [ERROR] Fallo al instalar dependencias
        exit /b 1
    )
    >"!REQ_HASH_FILE!" echo !REQ_HASH!
) else (
    echo [INFO] Dependencias Python sin cambios, omitiendo pip install
)

:: Solo Windows: Python usa su propia lista de CAs (certifi), no la de Windows.
:: Detras de un proxy corporativo con inspeccion TLS, las llamadas HTTPS (p.ej.
:: proveedores de IA) fallaban con CERTIFICATE_VERIFY_FAILED. pip-system-certs
:: hace que Python confie en el almacen de certificados de Windows.
.venv\Scripts\python -m pip show pip-system-certs >nul 2>&1
if errorlevel 1 (
    echo [INFO] Instalando pip-system-certs ^(certificados de Windows para Python^)...
    .venv\Scripts\python -m pip install --quiet pip-system-certs || echo [WARN] No se pudo instalar pip-system-certs ^(no es bloqueante^)
)

if exist "requirements-ml.txt" (
    set "REQ_ML_HASH_FILE=.venv\.req_ml_hash"
    set "REQ_ML_HASH="
    for /f "delims=" %%H in ('powershell -NoProfile -Command "if(Test-Path 'requirements-ml.lock'){ (Get-FileHash -Algorithm SHA256 -Path 'requirements-ml.lock').Hash.ToLower() }"') do set "REQ_ML_HASH=%%H"

    set "NEED_ML_INSTALL=1"
    if exist "!REQ_ML_HASH_FILE!" (
        set /p STORED_REQ_ML_HASH=<"!REQ_ML_HASH_FILE!"
        if /I "!STORED_REQ_ML_HASH!"=="!REQ_ML_HASH!" set "NEED_ML_INSTALL=0"
    )

    if "!NEED_ML_INSTALL!"=="1" (
        echo [INFO] Instalando dependencias ML ^(requirements-ml.lock^)...
        .venv\Scripts\python -m pip install --quiet --require-hashes -r requirements-ml.lock
        if errorlevel 1 (
            echo [ERROR] Fallo al instalar dependencias ML
            exit /b 1
        )
        >"!REQ_ML_HASH_FILE!" echo !REQ_ML_HASH!
    ) else (
        echo [INFO] Dependencias ML sin cambios, omitiendo pip install
    )
)

:: Dependencias opcionales: CMDB auto-discovery (boto3=AWS, kubernetes=K8s)
:: Se instalan solo si requirements-discovery.txt existe o si hay vars AWS/K8s en .env
if exist "requirements-discovery.txt" (
    echo [INFO] Instalando dependencias opcionales de CMDB discovery...
    .venv\Scripts\python -m pip install --quiet -r requirements-discovery.txt
    if errorlevel 1 (
        echo [WARN] Algunas dependencias opcionales de discovery no se pudieron instalar ^(no es bloqueante^)
    )
) else (
    :: Comprobar si AWS está configurado en .env
    findstr /R /C:"^AWS_ACCESS_KEY_ID=." .env >nul 2>&1
    if not errorlevel 1 (
        echo [INFO] AWS configurado - instalando boto3...
        .venv\Scripts\python -m pip install --quiet boto3 || echo [WARN] No se pudo instalar boto3
    )
    :: Comprobar si Kubernetes está configurado en .env
    findstr /R /C:"^KUBECONFIG=." .env >nul 2>&1
    if not errorlevel 1 (
        echo [INFO] Kubernetes configurado - instalando kubernetes client...
        .venv\Scripts\python -m pip install --quiet kubernetes || echo [WARN] No se pudo instalar kubernetes client
    )
    findstr /R /C:"^K8S_IN_CLUSTER=true" .env >nul 2>&1
    if not errorlevel 1 (
        echo [INFO] K8s in-cluster configurado - instalando kubernetes client...
        .venv\Scripts\python -m pip install --quiet kubernetes || echo [WARN] No se pudo instalar kubernetes client
    )
)

:: .env, infraestructura y base: la misma logica que setup.sh, en scripts\preparar_local.py
:: (01-12-2026, cierre 3k). `env` crea el .env desde .env.example si falta y rellena solo lo que
:: falta o es un marcador (secretos y contrasenas aleatorios, ENVIRONMENT, clave de recibos,
:: origen de la web); si ENVIRONMENT no es valido, para. `infra` levanta PostgreSQL y Redis en
:: Docker si hay Docker y la base es nueva o ya es la de Docker (una SQLite con datos se conserva;
:: CONTECFLOW_INFRA_DOCKER=0 lo omite). `base` migra y comprueba el esquema.
.venv\Scripts\python scripts\preparar_local.py env
if errorlevel 1 exit /b 1
.venv\Scripts\python scripts\preparar_local.py infra
if errorlevel 1 exit /b 1
call :preparar_base --rehacer-vacia
if errorlevel 1 exit /b 1

call :sync_demo_passwords

exit /b 0

:: -----------------------------------------------------------------------
:setup_frontend
echo.
echo [PASO 2/3] Configurando frontend...
cd /d "%SCRIPT_DIR%"

where node >nul 2>&1
if errorlevel 1 (
    echo [WARN] Node.js no encontrado. Descargando Node.js LTS...
    set NODE_URL=https://nodejs.org/dist/v20.11.0/node-v20.11.0-x64.msi
    set NODE_INSTALLER=%TEMP%\nodejs.msi
    curl -L -o "!NODE_INSTALLER!" "!NODE_URL!"
    if errorlevel 1 (
        echo [ERROR] No se pudo descargar Node.js. Instalalo desde https://nodejs.org
        exit /b 1
    )
    msiexec /i "!NODE_INSTALLER!" /quiet /norestart
    if errorlevel 1 (
        echo [ERROR] No se pudo instalar Node.js automaticamente.
        echo [ERROR] Instalalo manualmente desde https://nodejs.org/ y reinicia el terminal.
        del "!NODE_INSTALLER!" >nul 2>&1
        exit /b 1
    )
    del "!NODE_INSTALLER!" >nul 2>&1
    where node >nul 2>&1
    if errorlevel 1 (
        echo [ERROR] Node.js se instalo, pero no esta en PATH en esta sesion.
        echo [ERROR] Cierra y abre el terminal, o instala manualmente desde https://nodejs.org/
        exit /b 1
    )
    where npm >nul 2>&1
    if errorlevel 1 (
        echo [ERROR] npm no esta disponible tras la instalacion de Node.js.
        echo [ERROR] Reinstala Node.js desde https://nodejs.org/ y reinicia el terminal.
        exit /b 1
    )
    echo [INFO] Node.js instalado y validado.
)

for /f "tokens=*" %%v in ('node --version 2^>nul') do echo [INFO] Node.js %%v
for /f "tokens=*" %%v in ('npm --version 2^>nul') do echo [INFO] npm %%v

set "NODE_MAJOR="
for /f "delims=" %%V in ('powershell -NoProfile -Command "$v=(node --version 2^>$null); if($v){ [int](($v.TrimStart(\"v\").Split(\".\"))[0]) }"') do set "NODE_MAJOR=%%V"
if defined NODE_MAJOR if !NODE_MAJOR! LSS 18 (
    echo [WARN] Node.js !NODE_MAJOR! detectado. Se recomienda v18+.
)

cd /d "%SCRIPT_DIR%\frontend"
set "PKG_HASH_FILE=node_modules\.pkg_hash"
set "PKG_HASH="
for /f "delims=" %%H in ('powershell -NoProfile -Command "if(Test-Path 'package.json'){ (Get-FileHash -Algorithm SHA256 -Path 'package.json').Hash.ToLower() }"') do set "PKG_HASH=%%H"

set "NEED_NPM_INSTALL=0"
if not exist "node_modules" set "NEED_NPM_INSTALL=1"
if not exist "!PKG_HASH_FILE!" set "NEED_NPM_INSTALL=1"
if exist "!PKG_HASH_FILE!" (
    set /p STORED_PKG_HASH=<"!PKG_HASH_FILE!"
    if /I not "!STORED_PKG_HASH!"=="!PKG_HASH!" set "NEED_NPM_INSTALL=1"
)
if not exist "node_modules\vite\dist\node\cli.js" (
    echo [WARN] Vite no encontrado en node_modules. Ejecutando npm install...
    set "NEED_NPM_INSTALL=1"
)

if "!NEED_NPM_INSTALL!"=="1" (
    echo [INFO] Instalando dependencias npm ^(puede tardar unos minutos^)...
    npm install --no-fund --no-audit --prefer-offline --legacy-peer-deps
    if errorlevel 1 (
        echo [ERROR] Fallo npm install
        exit /b 1
    )
    >"!PKG_HASH_FILE!" echo !PKG_HASH!
) else (
    echo [INFO] Dependencias npm sin cambios, omitiendo npm install
)

cd /d "%SCRIPT_DIR%"
exit /b 0

:: -----------------------------------------------------------------------
:start_services
echo.
echo [PASO 3/3] Arrancando servicios...
cd /d "%SCRIPT_DIR%"

if not exist ".venv\Scripts\python.exe" (
    echo [WARN] Entorno virtual no encontrado. Inicializando backend automaticamente...
    call :setup_backend
    if errorlevel 1 exit /b 1
)

if not exist "%SCRIPT_DIR%\frontend\node_modules\vite\dist\node\cli.js" (
    echo [WARN] Frontend no preparado. Inicializando frontend automaticamente...
    call :setup_frontend
    if errorlevel 1 exit /b 1
)

:: Always sync demo passwords before starting -- ensures hash matches .env even on 'start only'
call :sync_demo_passwords

:: Tareas en segundo plano (23-11-2026). Antes se lanzaban SIEMPRE worker y beat
:: de Celery y la API sin planificador, pero este script no escribia REDIS_URL:
:: sin Redis los dos morian y no corria ninguna tarea programada. Ahora
:: scripts\modo_tareas.py busca un Redis que responda (REDIS_URL del .env, 6379
:: local o el de Docker en CF_REDIS_PORT) y escribe REDIS_URL si faltaba:
::   celery    = API con ENABLE_APSCHEDULER=0, mas worker y beat de Celery
::   integrado = API con el planificador integrado (APScheduler, que replica
::               todo el calendario de beat); no se lanzan procesos que fallarian
set "TAREAS_MODO="
set "TAREAS_DETALLE="
for /f "tokens=1,*" %%A in ('.venv\Scripts\python scripts\modo_tareas.py') do (
    set "TAREAS_MODO=%%A"
    set "TAREAS_DETALLE=%%B"
)
if /I "!TAREAS_MODO!"=="celery" goto :tareas_con_celery
set "TAREAS_MODO=integrado"
set "RUN_APSCHEDULER=1"
set "RUN_CELERY_BEAT=0"
echo.
echo [WARN] ==========================================================
echo [WARN] Sin Redis: !TAREAS_DETALLE!. Se arranca SIN Celery.
echo [WARN] Las tareas programadas ^(SLA, buzon, avisos...^) las ejecuta el
echo [WARN] planificador integrado de la API ^(APScheduler^). No se lanzan
echo [WARN] worker ni beat. Lo que se encola al momento ^(.delay^) no corre.
echo [WARN] Para usar Celery: arranca Redis ^(6379, o el de Docker en 6381^)
echo [WARN] y vuelve a ejecutar setup.bat dev start.
echo [WARN] ==========================================================
echo.
goto :tareas_decididas
:tareas_con_celery
set "RUN_APSCHEDULER=0"
set "RUN_CELERY_BEAT=1"
echo [OK] Tareas en segundo plano: Celery con Redis !TAREAS_DETALLE!
:tareas_decididas

:: Liberar puertos y procesos de un arranque anterior
taskkill /FI "WINDOWTITLE eq Contecflow Worker*" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq Contecflow Beat*" /F >nul 2>&1
call :kill_port %BACKEND_PORT%
call :kill_port %FRONTEND_PORT%
call :wait_port_free %BACKEND_PORT% 15
if errorlevel 1 (
    echo [ERROR] El puerto %BACKEND_PORT% sigue ocupado antes de arrancar el backend.
    exit /b 1
)
call :wait_port_free %FRONTEND_PORT% 15
if errorlevel 1 (
    echo [ERROR] El puerto %FRONTEND_PORT% sigue ocupado antes de arrancar el frontend.
    exit /b 1
)

:: Arrancar backend
echo [INFO] Arrancando backend en puerto %BACKEND_PORT%...
set "BACKEND_RUNNER=%TEMP%\contecflow-backend-runner.cmd"
REM Auditoria 22-11-2026 (01 B2): solo en este equipo (127.0.0.1); para abrirlo a la
REM red local, "set BACKEND_HOST=0.0.0.0" antes de setup.bat start. Docker no pasa por aqui.
if not defined BACKEND_HOST set "BACKEND_HOST=127.0.0.1"
(
    echo @echo off
    echo cd /d "%SCRIPT_DIR%"
    echo set ENABLE_APSCHEDULER=!RUN_APSCHEDULER!
    echo set ENABLE_CELERY_BEAT=!RUN_CELERY_BEAT!
    echo .venv\Scripts\python -m uvicorn app.main:app --host %BACKEND_HOST% --port %BACKEND_PORT% --log-level info 1^>"%TEMP%\contecflow-backend.log" 2^>"%TEMP%\contecflow-backend.err.log"
) > "%BACKEND_RUNNER%"
REM (call ) deja errorlevel a 0: si no, el "if errorlevel 1" de abajo hereda el de
REM cualquier orden anterior y da un falso "No se pudo lanzar" (22-11-2026).
(call )
start "Contecflow Backend" /min "%COMSPEC%" /c call "%BACKEND_RUNNER%"
if errorlevel 1 (
    echo [ERROR] No se pudo lanzar el backend.
    exit /b 1
)
REM Worker y beat solo con Redis (ver modo de tareas arriba). En Windows Celery
REM necesita el pool "solo".
if /I not "!TAREAS_MODO!"=="celery" goto :sin_worker_ni_beat
set "WORKER_RUNNER=%TEMP%\contecflow-worker-runner.cmd"
(
    echo @echo off
    echo cd /d "%SCRIPT_DIR%"
    echo .venv\Scripts\python -m celery -A app.worker.celery_app worker --loglevel=info --pool=solo -Q celery,documentos,pesadas 1^>"%TEMP%\contecflow-worker.log" 2^>^&1
) > "%WORKER_RUNNER%"
start "Contecflow Worker" /min "%COMSPEC%" /c call "%WORKER_RUNNER%"
set "BEAT_RUNNER=%TEMP%\contecflow-beat-runner.cmd"
(
    echo @echo off
    echo cd /d "%SCRIPT_DIR%"
    echo .venv\Scripts\python -m celery -A app.worker.celery_app beat --loglevel=info --schedule "%TEMP%\contecflow-celerybeat-schedule" 1^>"%TEMP%\contecflow-beat.log" 2^>^&1
) > "%BEAT_RUNNER%"
start "Contecflow Beat" /min "%COMSPEC%" /c call "%BEAT_RUNNER%"
:sin_worker_ni_beat

:: Esperar a que el backend responda (máx. 600 s backend / 300 s frontend: con la máquina cargada tarda varios minutos)
echo [INFO] Esperando backend
set BACKEND_ATTEMPTS=0
:wait_backend
set /a BACKEND_ATTEMPTS+=1
if %BACKEND_ATTEMPTS% GTR 600 (
    echo [ERROR] El backend no respondio en 600 segundos.
    echo [ERROR] Revisa los logs: %TEMP%\contecflow-backend.log y %TEMP%\contecflow-backend.err.log
    exit /b 1
)
curl --silent --fail --connect-timeout 1 --max-time 1 "http://127.0.0.1:%BACKEND_PORT%/health" >nul 2>&1
if NOT "%ERRORLEVEL%"=="0" (
    ping -n 2 127.0.0.1 >nul
    goto :wait_backend
)
echo [INFO] Backend listo

if not exist "frontend\node_modules" mkdir "frontend\node_modules" >nul 2>&1

set "VITE_HASH="
for /f "delims=" %%H in ('powershell -NoProfile -Command "$files=Get-ChildItem -Path 'frontend/src' -Recurse -File -Include '*.ts','*.tsx','*.js','*.jsx' -ErrorAction SilentlyContinue | Sort-Object FullName; if(-not $files){ 'nohash'; exit 0 }; $joined=($files | ForEach-Object { $h=(Get-FileHash -Algorithm SHA256 -Path $_.FullName).Hash.ToLower(); $_.FullName + '|' + $h }) -join [char]10; $bytes=[Text.Encoding]::UTF8.GetBytes($joined); $sha=[Security.Cryptography.SHA256]::Create(); (($sha.ComputeHash($bytes) | ForEach-Object { $_.ToString('x2') }) -join '')"') do set "VITE_HASH=%%H"
set "VITE_HASH_FILE=frontend\node_modules\.vite_src_hash"
set "REFRESH_VITE_CACHE=0"
if not exist "!VITE_HASH_FILE!" set "REFRESH_VITE_CACHE=1"
if exist "!VITE_HASH_FILE!" (
    set /p STORED_VITE_HASH=<"!VITE_HASH_FILE!"
    if /I not "!STORED_VITE_HASH!"=="!VITE_HASH!" set "REFRESH_VITE_CACHE=1"
)
if "!REFRESH_VITE_CACHE!"=="1" (
    if exist "frontend\node_modules\.vite" rmdir /s /q "frontend\node_modules\.vite" >nul 2>&1
    >"!VITE_HASH_FILE!" echo !VITE_HASH!
)

if exist "frontend\node_modules\@babel\parser\lib\index.js" (
    set "JSX_HASH="
    for /f "delims=" %%H in ('powershell -NoProfile -Command "$files=Get-ChildItem -Path 'frontend/src' -Recurse -Filter '*.jsx' -File -ErrorAction SilentlyContinue | Sort-Object FullName; if(-not $files){ 'nohash'; exit 0 }; $joined=($files | ForEach-Object { $h=(Get-FileHash -Algorithm SHA256 -Path $_.FullName).Hash.ToLower(); $_.FullName + '|' + $h }) -join [char]10; $bytes=[Text.Encoding]::UTF8.GetBytes($joined); $sha=[Security.Cryptography.SHA256]::Create(); (($sha.ComputeHash($bytes) | ForEach-Object { $_.ToString('x2') }) -join '')"') do set "JSX_HASH=%%H"
    set "JSX_HASH_FILE=frontend\node_modules\.jsx_hash"
    set "RUN_JSX_VALIDATE=0"
    if not exist "!JSX_HASH_FILE!" set "RUN_JSX_VALIDATE=1"
    if exist "!JSX_HASH_FILE!" (
        set /p STORED_JSX_HASH=<"!JSX_HASH_FILE!"
        if /I not "!STORED_JSX_HASH!"=="!JSX_HASH!" set "RUN_JSX_VALIDATE=1"
    )

    if "!RUN_JSX_VALIDATE!"=="1" (
        if exist "frontend\validate.cjs" (
            echo [INFO] Validando JSX con Babel...
            node frontend\validate.cjs
            if errorlevel 1 (
                echo [ERROR] Errores en JSX detectados. Corrige los archivos marcados.
                exit /b 1
            )
            >"!JSX_HASH_FILE!" echo !JSX_HASH!
            echo [INFO] JSX validado correctamente
        ) else (
            echo [WARN] frontend\validate.cjs no encontrado - omitiendo validacion JSX
        )
    ) else (
        echo [INFO] JSX sin cambios, omitiendo validacion Babel
    )
)

:: Arrancar frontend
echo [INFO] Arrancando frontend en puerto %FRONTEND_PORT%...
set "FRONTEND_RUNNER=%TEMP%\contecflow-frontend-runner.cmd"
(
    echo @echo off
    echo cd /d "%SCRIPT_DIR%\frontend"
    echo set API_URL=http://localhost:%BACKEND_PORT%
    echo npm run dev -- --port %FRONTEND_PORT% --strictPort 1^>"%TEMP%\contecflow-frontend.log" 2^>"%TEMP%\contecflow-frontend.err.log"
) > "%FRONTEND_RUNNER%"
(call )
start "Contecflow Frontend" /min "%COMSPEC%" /c call "%FRONTEND_RUNNER%"
if errorlevel 1 (
    echo [ERROR] No se pudo lanzar el frontend.
    exit /b 1
)

:: Esperar frontend (máx. 600 s backend / 300 s frontend: con la máquina cargada tarda varios minutos)
echo [INFO] Esperando frontend
set FRONTEND_ATTEMPTS=0
:wait_frontend
set /a FRONTEND_ATTEMPTS+=1
if %FRONTEND_ATTEMPTS% GTR 300 (
    echo [ERROR] El frontend no respondio en 300 segundos.
    echo [ERROR] Revisa los logs: %TEMP%\contecflow-frontend.log y %TEMP%\contecflow-frontend.err.log
    exit /b 1
)
curl --silent --fail --connect-timeout 1 --max-time 1 "http://localhost:%FRONTEND_PORT%" >nul 2>&1
if NOT "%ERRORLEVEL%"=="0" (
    ping -n 2 127.0.0.1 >nul
    goto :wait_frontend
)
echo [INFO] Frontend listo

echo.
echo ============================================
echo   Contecflow listo [OK]
echo ============================================
echo.
echo   App:      http://localhost:%FRONTEND_PORT%
echo   API:      http://localhost:%BACKEND_PORT%/api/v1/docs
echo   Logs:     %TEMP%\contecflow-backend.log
if /I "!TAREAS_MODO!"=="celery" (
    echo   Tareas:   Celery ^(%TEMP%\contecflow-worker.log y contecflow-beat.log^)
) else (
    echo   Tareas:   planificador integrado de la API ^(sin Redis ni Celery^)
)
echo.
:: 23-11-2026: el banner decia DEFAULT_USER_PASSWORD tambien para admin, cuya
:: contrasena es SUPERADMIN_PASSWORD, y perdia los "!" por la expansion
:: retardada. Lo imprime Python directamente: cada usuario con la suya, solo
:: los que existen y sin contrasenas fuera de development/test.
.venv\Scripts\python scripts\credenciales_iniciales.py
echo.
echo   Para parar:  setup.bat dev stop
echo.

ping -n 3 127.0.0.1 >nul
start "" "http://localhost:%FRONTEND_PORT%"

echo Presiona cualquier tecla para cerrar esta ventana...
echo ^(Los servicios continuan en segundo plano^)
pause >nul
goto :end

:: -----------------------------------------------------------------------
:stop_services
echo [INFO] Parando Contecflow...
call :parar_procesos
echo [OK] Servicios parados.
if exist "%SCRIPT_DIR%\.venv\Scripts\python.exe" "%SCRIPT_DIR%\.venv\Scripts\python.exe" "%SCRIPT_DIR%\scripts\preparar_local.py" aviso-docker
goto :end

:parar_procesos
taskkill /FI "WINDOWTITLE eq Contecflow Backend*" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq Contecflow Frontend*" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq Contecflow Worker*" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq Contecflow Beat*" /F >nul 2>&1
call :kill_port %BACKEND_PORT%
call :kill_port %FRONTEND_PORT%
call :wait_port_free %BACKEND_PORT% 15 >nul 2>&1
call :wait_port_free %FRONTEND_PORT% 15 >nul 2>&1
exit /b 0

:: -----------------------------------------------------------------------
:kill_port
setlocal EnableDelayedExpansion
set "TARGET_PORT=%~1"
if "%TARGET_PORT%"=="" (
    endlocal & exit /b 0
)

for /f "tokens=5" %%P in ('netstat -ano 2^>nul ^| findstr ":%TARGET_PORT% " ^| findstr "LISTENING"') do (
    taskkill /F /T /PID %%P >nul 2>&1
)

endlocal & exit /b 0

:: -----------------------------------------------------------------------
:wait_port_free
setlocal EnableDelayedExpansion
set "TARGET_PORT=%~1"
set "MAX_WAIT=%~2"
if not defined MAX_WAIT set "MAX_WAIT=15"
set /a WAIT_COUNT=0

:wait_port_free_loop
set /a WAIT_COUNT+=1
set "PORT_STATE=FREE"
for /f "tokens=5" %%P in ('netstat -ano 2^>nul ^| findstr ":%TARGET_PORT% " ^| findstr "LISTENING"') do (
    set "PORT_STATE=BUSY"
)
if /I "!PORT_STATE!"=="FREE" (
    endlocal & exit /b 0
)
if !WAIT_COUNT! GEQ %MAX_WAIT% (
    endlocal & exit /b 1
)
ping -n 2 127.0.0.1 >nul
goto :wait_port_free_loop

:: -----------------------------------------------------------------------
:sync_demo_passwords
setlocal EnableDelayedExpansion
:: 23-11-2026: toda la logica en scripts\sincronizar_contrasenas_demo.py:
:: - puerta de entorno (auditoria 2026-08, P0-4): solo development/test y alias;
:: - admin (superadmin) con SUPERADMIN_PASSWORD y el resto con
::   DEFAULT_USER_PASSWORD, igual que la semilla (antes admin recibia aqui
::   DEFAULT_USER_PASSWORD y en la semilla SUPERADMIN_PASSWORD);
:: - las contrasenas se leen del .env en Python: por la consola, con la
::   expansion retardada, se perdian los "!";
:: - centinela con el SHA-256 de las dos (nunca en claro).
set "SYNC_OUT="
for /f "delims=" %%R in ('.venv\Scripts\python scripts\sincronizar_contrasenas_demo.py --centinela .venv\.pwd_hash 2^>nul') do set "SYNC_OUT=%%R"
if /I "!SYNC_OUT:~0,3!"=="ok:" (
    echo [INFO] Contrasenas demo alineadas con .env ^(!SYNC_OUT:~3! usuarios^)
) else if /I "!SYNC_OUT!"=="sin-cambios" (
    echo [INFO] Contrasenas demo sin cambios, omitiendo rehash
) else if /I "!SYNC_OUT:~0,8!"=="omitido:" (
    echo [WARN] Sincronizacion de contrasenas demo omitida: !SYNC_OUT:~8!
) else (
    echo [WARN] No se pudieron sincronizar las contrasenas demo: !SYNC_OUT!
)
endlocal
exit /b 0

:: -----------------------------------------------------------------------
:error
echo.
echo [ERROR] La instalacion ha fallado.
echo Comprueba los mensajes anteriores para ver el problema.
echo.
pause
exit /b 1

:end
endlocal
