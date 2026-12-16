---
titulo: Installing and maintaining the platform
resumen: Start the application on a server, update it, make backups and recover it. Technical page.
---
## Before you start

This is the only technical page in the manual. It is for whoever runs the server. Everything is done with a single program, which comes in the application folder:

| System | How each command is called |
|---|---|
| Windows, classic console | `setup.bat command` |
| Windows, PowerShell | `.\setup.bat command` |
| Linux, macOS or Git Bash | `./setup.sh command` |

The examples use `setup.bat`. The commands are the same everywhere.

You need:

- Docker with Compose version 2. If it is missing, the program tries to install it. On Windows, Docker Desktop also needs WSL2.
- Memory for Docker: 4 GB at least; with less than 6 GB it will be tight.
- Free disk: 10 GB at least; 20 GB recommended.
- Git, if you want updates to bring the code on their own.
- An internet connection the first time.

## Installing for the first time

1. Open a console in the application folder.
2. Check the machine with `setup.bat check`. If something is missing, it says what and how to fix it.
3. Run `setup.bat install`.
4. Choose the data: 1 for a sample company, 2 to start empty, with only the `admin` user.
5. Wait. The first time it takes several minutes, because it prepares all the pieces.

When it finishes, the console shows the addresses and users.

| What | Address on the machine itself |
|---|---|
| The application | `http://localhost:8080` |
| The client portal | `http://localhost:8080/portal` |

### Signing in for the first time

1. Open the application and type the user `admin`.
2. Use the password the console shows. It is also in the `.env` file, in `SUPERADMIN_PASSWORD`.
3. Continue with [Setting up the company](manual:admin-empresa).

With the sample data you can also sign in as Luis Vega or Ana Torres: their password is the one in `DEFAULT_USER_PASSWORD`.

> [!ojo] The `.env` file holds all the passwords and keys. Don't send it by email or upload it anywhere. Keep a protected copy, separate from the others: without it, the credentials stored in the database can't be read.

### Going into production

The installation on your machine is for testing. For your company to use it, in the `.env` you must set the `production` environment, the public addresses with `https`, a mail server and secrets of your own. If any is missing or weak, the application won't start and says which. The complete guide is `docs/DESPLIEGUE.md`.

## Everyday commands

| Command | What it does |
|---|---|
| `start` | Starts it. Keeps the data |
| `stop` | Stops everything. Keeps the data |
| `status` | Says what is running and the addresses |
| `check` | Checks Docker, memory, disk and ports |
| `backup` | Makes a copy |
| `restore` | Recovers a copy |
| `update` | Puts on the new version |
| `actualizar` | Applies the version approved from the application |
| `prueba-recuperacion` | Rehearses a recovery without touching your data |
| `demo` | Rebuilds the database from scratch with sample data |
| `clean` | Deletes all data except `admin` |
| `docker-clean` | Deletes what can be regenerated; keeps the database and files |
| `help` | Shows the help |

> [!ojo] `demo` and `clean` remove whatever data there is. Don't use them on an installation with real work.

## Making backups

1. Run `setup.bat backup`.
2. Find the new folder in `backups`, with the date in its name. It holds the database, the files and a sheet to check that it is complete.
3. Take it to another machine or disk. It isn't encrypted and holds personal data: keep it where only whoever should can get in.

There are no automatic backups. Schedule the command for every night with the server's task scheduler. The last 14 are kept.

## Recovering a backup

1. Warn people: whatever was done after that backup will be lost.
2. Run `setup.bat restore backups\contecflow-docker-DATE`, with the real name of the folder.
3. The program checks the backup. If it is damaged, it doesn't go on.
4. Type `RESTAURAR` when it asks.

First save another backup of what is there now, in case you make a mistake. When it finishes, it starts by itself. Sign in and open a document to confirm everything is there.

### Rehearsing it without risk

A backup that has never been tested isn't safe. At least once a year, run `setup.bat prueba-recuperacion`. It recovers the latest one in a separate place, measures how long it takes and leaves a record in `backups/actas-dr`. Attach it in [Certifications](manual:certificaciones).

## Updating

### From the console

1. Warn people: the application stops for a while.
2. Run `setup.bat update`.

It brings the new code, makes a backup, updates the database and checks that it responds. If the backup fails, it doesn't update. Afterwards, check `.env.example` for new settings.

### From the application

Two people propose and approve the version, as [Running several companies](manual:plataforma-empresas) explains. Then, on the server:

1. Run `setup.bat actualizar estado` to see the pending order.
2. Run `setup.bat actualizar`.

If something fails, it goes back to the previous version on its own. With `setup.bat actualizar vigilar` the server keeps waiting and applies each version as soon as it is approved.

## If something doesn't work

| What you see | What to do |
|---|---|
| Docker isn't available | Open Docker Desktop, wait for it to start and try again. `check` says what is missing |
| WSL2 isn't available | In an administrator console, run `wsl --install`, restart and try again |
| Docker has little memory | Raise it in Docker Desktop's settings, Resources section |
| The port is used by another program | Close that program or change the port in the `.env`, where the message says |
| There are uncommitted local changes | `update` hasn't brought new code. Save or discard those changes and try again |
| No emails go out | The mail server is missing: set it in [Connecting other tools](manual:admin-integraciones) |
| On signing in it says the origin isn't allowed | Add the application's address to `ALLOWED_ORIGINS` in the `.env` |
| You can't sign in with `admin` | Use the `SUPERADMIN_PASSWORD` password from the `.env`, not the sample users' one |
