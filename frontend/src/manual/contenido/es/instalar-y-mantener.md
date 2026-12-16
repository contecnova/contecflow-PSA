---
titulo: Instalar y mantener la plataforma
resumen: Poner en marcha la aplicación en un servidor, actualizarla, hacer copias y recuperarla. Página técnica.
---
## Antes de empezar

Esta es la única página técnica del manual. Es para quien lleva el servidor. Todo se hace con un solo programa, que viene en la carpeta de la aplicación:

| Sistema | Cómo se llama a cada orden |
|---|---|
| Windows, consola clásica | `setup.bat orden` |
| Windows, PowerShell | `.\setup.bat orden` |
| Linux, macOS o Git Bash | `./setup.sh orden` |

Los ejemplos usan `setup.bat`. Las órdenes son las mismas en todos.

Necesitas:

- Docker con Compose versión 2. Si falta, el programa intenta instalarlo. En Windows, Docker Desktop necesita además WSL2.
- Memoria para Docker: 4 GB como mínimo; con menos de 6 GB irá justo.
- Disco libre: 10 GB como mínimo; 20 GB recomendados.
- Git, si quieres que las actualizaciones traigan el código solas.
- Conexión a internet la primera vez.

## Instalar por primera vez

1. Abre una consola en la carpeta de la aplicación.
2. Comprueba el equipo con `setup.bat check`. Si falta algo, dice qué y cómo arreglarlo.
3. Ejecuta `setup.bat install`.
4. Elige los datos: 1 para una empresa de ejemplo, 2 para empezar vacía, solo con el usuario `admin`.
5. Espera. La primera vez tarda varios minutos, porque prepara todas las piezas.

Al terminar, la consola enseña las direcciones y los usuarios.

| Qué | Dirección en el propio equipo |
|---|---|
| La aplicación | `http://localhost:8080` |
| El portal de clientes | `http://localhost:8080/portal` |

### Entrar la primera vez

1. Abre la aplicación y escribe el usuario `admin`.
2. Usa la contraseña que enseña la consola. También está en el fichero `.env`, en `SUPERADMIN_PASSWORD`.
3. Sigue con [Configurar la empresa](manual:admin-empresa).

Con los datos de ejemplo puedes entrar también como Luis Vega o Ana Torres: su contraseña es la de `DEFAULT_USER_PASSWORD`.

> [!ojo] El fichero `.env` guarda todas las contraseñas y claves. No lo mandes por correo ni lo subas a ningún sitio. Guarda una copia protegida, aparte de las demás: sin él no se pueden leer las credenciales guardadas en la base.

### Ponerla en producción

La instalación de tu equipo sirve para probar. Para que la use tu empresa, en el `.env` hay que poner el entorno `production`, las direcciones públicas con `https`, un servidor de correo y secretos propios. Si falta alguno o es débil, la aplicación no arranca y dice cuál. La guía completa es `docs/DESPLIEGUE.md`.

## Las órdenes de cada día

| Orden | Qué hace |
|---|---|
| `start` | Arranca. Conserva los datos |
| `stop` | Para todo. Conserva los datos |
| `status` | Dice qué está en marcha y las direcciones |
| `check` | Revisa Docker, memoria, disco y puertos |
| `backup` | Hace una copia |
| `restore` | Recupera una copia |
| `update` | Pone la versión nueva |
| `actualizar` | Aplica la versión aprobada desde la aplicación |
| `prueba-recuperacion` | Ensaya una recuperación sin tocar tus datos |
| `demo` | Rehace la base desde cero con datos de ejemplo |
| `clean` | Borra todos los datos salvo `admin` |
| `docker-clean` | Borra lo que se puede regenerar; conserva la base y los ficheros |
| `help` | Enseña la ayuda |

> [!ojo] `demo` y `clean` quitan los datos que haya. No los uses en una instalación con trabajo real.

## Hacer copias

1. Ejecuta `setup.bat backup`.
2. Busca la carpeta nueva en `backups`, con la fecha en el nombre. Lleva la base, los ficheros y una hoja para comprobar que está entera.
3. Llévala a otro equipo o disco. No va cifrada y tiene datos personales: guárdala donde solo entre quien deba.

No hay copias automáticas. Programa la orden para cada noche con el programador de tareas del servidor. Se conservan las 14 últimas.

## Recuperar una copia

1. Avisa a la gente: se perderá lo hecho después de esa copia.
2. Ejecuta `setup.bat restore backups\contecflow-docker-FECHA`, con el nombre real de la carpeta.
3. El programa comprueba la copia. Si está dañada, no sigue.
4. Escribe `RESTAURAR` cuando lo pida.

Antes guarda otra copia de lo que hay ahora, por si te equivocas. Al acabar, arranca solo. Entra y abre un documento para confirmar que está todo.

### Ensayarlo sin riesgo

Una copia que nunca se ha probado no es segura. Al menos una vez al año, ejecuta `setup.bat prueba-recuperacion`. Recupera la última en un sitio aparte, mide cuánto tarda y deja un acta en `backups/actas-dr`. Adjúntala en [Certificaciones](manual:certificaciones).

## Actualizar

### Desde la consola

1. Avisa: la aplicación se para un rato.
2. Ejecuta `setup.bat update`.

Trae el código nuevo, hace una copia, actualiza la base y comprueba que responde. Si la copia falla, no actualiza. Después, mira en `.env.example` si hay ajustes nuevos.

### Desde la aplicación

Dos personas proponen y aprueban la versión, como explica [Llevar varias empresas](manual:plataforma-empresas). Después, en el servidor:

1. Ejecuta `setup.bat actualizar estado` para ver la orden pendiente.
2. Ejecuta `setup.bat actualizar`.

Si algo falla, vuelve sola a la versión anterior. Con `setup.bat actualizar vigilar` el servidor se queda esperando y aplica cada versión en cuanto se aprueba.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| Docker no está disponible | Abre Docker Desktop, espera a que arranque y repite. `check` dice qué falta |
| WSL2 no está disponible | En una consola de administrador, ejecuta `wsl --install`, reinicia y repite |
| Docker tiene poca memoria | Súbela en los ajustes de Docker Desktop, apartado Resources |
| El puerto lo usa otro programa | Cierra ese programa o cambia el puerto en el `.env`, donde dice el mensaje |
| Hay cambios locales sin confirmar | `update` no ha traído código nuevo. Guarda o descarta esos cambios y repite |
| No salen correos | Falta el servidor de correo: ponlo en [Conectar otras herramientas](manual:admin-integraciones) |
| Al entrar dice que el origen no está permitido | Añade la dirección de la aplicación a `ALLOWED_ORIGINS` en el `.env` |
| No puedes entrar con `admin` | Usa la contraseña de `SUPERADMIN_PASSWORD` del `.env`, no la de los usuarios de ejemplo |
