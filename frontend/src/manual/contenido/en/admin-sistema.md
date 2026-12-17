---
titulo: Monitoring and tuning the system
resumen: Alerts, custom metrics, operating parameters, log detail and internal state.
---
## Before you start

Only management gets in. Alerts and metrics can be handled by anyone in administration. The other three sections are more technical: use them when support or whoever runs the server asks you to.

## {{ajustes.s_alert_config}}: being warned in time

### Changing a built-in alert

Example: finding out before a project runs out of budget.

1. Open [{{ajustes.s_alert_config}}](app:/settings/alert-config).
2. Find the alert and check that it says {{settings_sections.activa}}.
3. Change the {{settings_sections.umbral}}, for example from 90 to 80.
4. Under {{settings_sections.notificar_a}}, tick who it reaches: management and project managers.

There is no save button: each change is saved when you leave the field. From now on the warning goes out on reaching 80%.

![The alerts and who they notify](captura:admin-sistema-alertas)

### Creating your own alert

1. Under {{settings_sections.reglas_personalizadas}}, press {{settings.nueva_alerta}}.
2. Type a name that makes sense when reading the warning: "Revenue falls below target".
3. Choose the {{settings.metrica}}.
4. Choose the {{settings.condicion}} and type the value, for example less than 50,000.
5. Choose the {{settings_sections.severidad}}: informational, warning or critical.
6. Under {{settings_sections.cooldown_minutos}}, type how long it waits before warning of the same thing again. 1440 is one day.
7. Press {{settings_sections.crear_alerta}}.

It appears in the list with its condition. To remove it, press the trash can.

> [!consejo] Few alerts, well chosen. If twenty arrive a day, nobody reads them.

## {{ajustes.s_metrics}}: measuring what matters to you

A custom metric combines two that already exist. Example: how much you spend for every euro you take in.

1. Open [{{ajustes.s_metrics}}](app:/settings/metrics) and press {{settings.nueva_metrica}}.
2. Type the name, "Cost per euro of revenue".
3. Under {{settings.metrica_a}}, choose cost.
4. Under {{settings_sections.operador}}, choose {{settings_sections.op_divide}}.
5. Under {{settings_sections.tipo_b}}, leave {{settings.otra_metrica}} and, under {{settings_sections.metrica_b}}, choose revenue.
6. Under {{settings_sections.escala}}, type 100 to see it as a percentage.
7. Check the formula in the preview and press {{settings_sections.crear_metrica}}.

You can now choose it when creating an alert: for example, warn if it goes over 80. Choose {{settings_sections.constante}} instead of another metric when you want to compare with a fixed number.

If you delete a metric, the alerts that use it stop working.

A metric already created can be edited: there is no need to delete it to correct the formula.

## {{ajustes.s_runtime_flags}}: the fine settings

Here are the operating values that have no screen of their own, by group. Example: support asks you to change one.

1. Open [{{ajustes.s_runtime_flags}}](app:/settings/runtime-flags) and find the group.
2. Note the value it has now.
3. Type the new one and press {{common.save}} on that same setting.

It applies on the spot, with no restart. If something gets worse, empty the field and save: the installation's value comes back. The ones that say "superadministrator only" can't be changed by you.

Currency, time zone, language and work schedule aren't here, but in [Setting up the company](manual:admin-empresa).

> [!ojo] Change one setting at a time. If you touch several and something fails, you won't know which one it was.

## {{ajustes.s_log_level}}: giving support more clues

The log is the server's diary. If support is investigating a failure, they may ask you to keep more detail.

1. Open [{{ajustes.s_log_level}}](app:/settings/log-level).
2. Under {{settingsadvanced.servidor_fastapi_uvicorn}}, choose DEBUG. The {{settingsadvanced.nivel_actual}} changes right away.
3. Repeat what was failing and note the time.
4. Choose INFO again.

Don't leave DEBUG on: it fills the disk and slows things down. {{settingsadvanced.navegador_react_vite}} does the same only in your browser, and goes back to normal when you reload the page.

## {{ajustes.s_system_state}}: looking without touching

Open [{{ajustes.s_system_state}}](app:/settings/system-state). You can only look: nothing is changed here. It is useful for two things:

- Checking that each company's data is kept separate in the database as well. If a warning appears, tell whoever runs the server.
- Showing support a module's internal data. Press {{settingsadvanced.ver_completo}} to see it in full.

Whoever administers the platform also sees the {{settingsadvanced.crecimiento_titulo}}, with the tables that grow the most. If one goes past the warning size, review how long that data is kept in [Security](manual:admin-seguridad).

## If something doesn't work

| What you see | What to do |
|---|---|
| {{settings_sections.err_nombre_metrica}} | Type the name and choose a metric |
| {{settings_sections.err_selecciona_metrica_b}} | The second metric is missing, or switch to {{settings_sections.constante}} |
| The alert never arrives | Check that it is {{settings_sections.activa}} and that your role appears under {{settings_sections.notificar_a}} |
| The alert arrives non-stop | Raise the {{settings_sections.cooldown_minutos}} |
| {{settingsadvanced.sin_estado_interno_registrado}} | That is normal on a new installation |
