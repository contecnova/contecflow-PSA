---
titulo: 监控并调整系统
resumen: 警报、自定义指标、运行参数、日志详情和内部状态。
---
## 开始之前

只有管理层可以进入。警报和指标可以由任何管理人员负责。其余三个部分技术性更强：只有在技术支持或负责服务器的人要求时才使用。

## {{ajustes.s_alert_config}}：及时得到通知

### 修改内置警报

示例：在项目预算用完之前就得到提醒。

1. 打开[{{ajustes.s_alert_config}}](app:/settings/alert-config)。
2. 找到该警报，确认显示为 {{settings_sections.activa}}。
3. 修改 {{settings_sections.umbral}}，例如从 90 改为 80。
4. 在 {{settings_sections.notificar_a}} 中勾选通知谁：管理层和项目经理。

没有保存按钮：每项更改在离开输入框时保存。从现在起，达到 80% 时就会发出提醒。

![警报及其通知对象](captura:admin-sistema-alertas)

### 创建您自己的警报

1. 在 {{settings_sections.reglas_personalizadas}} 中点击 {{settings.nueva_alerta}}。
2. 填写一个读到提醒时能看懂的名称：“收入低于目标”。
3. 选择 {{settings.metrica}}。
4. 选择 {{settings.condicion}} 并填写数值，例如小于 50,000。
5. 选择 {{settings_sections.severidad}}：提示、警告或严重。
6. 在 {{settings_sections.cooldown_minutos}} 中填写同一件事再次提醒前等待多久。1440 即一天。
7. 点击 {{settings_sections.crear_alerta}}。

它会连同条件出现在列表中。要删除它，请点击垃圾桶。

> [!consejo] 警报要少而精。如果每天收到二十条，就没有人会去看。

## {{ajustes.s_metrics}}：衡量您关心的内容

自定义指标由两个已有指标组合而成。示例：每收入一欧元，您花费多少。

1. 打开[{{ajustes.s_metrics}}](app:/settings/metrics)并点击 {{settings.nueva_metrica}}。
2. 填写名称：“每欧元收入的成本”。
3. 在 {{settings.metrica_a}} 中选择成本。
4. 在 {{settings_sections.operador}} 中选择 {{settings_sections.op_divide}}。
5. 在 {{settings_sections.tipo_b}} 中保持 {{settings.otra_metrica}}，并在 {{settings_sections.metrica_b}} 中选择收入。
6. 在 {{settings_sections.escala}} 中填写 100，以百分比显示。
7. 核对预览中的公式并点击 {{settings_sections.crear_metrica}}。

现在可以在创建警报时选用它：例如，超过 80 时提醒。如果想与固定数字比较，请选择 {{settings_sections.constante}}，而不是另一个指标。

如果删除某个指标，使用它的警报将停止工作。

已创建的指标可以编辑：无需为了更正公式而将其删除。

## {{ajustes.s_runtime_flags}}：精细设置

这里按分组列出了没有独立页面的运行参数。示例：技术支持请您修改其中一项。

1. 打开[{{ajustes.s_runtime_flags}}](app:/settings/runtime-flags)并找到对应分组。
2. 记下它当前的值。
3. 填写新值，并在该设置上点击 {{common.save}}。

它会立即生效，无需重启。如果情况变糟，清空该字段并保存：会恢复为安装时的值。标有“仅超级管理员”的项，您无法更改。

币种、时区、语言和工作时长不在这里，而在[配置公司](manual:admin-empresa)中。

> [!ojo] 每次只改一项设置。如果同时改了多项而出了问题，您将不知道是哪一项造成的。

## {{ajustes.s_log_level}}：给技术支持提供更多线索

日志是服务器的日记。如果技术支持在排查故障，可能会请您记录更多细节。

1. 打开[{{ajustes.s_log_level}}](app:/settings/log-level)。
2. 在 {{settingsadvanced.servidor_fastapi_uvicorn}} 中选择 DEBUG。{{settingsadvanced.nivel_actual}} 会立即变化。
3. 重复之前出错的操作，并记下时间。
4. 再次选择 INFO。

不要一直保持 DEBUG：它会占满磁盘并拖慢速度。{{settingsadvanced.navegador_react_vite}} 的作用相同，但仅限您的浏览器，刷新页面后恢复正常。

## {{ajustes.s_system_state}}：只看不改

打开[{{ajustes.s_system_state}}](app:/settings/system-state)。此处只能查看，不能修改。它有两个用途：

- 确认每家公司的数据在数据库中也是相互隔离的。如果出现警告，请通知负责服务器的人。
- 向技术支持展示某个模块的内部数据。点击 {{settingsadvanced.ver_completo}} 可查看全部内容。

平台管理员还能看到 {{settingsadvanced.crecimiento_titulo}}，其中列出增长最快的表。如果某张表超过了提醒大小，建议在[安全](manual:admin-seguridad)中检查这些数据的保存期限。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{settings_sections.err_nombre_metrica}} | 填写名称并选择一个指标 |
| {{settings_sections.err_selecciona_metrica_b}} | 缺少第二个指标，或切换为 {{settings_sections.constante}} |
| 警报始终没有发送 | 确认它处于 {{settings_sections.activa}} 状态，并且您的角色出现在 {{settings_sections.notificar_a}} 中 |
| 警报不停地发送 | 调高 {{settings_sections.cooldown_minutos}} |
| {{settingsadvanced.sin_estado_interno_registrado}} | 新安装时这是正常的 |
