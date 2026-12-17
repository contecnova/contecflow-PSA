---
titulo: 需求申请
resumen: 通过表单向公司提出请求，跟踪其所处阶段，并对轮到您处理的申请作出决定。
---
## 开始之前

申请是需要有人先研究、然后才能去做的请求：改进、采购、权限，或一个项目创意。每种类型都有自己的表单和阶段，由管理层在[设置 › 需求流程](app:/settings/demanda)中准备。

如果是故障或疑问，最好在[服务台](app:/service-desk)中提交工单。

## 提出请求

Luis 想建议让 Acme Industries 的订单自动进入系统。

1. 打开[需求](app:/demand)，点击 {{demanda.nueva_solicitud}}。
2. 选择 {{demanda.tipo}}。表单会随您的选择而变化。
3. 填写一个一看就懂的 {{demanda.campo_titulo}}：“Acme 订单自动化”。
4. 如果询问 {{demanda.sobre_que}}，请选择：某个项目、某项服务，或没有特定对象。
5. 填写带星号的字段。
6. 点击 {{demanda.enviar}}。

页面显示 {{demanda.enviada}} 提示，您的请求会连同编号出现在 {{demanda.mis_solicitudes}} 中。

![新需求的表单](captura:solicitudes-nueva)

> [!consejo] 如果缺少某项信息，请点击 {{demanda.guardar_borrador}}。在您提交之前，没有人能看到它。

## 跟踪您的申请

1. 在 {{demanda.mis_solicitudes}} 中，点击编号或标题。
2. 查看 {{demanda.fases}}：{{demanda.fase_actual}} 会突出显示，并说明由谁来决定。
3. 在 {{demanda.tab_comentarios}} 中，您可以提问或补充信息。

| 状态 | 含义 |
|---|---|
| {{demanda.estado_draft}} | 您还没有提交 |
| {{demanda.estado_in_progress}} | 正在依次经过各阶段 |
| {{demanda.estado_pending_info}} | 对方向您要了信息：轮到您处理 |
| {{demanda.estado_approved}} | 已获同意 |
| {{demanda.estado_rejected}} | 被拒绝。原因已写明 |
| {{demanda.estado_done}} | 已批准并投入实施 |

如果您不再需要它，请打开，点击 {{demanda.retirar}} 并写明原因。您只能撤回自己的申请。

点击上方的数字可以筛选列表。

## 在被要求补充信息时答复

1. 打开处于 {{demanda.estado_pending_info}} 状态的申请，阅读对方的要求。
2. 填写 {{demanda.tab_ficha}} 并点击 {{demanda.guardar_ficha}}，或在 {{demanda.tab_comentarios}} 中通过 {{demanda.enviar_comentario}} 答复。

## 对申请作出决定

Ana 需要研究 Luis 的请求。

1. 在[需求](app:/demand)中勾选 {{demanda.pendientes_para_mi}}，只看等待您决定的申请。
2. 打开申请，阅读 {{demanda.tab_ficha}}。如果您所在的阶段要求填写数据，请填写并点击 {{demanda.guardar_ficha}}。
3. 使用该阶段的按钮作出决定：

| 按钮 | 用途 |
|---|---|
| {{demanda.dec_approve}} 或 {{demanda.dec_complete}} | 进入下一阶段 |
| {{demanda.dec_request_info}} | 退回给申请人，请其说明情况 |
| {{demanda.dec_return}} | 退回到之前的阶段 |
| {{demanda.dec_hold}} | 暂时搁置 |
| {{demanda.dec_reject}} | 到此结束 |

拒绝、退回或索取信息时，必须填写 {{demanda.justificacion}}。完成后会显示 {{demanda.decision_registrada}}，该申请不再出现在您的待处理中。

> [!importante] 没有人能决定自己提出的申请。如果申请是您的，需要由其他人处理。

## 投入实施

**由管理层和项目经理操作。** 申请获批后，{{demanda.tab_ejecutar}} 选项卡会把它转为实际工作：新项目，或其流程允许的其他内容。如果流程在批准时已经把它送往某处，例如项目组合，则无需再做任何事，该选项卡也不允许重复操作。完整示例见[从创意到项目](manual:flujo-idea-a-proyecto)。

已创建的内容会以链接形式显示在申请中：点击即可打开项目或任务。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 没有出现任何申请类型 | 管理层尚未准备。请向他们提出 |
| {{demanda.faltan_para_enviar}} | 找出带星号的字段。在此期间，您可以保存草稿 |
| 没有决定按钮 | 该阶段不归您处理，或者申请是您自己的 |
| {{demanda.sin_solicitudes}}，但您知道确实有 | 清除状态、阶段和类型的筛选条件 |
