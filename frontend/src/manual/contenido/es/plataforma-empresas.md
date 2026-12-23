---
titulo: Llevar varias empresas en la plataforma
resumen: Dar de alta empresas, entrar en ellas para dar soporte, suspenderlas, darlas de baja y actualizar la versión.
---
## Antes de empezar

Esta página es solo para quien administra la plataforma entera, el superadministrador. Si administras una sola empresa, no verás estos apartados.

Cada empresa tiene sus personas, proyectos y datos, separados de los demás. Todo lo que haces aquí queda registrado.

## {{ajustes.s_organizations}}: dar de alta una empresa

1. Abre [{{ajustes.s_organizations}}](app:/settings/organizations) y pulsa {{organizations.nueva_organizacion}}.
2. Escribe el {{pagina_orgs.nombre}}, «Acme Industries SA».
3. En {{organizations.slug_identificador_unico}}, escribe un nombre corto en minúsculas y sin espacios: «acme».
4. Pon el {{organizations.max_usuarios}} y el {{organizations.max_proyectos}} que ha contratado.
5. Escribe el {{organizations.email_del_admin}} y el {{pagina_orgs.nombre_del_admin}}.
6. Pulsa {{pagina_orgs.crear}}.

Sale {{pagina_orgs.empresa_creada}} con la contraseña inicial de esa persona. Cópiala ahora: no se vuelve a enseñar. Dásela por un canal seguro y pídele que la cambie al entrar. Su siguiente paso es [Configurar la empresa](manual:admin-empresa).

![La lista de empresas](captura:plataforma-empresas-lista)

## Entrar en una empresa para ayudar

De entrada no ves los datos de ninguna. Tienes que elegir una y decir por qué.

1. Arriba, pulsa {{empresa_elegida.elegir}}.
2. Elige la {{empresa_elegida.empresa}}.
3. Escribe el {{empresa_elegida.motivo}}: «Ticket de soporte: no cuadra una factura». Lo verá su administración.
4. Escribe la {{empresa_elegida.minutos}} y pulsa {{empresa_elegida.entrar}}.

Sale una franja con la empresa, la hora a la que caduca y el motivo. Al acabar, abre el mismo botón y pulsa {{empresa_elegida.salir}}.

### Ver lo mismo que ve una persona

1. En la ficha de la empresa, busca a la persona y pulsa {{pagina_orgs.entrar_como}}.
2. Escribe el motivo y pulsa {{pagina_orgs.entrar}}.

Entras con su sesión durante un tiempo limitado y no puedes tocar sus contraseñas.

> [!importante] Avisa antes a la persona. Lo que hagas saldrá en el registro de su empresa.

## Gestionar una empresa

Pulsa la empresa en la lista para abrir su ficha.

| Para esto | Pulsa |
|---|---|
| Cambiar el nombre, los límites o exigir la verificación en dos pasos | {{pagina_orgs.editar}} |
| Añadir a alguien que ya tiene cuenta en la plataforma | {{pagina_orgs.asignar_usuario}} |
| Llevarte una copia de sus datos | {{pagina_orgs.exportar_datos}} |

Si marcas {{organizations.exigir_mfa}}, quien no la tenga deberá activarla al entrar.

### Suspender, por ejemplo por impago

1. Pulsa {{pagina_orgs.suspender}} y escribe el {{pagina_orgs.motivo_2}}.
2. Confirma.

Nadie de esa empresa puede entrar, y a quien estaba dentro se le corta la sesión. Los datos no se tocan. Para devolverle el acceso, pulsa {{pagina_orgs.activar}}.

### Dar de baja

1. Pulsa {{pagina_orgs.exportar_datos}} y entrega el fichero al cliente.
2. Pulsa {{pagina_orgs.dar_de_baja}}, escribe el motivo y confirma.

La empresa queda suspendida y empieza una espera, de 30 días si nadie la ha cambiado. La ficha dice la fecha exacta. Hasta entonces puedes pulsar {{pagina_orgs.deshacer_baja}}; después tendrás que activarla.

> [!ojo] Al acabar la espera se borran todos sus datos y no hay vuelta atrás.

## {{ajustes.s_actualizaciones}}: poner una versión nueva

Hacen falta dos personas: una propone y otra aprueba.

### Proponer

1. Abre [{{ajustes.s_actualizaciones}}](app:/settings/actualizaciones) y pulsa {{actualizaciones.consultar}}.
2. En {{actualizaciones.publicadas}}, busca la que dice {{actualizaciones.recomendada}}.
3. Pulsa {{actualizaciones.notas_ver}} y lee qué cambia.
4. Pulsa {{actualizaciones.proponer}} y escribe el {{actualizaciones.motivo}}: por qué y a qué hora conviene. Si te pide la {{actualizaciones.referencia_cab}}, pon el código del cambio aprobado.

No se puede saltar una versión mayor: si hay varias por delante, se pasa por cada una.

### Aprobar

1. La segunda persona abre la misma pantalla y busca la propuesta en {{actualizaciones.solicitudes}}.
2. Pulsa {{actualizaciones.aprobar}}, o {{actualizaciones.rechazar}} con el motivo.

La aplicación hace una copia, instala y comprueba que todo funciona. Si algo falla, vuelve sola a la versión anterior. Durante ese rato nadie puede trabajar: hazlo fuera de horas. En algunas instalaciones, quien lleva el servidor tiene que lanzarla, como cuenta [Instalar y mantener](manual:instalar-y-mantener).

El resultado sale en {{actualizaciones.historial}}.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{empresa_elegida.requerida}} | Pulsa {{empresa_elegida.elegir}} |
| {{pagina_orgs.no_se_puede_quitar_ultimo_usuario}} | Añade antes a otra persona |
| {{actualizaciones.hay_activa}} | Decide la anterior antes de proponer otra |
| {{actualizaciones.error_origen}} | Comprueba que el servidor tiene conexión y vuelve a consultar |
| {{actualizaciones.aviso_sin_publicadas}} | Aún no hay ninguna versión publicada: no hay nada que instalar |
| {{actualizaciones.falta_sin_firmantes}} | Quien lleva el servidor añade la clave de quien publica las versiones |
| {{actualizaciones.falta_sin_segundo_aprobador}} | Quien lleva el servidor nombra a otra persona con `setup superadmin nombrar` |
| {{actualizaciones.falta_sin_ejecutor}} | Quien lleva el servidor lo pone en marcha con `setup actualizar servicio instalar` |
| No puedes aprobar la actualización | La propusiste tú: tiene que aprobarla otra persona |
| La actualización ha fallado y no ha podido volver atrás | Avisa a quien lleva el servidor: hay que restaurar la copia a mano |
