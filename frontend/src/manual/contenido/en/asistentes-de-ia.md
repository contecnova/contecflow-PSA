---
titulo: Artificial intelligence assistants
resumen: Ask NexusAgent for things in your own words and let NexusOracle warn you about projects, deadlines and people at risk.
---
## Before you start

- They are used by management and project managers.
- NexusAgent needs an artificial intelligence provider to be registered. Whoever administers does this, in [AI & languages](manual:admin-ia-e-idiomas).
- NexusOracle doesn't need one: it works with rules over your data.

| You want | Use |
|---|---|
| A summary, to look something up, or to create a task | [NexusAgent](app:/nexus-agent) |
| To know what could go wrong this week | [NexusOracle](app:/oracle) |
| An exact figure with its source | [Ask the data](manual:preguntar-y-metricas) |

## Asking for a summary

Ana has a meeting in ten minutes and wants to know how the projects are doing.

1. Open [NexusAgent](app:/nexus-agent).
2. Type in {{nexusagent.instruccion}}: "List the overdue tasks and tell me which projects are at risk". You can also press one of the {{nexusagent.ejemplos}}.
3. Leave {{nexusagent.permitir_escritura}} unticked: we only want to read.
4. Press {{nexusagent.ejecutar}}.

The answer is written out as it goes. Below, you see the steps it took, so you can see where it got each thing. It sees only what you can see.

![NexusAgent, ready to receive an instruction](captura:asistentes-de-ia-nexus)

> [!importante] Artificial intelligence makes mistakes. Check the data before deciding or sending it to a client.

## Asking it to do something

1. Tick {{nexusagent.permitir_escritura}}.
2. Write the order with all the details: "Create a task 'Revisión final' (Final review) in the project Portal de ventas B2B with high priority".
3. Press {{nexusagent.ejecutar}}. The assistant prepares the action, but doesn't carry it out.
4. Under {{nexusagent.aprobacion_titulo}}, read {{nexusagent.aprobacion_argumentos}}. It is exactly what will be saved.
5. If it is right, press {{nexusagent.aprobacion_aprobar}} and confirm. If not, {{nexusagent.aprobacion_rechazar}}.

You see {{nexusagent.aprobacion_aprobada}} and the task is now in the project. It is in your name: you approved it.

### How to ask properly

- Give the project, the person and the dates. "The Acme project" could be any of the three you have.
- One thing at a time. If you need three tasks, check the first before asking for the others.
- Don't paste passwords or personal data that isn't needed.

### Going back to an earlier answer

Under {{nexusagent.historial_de_ejecuciones}} are your requests with their result. Press one to open it.

When the answer falls short, open a step: it shows everything it found.

## Seeing what could go wrong

1. Open [NexusOracle](app:/oracle) and press {{pagina_orcl.ejecutar_analisis}}.
2. Start with the {{pagina_orcl.critico}} ones.
3. On each warning, read the probability and what it recommends you do.
4. Do something about it: talk to the person, move a date or create a task.
5. Press {{pagina_orcl.reconocer}} so others know someone is dealing with it.

| Warning | What it means |
|---|---|
| {{pagina_orcl.retraso_en_proyecto}} | It won't make its date |
| {{pagina_orcl.incumplimiento_sla}} | A ticket is going to miss its promised deadline |
| {{pagina_orcl.riesgo_de_burnout}} | A person has too much work |
| {{pagina_orcl.exceso_de_presupuesto}} | Cost is running ahead of the work done |
| {{pagina_orcl.falta_de_recursos}} | There aren't enough people for what is planned |

Acknowledging a warning doesn't fix the cause: if it is still there, it will come up again in the next analysis.

The name of the project, person or ticket in each warning is a link. The figures at the top filter the list.

## If something doesn't work

| What you see | What to do |
|---|---|
| {{nexusagent.configura_proveedores}} | A provider still has to be registered. If you don't administer the company, ask for it |
| {{nexusagent.error_agente}} | Wait a moment and try again. If it continues, tell whoever administers: the provider's key may have expired |
| It says the module is switched off or the spending cap has been reached | Whoever administers decides this, in [AI & languages](manual:admin-ia-e-idiomas) |
| It doesn't create what you ask for | Tick {{nexusagent.permitir_escritura}} and approve the pending step |
| {{oracle.sin_predicciones_disponibles}} | Press {{pagina_orcl.ejecutar_analisis}}. With little data there may be nothing to warn about |
