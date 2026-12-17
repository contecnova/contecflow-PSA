---
titulo: Automatizaciones y procesos
resumen: Haz que la aplicación avise y actúe sola, y lleva los trámites de la empresa paso a paso.
---
## Antes de empezar

| | Automatización | Proceso |
|---|---|---|
| Qué es | Una regla: si pasa esto, haz aquello | Un trámite con varios pasos y personas |
| Ejemplo | Cuando se envía una factura, avisar a Carlos | Alta de un proveedor: solicitud, revisión, aprobación |
| Quién la ve | Dirección, jefes de proyecto, jefes de equipo y RR. HH. | Todo el personal interno |
| Quién la crea | Los mismos | Dirección y jefes de proyecto |

## Crear una automatización

Ana quiere que Carlos se entere cuando se envía una factura.

1. Abre [Automatizaciones](app:/automations) y pulsa {{automations.new_rule_btn}}.
2. Escribe el {{automations.rule_name_lbl}}: «Avisar de facturas enviadas».
3. En {{automations.trigger_lbl}}, elige qué la pone en marcha: que se envíe una factura.
4. Si solo quieres algunos casos, pulsa {{automations.add_condition}} y rellena {{automations.field_lbl}}, {{automations.operator_lbl}} y {{automations.value_lbl}}. Por ejemplo, solo las de más de 5.000 €.
5. En {{automations.action_lbl}}, elige avisar a una persona y di a quién.
6. Pulsa {{automations.create_rule_btn}}.

La regla sale en la lista, activa.

![Las reglas de automatización](captura:automatizaciones-y-procesos-reglas)

### Probarla antes de fiarte

Pulsa {{automations.try_btn}} en la regla. Te dice lo que haría, sin enviar ni cambiar nada. Después, en {{automations.history_btn}}, verás cada vez que ha saltado de verdad y si falló.

> [!consejo] {{automations.templates_btn}} trae reglas ya hechas. Elige una, cámbiale lo que necesites y guárdala.

### Repetir algo a una hora fija

Elige el disparador programado y, en {{automations.cron_preset}}, cada cuánto. {{automations.next_run}} te confirma cuándo toca. Puede llegar unos minutos tarde.

Con {{automations.pause_btn}} la detienes sin borrarla.

### Combinar condiciones

Con {{automations.anadir_grupo}} juntas varias: por ejemplo, que el importe pase de 5.000 € **y** que el cliente sea Acme **o** Globex. Al editar la regla puedes cambiar cada grupo.

## Hacer tu paso en un proceso

Luis tiene que revisar el alta de un proveedor.

1. Abre [BPM Procesos](app:/bpm), vista {{bpm.ejecucion}}. Lo que te toca está en {{bpm.mi_bandeja}}.
2. Pulsa el nombre del paso para ver qué se pide y qué han hecho los demás.
3. Pulsa {{bpm.completar}}. Si es una aprobación, el botón es {{bpm.decidir}}.
4. Rellena lo que pida. Si hay varios caminos, elige uno en {{bpm.elige_salida}}.
5. Confirma.

Sale {{bpm.paso_completado}} y el trámite pasa a la persona siguiente.

## Iniciar un proceso

**Lo hacen dirección y jefes de proyecto.**

1. En {{bpm.catalogo}}, busca el proceso y pulsa {{bpm.ver_diagrama}}. Léelo: cada caja es un paso.
2. Pulsa {{bpm.iniciar}}.
3. Si el proceso necesita datos, escríbelos, uno por línea: `importe=500`.

Aparece en {{bpm.instancias}}. Ábrelo para ver por dónde va. Desde ahí puedes {{bpm.reasignar}} un paso a otra persona, o {{bpm.cancelar_instancia}}, que no se puede deshacer.

Muchos procesos empiezan solos: los de aprobaciones, por ejemplo, cuando alguien pide algo.

## Dibujar un proceso nuevo

1. Pulsa {{bpm.nuevo_proceso}}, escribe el nombre, la categoría, el responsable y el plazo, y pulsa {{bpm.crear_y_disenar}}.
2. Arrastra las piezas al dibujo: un inicio, una caja por paso y un final. Únelas con flechas.
3. Pulsa cada caja y di quién la hace en {{bpm.props_asignar_a}} (una persona concreta) o en {{bpm.props_grupos}} (un papel, y la toma quien pueda). Si es una aprobación, márcalo.
4. Pulsa {{bpm.guardar_diseno}}.
5. Pulsa {{bpm.probar}}: recorre el dibujo sin hacer nada de verdad y dice si llega al final.
6. En {{bpm.versiones}}, pulsa {{bpm.publicar}}. Los trámites nuevos usarán esa versión; los que ya están en marcha siguen con la suya.

Los procesos que vienen de otra pantalla, como los de aprobaciones o del Service Desk, aquí solo se miran. {{bpm_flujos.abrir_editor}} te lleva a donde se cambian.

### Encontrar dónde se atasca

En {{bpm.metricas}} mira {{bpm.cuellos_de_botella}} y {{bpm.instancias_atascadas}}. Si un paso espera siempre, ponle a más personas o quítalo.

### Cambiar los datos o partir de una copia

{{bpm.editar_datos}} cambia el nombre, el responsable o el plazo sin tocar el dibujo. {{bpm.duplicar}} crea otro proceso igual, para adaptarlo.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{automations.simulation_off}} | Pide a quien administra que las encienda |
| La regla no salta | Comprueba que está activa y que sus condiciones se cumplen. Las de calendario tardan unos minutos |
| La regla sale con {{automations.exec_status_error}} | Lee el resultado. Si manda mensajes a otra herramienta, quizá falte [conectarla](manual:admin-integraciones) |
| {{bpm.no_ejecutable_titulo}} | La lista dice qué falta: normalmente un inicio o una caja sin flecha de salida |
| {{bpm.bandeja_vacia}} | No tienes pasos pendientes. Las aprobaciones están en [Aprobaciones](app:/approvals) |
| {{bpm.leyenda_incidente}} en un paso | Arregla lo que dice el mensaje y pulsa {{bpm.reintentar}} |
