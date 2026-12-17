---
titulo: Prever las próximas semanas
resumen: Adelántate a las semanas sin hueco, reserva a las personas sobre un calendario y deja que la IA te sugiera a quién asignar.
---
## Antes de empezar

[{{nav.resource_forecast}}](app:/resource-forecast) y [{{nav.resource_scheduler}}](app:/resource-scheduler) son para dirección, jefes de proyecto y jefes de equipo. [{{nav.semantic_engine}}](app:/semantic-engine) la abren dirección, jefes de proyecto y RR. HH.

Para que los números digan algo, cada persona necesita su capacidad semanal en la ficha y reservas o asignaciones hechas. Se explican en [Equipo y capacidad](manual:equipo-y-capacidad).

## Saber qué semanas vienen apretadas

1. Abre [{{nav.resource_forecast}}](app:/resource-forecast).
2. Mira arriba {{prevision_recursos_ui.kpi_semanas_riesgo}} y {{prevision_recursos_ui.kpi_personas_saturadas}}: si los dos son cero, no hay nada urgente.
3. Elige cuántas semanas quieres ver y, si hace falta, un {{prevision_recursos_ui.departamento}}.
4. En {{prevision_recursos_ui.vista_heatmap}}, busca las casillas en {{prevision_recursos_ui.estado_overloaded}}.
5. Pulsa el nombre de la persona. Debajo se abre el detalle de cada semana con los proyectos que le ocupan las horas.

![Previsión de carga de las próximas semanas](captura:prevision-de-personas-mapa)

La vista {{prevision_recursos_ui.vista_resumen}} junta a todo el equipo en una barra por semana. Va bien para decidir si un proyecto nuevo cabe el mes que viene.

Pulsa una semana o la cifra de personas saturadas para quedarte solo con quien necesita ayuda. Los proyectos del detalle se abren al pulsarlos.

## Reservar sobre el calendario

Ejemplo: Ana reserva a Luis dos semanas para un proyecto.

1. Abre [{{nav.resource_scheduler}}](app:/resource-scheduler). La pestaña {{resource_scheduler.scheduler_mode}} ya está elegida.
2. En la fila de Luis, pulsa la primera semana, arrastra hasta la segunda y suelta. Se abre {{resource_scheduler.new_booking}}.
3. Elige el {{resource_scheduler.project}} y pon 4 en {{resource_scheduler.hours_per_day}}.
4. En {{resource_scheduler.type}}, deja {{resource_scheduler.tentative}} si está por confirmar o elige {{resource_scheduler.confirmed}}.
5. Pulsa {{resource_scheduler.create}}. La reserva aparece como una barra con el color de su proyecto.

![Planificador visual con las reservas de cada persona](captura:prevision-de-personas-planificador)

### Cambiar una reserva

- **Moverla de fechas:** arrastra la barra. Se mueve por semanas completas.
- **Cambiar horas, proyecto o tipo:** pulsa la barra, corrige y pulsa {{resource_scheduler.save}}.
- **Quitarla:** pulsa la barra y {{agenda_recursos_ui.eliminar}}, y confirma.

### Empezar por el proyecto

Si lo que tienes es un proyecto sin gente, usa la pestaña {{resource_scheduler.assign_mode}}. Arrastra a una persona desde la lista hasta la fila del proyecto: se prepara una reserva de cuatro semanas que puedes corregir antes de crearla.

## Pedir una sugerencia a la IA

[{{nav.semantic_engine}}](app:/semantic-engine) compara un ticket o una tarea con lo que sabe hacer cada persona y con su carga.

### Probar a quién se lo daría

1. Abre la pestaña {{semanticengine.tab_probar}}.
2. Elige {{semanticengine.ticket}} o {{semanticengine.tarea}}.
3. Escribe el {{semanticengine.titulo}} y, si puedes, una descripción: cuanto más concreta, mejor acierta.
4. Pulsa {{semanticengine.sugerir_asignacion}}.

Sale la persona sugerida, la {{semanticengine.confianza}} y los {{semanticengine.top_candidatos}}. Esta prueba no asigna nada.

### Enseñarle a acertar

1. En {{semanticengine.tab_perfiles}}, comprueba que cada persona tiene perfil. Si faltan, dirección o RR. HH. los crean todos de una vez con {{semanticengine.auto_generar_perfiles}}.
2. Si un perfil se queda corto, dirección o RR. HH. pulsan {{semanticengine.editar}} y cuentan en {{semanticengine.texto_del_perfil}} qué sabe hacer.
3. En {{bucle_ia.cola}}, revisa las sugerencias con más dudas: pulsa {{bucle_ia.confirmar}} si acertó o {{bucle_ia.corregir}} para decir quién era la persona adecuada.

> [!consejo] Corregir diez casos dudosos enseña más que escribir perfiles muy largos.

Cuándo se asigna solo y cuándo se pregunta lo decide la administración en [Ajustes](app:/settings/ia-asignacion).

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{resource_scheduler.create_error}} | O ya hay una reserva de esa persona en ese proyecto y esas fechas, o superas su capacidad. Cámbiala o hazla tentativa |
| La barra vuelve a su sitio al moverla | En las fechas nuevas no cabe: baja las horas o elige otras semanas |
| {{resourceforecast.sin_datos_de_prevision}} | Revisa el departamento elegido y que las personas tengan capacidad semanal |
| {{semanticengine.sin_candidato}} | Nadie encaja con ese texto: añade detalle o completa los perfiles |
| {{semanticengine.sin_embedding}} junto a una persona | Pide a dirección o a RR. HH. que pulse {{semanticengine.reconstruir_embeddings}} |
