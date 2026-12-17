---
titulo: Asistentes de inteligencia artificial
resumen: Pide cosas con tus palabras a NexusAgent y deja que NexusOracle te avise de los proyectos, plazos y personas en riesgo.
---
## Antes de empezar

- Los usan dirección y jefes de proyecto.
- NexusAgent necesita un proveedor de inteligencia artificial dado de alta. Lo hace quien administra, en [IA e idiomas](manual:admin-ia-e-idiomas).
- NexusOracle no lo necesita: trabaja con reglas sobre vuestros datos.

| Quieres | Usa |
|---|---|
| Que te resuma o te busque algo, o que cree una tarea | [NexusAgent](app:/nexus-agent) |
| Saber qué puede ir mal esta semana | [NexusOracle](app:/oracle) |
| Una cifra exacta con su origen | [Preguntar a los datos](manual:preguntar-y-metricas) |

## Pedir un resumen

Ana tiene reunión en diez minutos y quiere saber cómo van los proyectos.

1. Abre [NexusAgent](app:/nexus-agent).
2. Escribe en {{nexusagent.instruccion}}: «Lista las tareas vencidas y dime qué proyectos están en riesgo». También puedes pulsar uno de los {{nexusagent.ejemplos}}.
3. Deja sin marcar {{nexusagent.permitir_escritura}}: solo queremos leer.
4. Pulsa {{nexusagent.ejecutar}}.

La respuesta se va escribiendo. Debajo salen los pasos que ha dado, para que veas de dónde ha sacado cada cosa. Solo ve lo que tú puedes ver.

![NexusAgent, listo para recibir una instrucción](captura:asistentes-de-ia-nexus)

> [!importante] La inteligencia artificial se equivoca. Comprueba los datos antes de decidir o de mandárselos a un cliente.

## Pedirle que haga algo

1. Marca {{nexusagent.permitir_escritura}}.
2. Escribe la orden con todos los datos: «Crea una tarea "Revisión final" en el proyecto Portal de ventas B2B con prioridad alta».
3. Pulsa {{nexusagent.ejecutar}}. El asistente prepara la acción, pero no la hace.
4. En {{nexusagent.aprobacion_titulo}}, lee {{nexusagent.aprobacion_argumentos}}. Es exactamente lo que se va a guardar.
5. Si está bien, pulsa {{nexusagent.aprobacion_aprobar}} y confirma. Si no, {{nexusagent.aprobacion_rechazar}}.

Sale {{nexusagent.aprobacion_aprobada}} y la tarea ya está en el proyecto. Queda a tu nombre: la has aprobado tú.

### Cómo pedir bien las cosas

- Di el proyecto, la persona y las fechas. «El proyecto de Acme» puede ser cualquiera de los tres que tengáis.
- Una cosa cada vez. Si necesitas tres tareas, revisa la primera antes de pedir las otras.
- No pegues contraseñas ni datos personales que no hagan falta.

### Volver a una respuesta anterior

En {{nexusagent.historial_de_ejecuciones}} están tus peticiones con su resultado. Pulsa una para abrirla.

Cuando la respuesta se queda corta, abre un paso: enseña todo lo que encontró.

## Ver qué puede ir mal

1. Abre [NexusOracle](app:/oracle) y pulsa {{pagina_orcl.ejecutar_analisis}}.
2. Empieza por las de nivel {{pagina_orcl.critico}}.
3. En cada aviso lee la probabilidad y lo que te recomienda hacer.
4. Haz algo con él: habla con la persona, mueve una fecha o crea una tarea.
5. Pulsa {{pagina_orcl.reconocer}} para que los demás sepan que alguien se ocupa.

| Aviso | Qué significa |
|---|---|
| {{pagina_orcl.retraso_en_proyecto}} | No va a llegar a su fecha |
| {{pagina_orcl.incumplimiento_sla}} | Un ticket va a pasarse del plazo prometido |
| {{pagina_orcl.riesgo_de_burnout}} | Una persona lleva demasiado trabajo |
| {{pagina_orcl.exceso_de_presupuesto}} | El coste va por delante del trabajo hecho |
| {{pagina_orcl.falta_de_recursos}} | No hay gente suficiente para lo previsto |

Reconocer un aviso no arregla la causa: si sigue ahí, volverá a salir en el siguiente análisis.

El nombre del proyecto, la persona o el ticket de cada aviso es un enlace. Las cifras de arriba filtran la lista.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{nexusagent.configura_proveedores}} | Falta dar de alta un proveedor. Si no administras la empresa, pídelo |
| {{nexusagent.error_agente}} | Espera un momento y repite. Si continúa, avisa a quien administra: puede haber caducado la clave del proveedor |
| Dice que el módulo está apagado o que se ha llegado al tope de gasto | Lo decide quien administra, en [IA e idiomas](manual:admin-ia-e-idiomas) |
| No crea lo que le pides | Marca {{nexusagent.permitir_escritura}} y aprueba el paso pendiente |
| {{oracle.sin_predicciones_disponibles}} | Pulsa {{pagina_orcl.ejecutar_analisis}}. Con pocos datos puede no haber nada que avisar |
