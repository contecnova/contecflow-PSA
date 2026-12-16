---
titulo: De una idea a un proyecto
resumen: Una persona propone una idea, se estudia, se aprueba y acaba convertida en un proyecto con su equipo.
---
## El ejemplo

Luis Vega ve que el equipo copia a mano los pedidos de Acme Industries cada mañana. Cree que se puede automatizar y ahorrar 20 horas a la semana. Vamos a llevar esa idea desde su propuesta hasta un proyecto en marcha.

| Persona | Papel | Qué hace |
|---|---|---|
| Luis Vega | Desarrollador | Propone la idea y cuenta para qué sirve |
| Ana Torres | Jefa de proyecto | La estudia, calcula el coste y después monta el proyecto |
| Dirección | Comité de cartera | Decide si se hace |

> [!importante] Antes de empezar, un administrador tiene que instalar la plantilla «Iniciativa de cartera con business case» en [Ajustes › Flujos de demanda](app:/settings/demanda). Se hace una sola vez. Si tu empresa usa otro flujo, las fases tendrán otros nombres, pero el recorrido es parecido.

## 1. Proponer la idea

**Lo hace Luis.**

1. Abre [Solicitudes](app:/demand) y pulsa {{demanda.nueva_solicitud}}.
2. En {{demanda.tipo}}, elige «Iniciativa de cartera».
3. Escribe el {{demanda.campo_titulo}}: «Automatizar pedidos».
4. En «Descripción», explica qué pasa hoy: «Copiamos los pedidos a mano cada mañana».
5. En «Business case», explica por qué compensa: «Ahorra 20 horas a la semana y evita errores».
6. Pulsa {{demanda.enviar}}.

Sale {{demanda.enviada}}. Luis la ve en {{demanda.mis_solicitudes}} como {{demanda.estado_in_progress}}. El presupuesto y las horas puede dejarlos vacíos: los calcula quien la estudia.

## 2. Estudiarla

**Lo hace Ana.** Es la fase «Evaluación».

1. Abre [Solicitudes](app:/demand) y marca {{demanda.pendientes_para_mi}}.
2. Abre la idea de Luis y lee la {{demanda.tab_ficha}}.
3. Si no entiende algo, pulsa {{demanda.dec_request_info}} y escribe la pregunta. A Luis le vuelve para contestar.
4. Rellena «Presupuesto» con 15000 y «Horas estimadas» con 200.
5. Pulsa {{demanda.guardar_ficha}}.
6. Pulsa {{demanda.dec_complete}}.

La solicitud pasa a la fase siguiente, «Comité de cartera». Sin presupuesto y horas no se puede completar esta fase.

## 3. Decidirla en el comité

**Lo hace dirección.**

1. Abre la solicitud desde [Solicitudes](app:/demand).
2. Lee el {{demanda.resumen_ejecutivo}}, que junta lo importante en una página.
3. Si el comité se reúne otro día, ponle fecha en la pestaña {{demanda.tab_comite}} con {{demanda.agendar_comite}}.
4. Cuando haya decisión, pulsa {{demanda.dec_approve}}.

Si la respuesta es no, pulsa {{demanda.dec_reject}} y escribe el motivo: Luis lo leerá. Si es «ahora no», pulsa {{demanda.dec_hold}}.

Con el sí, la solicitud queda {{demanda.estado_approved}} y pasa algo más sin que nadie haga nada: se crea una propuesta de cartera ya aprobada, con el presupuesto y las horas de Ana.

## 4. Convertirla en proyecto

**Lo hace Ana.**

1. Abre [Propuestas de cartera](app:/portfolio/intake).
2. Busca «Automatizar pedidos». Está como {{cartera.estado_approved}}.
3. Pulsa {{cartera.convertir}}.

Sale {{cartera.convertida}} y la propuesta pasa a {{cartera.estado_converted}}. Desde ahí, {{cartera.ver_proyecto}} te enseña el resultado.

> [!ojo] La solicitud tiene también una pestaña {{demanda.tab_ejecutar}} que puede crear un proyecto. No la uses en este recorrido: tendrías el proyecto dos veces.

## 5. Montar el equipo y activarlo

**Lo hace Ana.** El proyecto nace en planificación y sin equipo.

1. Abre [Proyectos](app:/projects) y pulsa el nombre del proyecto.
2. En {{proyectos_ui.tab_equipo}}, pulsa {{proyectos_ui.anadir_miembro}}.
3. Elige a Luis Vega, pon su rol y su dedicación, y pulsa {{proyectos_ui.confirmar_asignacion}}.
4. Pulsa {{proyectos_ui.editar_proyecto}} y cambia el {{proyectos_ui.col_estado}} a {{proyectos_ui.estado_active}}.
5. Revisa las fechas y pulsa {{projects.btn_save}}.

Luis ya ve el proyecto en su lista y puede registrar horas en él.

## Comprueba el resultado

- La solicitud de Luis está {{demanda.estado_approved}}, con las fases y quién decidió en cada una.
- La propuesta está {{cartera.estado_converted}} y enlaza con el proyecto.
- El proyecto tiene 15.000 € de presupuesto, a Luis en el equipo y está {{proyectos_ui.estado_active}}.

Lo siguiente es repartir el trabajo. Está en [Planificar el trabajo](manual:planificar-el-trabajo).

## Preguntas habituales

### No encuentro «Iniciativa de cartera» en los tipos

Falta instalar la plantilla. Lo hace un administrador en [Ajustes › Flujos de demanda](app:/settings/demanda).

### Ana no puede completar la fase

Casi siempre es porque falta el presupuesto o las horas, o porque los ha escrito pero no ha pulsado {{demanda.guardar_ficha}}.

### ¿Puede Ana decidir una idea suya?

No. Quien pide algo no lo decide. La estudiará otra persona que dirija proyectos.

### ¿Se puede crear una propuesta sin pasar por una solicitud?

Sí. En [Propuestas de cartera](app:/portfolio/intake), con {{cartera.nueva_propuesta}}. Es lo normal cuando la idea ya nace en la propia oficina de proyectos.

### ¿Y si la idea es solo una mejora de un proyecto que ya existe?

Entonces no hace falta un proyecto nuevo. Pide un cambio: está en [Cambios, riesgos y entregables](manual:cambios-riesgos-y-entregables).
