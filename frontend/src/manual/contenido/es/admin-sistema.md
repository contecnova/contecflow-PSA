---
titulo: Vigilar y ajustar el sistema
resumen: Alertas, métricas propias, parámetros de funcionamiento, detalle del registro y estado interno.
---
## Antes de empezar

Solo entra dirección. Las alertas y las métricas las puede llevar cualquier persona de administración. Los otros tres apartados son más técnicos: úsalos cuando te lo pida soporte o quien lleva el servidor.

## {{ajustes.s_alert_config}}: que te avisen a tiempo

### Cambiar una alerta de serie

Ejemplo: enterarte antes de que un proyecto se quede sin presupuesto.

1. Abre [{{ajustes.s_alert_config}}](app:/settings/alert-config).
2. Busca la alerta y mira que ponga {{settings_sections.activa}}.
3. Cambia el {{settings_sections.umbral}}, por ejemplo de 90 a 80.
4. En {{settings_sections.notificar_a}}, marca a quién llega: dirección y jefes de proyecto.

No hay botón de guardar: cada cambio se guarda al salir del campo. Desde ahora el aviso sale al llegar al 80 %.

![Las alertas y a quién avisan](captura:admin-sistema-alertas)

### Crear una alerta tuya

1. En {{settings_sections.reglas_personalizadas}}, pulsa {{settings.nueva_alerta}}.
2. Escribe un nombre que se entienda al leer el aviso: «Los ingresos bajan del objetivo».
3. Elige la {{settings.metrica}}.
4. Elige la {{settings.condicion}} y escribe el valor, por ejemplo menor que 50.000.
5. Elige la {{settings_sections.severidad}}: informativa, aviso o crítica.
6. En {{settings_sections.cooldown_minutos}}, escribe cuánto espera antes de volver a avisar de lo mismo. 1440 es un día.
7. Pulsa {{settings_sections.crear_alerta}}.

Sale en la lista con su condición. Para quitarla, pulsa la papelera.

> [!consejo] Pocas alertas y bien elegidas. Si llegan veinte al día, nadie las lee.

## {{ajustes.s_metrics}}: medir lo que te importa

Una métrica propia combina dos que ya existen. Ejemplo: cuánto gastas por cada euro que ingresas.

1. Abre [{{ajustes.s_metrics}}](app:/settings/metrics) y pulsa {{settings.nueva_metrica}}.
2. Escribe el nombre, «Coste por euro ingresado».
3. En {{settings.metrica_a}}, elige el coste.
4. En {{settings_sections.operador}}, elige {{settings_sections.op_divide}}.
5. En {{settings_sections.tipo_b}}, deja {{settings.otra_metrica}} y, en {{settings_sections.metrica_b}}, elige los ingresos.
6. En {{settings_sections.escala}}, escribe 100 para verlo como porcentaje.
7. Comprueba la fórmula de la vista previa y pulsa {{settings_sections.crear_metrica}}.

Ya la puedes elegir al crear una alerta: por ejemplo, avisar si pasa de 80. Elige {{settings_sections.constante}} en vez de otra métrica cuando quieras comparar con un número fijo.

Si borras una métrica, las alertas que la usan dejan de funcionar.

Una métrica ya creada se edita: no hace falta borrarla para corregir la fórmula.

## {{ajustes.s_runtime_flags}}: los ajustes finos

Aquí están los valores de funcionamiento que no tienen pantalla propia, por grupos. Ejemplo: soporte te pide cambiar uno.

1. Abre [{{ajustes.s_runtime_flags}}](app:/settings/runtime-flags) y busca el grupo.
2. Apunta el valor que tiene ahora.
3. Escribe el nuevo y pulsa {{common.save}} en ese mismo ajuste.

Se aplica en el acto, sin reiniciar. Si algo va peor, vacía el campo y guarda: vuelve el valor de la instalación. Los que dicen «solo el superadministrador» no los puedes cambiar tú.

La moneda, la zona horaria, el idioma y la jornada no están aquí, sino en [Configurar la empresa](manual:admin-empresa).

> [!ojo] Cambia un ajuste cada vez. Si tocas varios y algo falla, no sabrás cuál ha sido.

## {{ajustes.s_log_level}}: dar más pistas a soporte

El registro es el diario del servidor. Si soporte investiga un fallo, puede pedirte que guarde más detalle.

1. Abre [{{ajustes.s_log_level}}](app:/settings/log-level).
2. En {{settingsadvanced.servidor_fastapi_uvicorn}}, elige DEBUG. El {{settingsadvanced.nivel_actual}} cambia al momento.
3. Repite lo que fallaba y apunta la hora.
4. Vuelve a elegir INFO.

No dejes DEBUG puesto: llena el disco y va más lento. {{settingsadvanced.navegador_react_vite}} hace lo mismo solo en tu navegador, y vuelve a lo normal al recargar la página.

## {{ajustes.s_system_state}}: mirar sin tocar

Abre [{{ajustes.s_system_state}}](app:/settings/system-state). Solo se consulta, no se cambia nada. Sirve para dos cosas:

- Comprobar que los datos de cada empresa están separados también en la base de datos. Si sale una advertencia, avisa a quien lleva el servidor.
- Enseñar a soporte los datos internos de un módulo. Pulsa {{settingsadvanced.ver_completo}} para verlos enteros.

Quien administra la plataforma ve además el {{settingsadvanced.crecimiento_titulo}}, con las tablas que más crecen. Si una pasa del tamaño de aviso, conviene revisar cuánto tiempo se guardan esos datos en [Seguridad](manual:admin-seguridad).

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{settings_sections.err_nombre_metrica}} | Escribe el nombre y elige una métrica |
| {{settings_sections.err_selecciona_metrica_b}} | Falta la segunda métrica, o cambia a {{settings_sections.constante}} |
| La alerta no llega nunca | Mira que esté {{settings_sections.activa}} y que tu rol salga en {{settings_sections.notificar_a}} |
| La alerta llega sin parar | Sube los {{settings_sections.cooldown_minutos}} |
| {{settingsadvanced.sin_estado_interno_registrado}} | Es normal en una instalación nueva |
