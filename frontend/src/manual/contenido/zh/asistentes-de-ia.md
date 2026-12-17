---
titulo: 人工智能助手
resumen: 用自己的话向 NexusAgent 提出需求，并让 NexusOracle 提醒您哪些项目、期限和人员存在风险。
---
## 开始之前

- 由管理层和项目经理使用。
- NexusAgent 需要先登记一个人工智能提供商。由管理员在[AI 与语言](manual:admin-ia-e-idiomas)中完成。
- NexusOracle 不需要：它依据对你们数据的规则工作。

| 您想要 | 使用 |
|---|---|
| 让它总结或查找内容，或创建一项任务 | [NexusAgent](app:/nexus-agent) |
| 了解本周可能出什么问题 | [NexusOracle](app:/oracle) |
| 获取带有来源的准确数字 | [向数据提问](manual:preguntar-y-metricas) |

## 请它做总结

Ana 十分钟后要开会，想了解各项目的进展。

1. 打开[NexusAgent](app:/nexus-agent)。
2. 在 {{nexusagent.instruccion}} 中输入：“列出已逾期的任务，并告诉我哪些项目有风险”。您也可以点击某个 {{nexusagent.ejemplos}}。
3. 不要勾选 {{nexusagent.permitir_escritura}}：我们只需要读取。
4. 点击 {{nexusagent.ejecutar}}。

回答会逐步写出。下方会显示它执行的步骤，方便您看到每条信息的出处。它只能看到您有权查看的内容。

![NexusAgent，等待输入指令](captura:asistentes-de-ia-nexus)

> [!importante] 人工智能会出错。在做决定或发给客户之前，请先核对数据。

## 请它做某件事

1. 勾选 {{nexusagent.permitir_escritura}}。
2. 把指令写完整：“在 B2B 销售门户项目中创建一项任务“最终检查”，优先级为高”。
3. 点击 {{nexusagent.ejecutar}}。助手会准备好操作，但不会执行。
4. 在 {{nexusagent.aprobacion_titulo}} 中查看 {{nexusagent.aprobacion_argumentos}}。这正是将要保存的内容。
5. 如果没问题，点击 {{nexusagent.aprobacion_aprobar}} 并确认。否则点击 {{nexusagent.aprobacion_rechazar}}。

会显示 {{nexusagent.aprobacion_aprobada}}，任务已在项目中。它记在您的名下：因为是您批准的。

### 如何把需求说清楚

- 说明项目、人员和日期。“Acme 的项目”可能是你们三个项目中的任何一个。
- 每次只做一件事。如果需要三项任务，请先检查第一项，再提出其他的。
- 不要粘贴密码，或不必要的个人数据。

### 回到以前的回答

在 {{nexusagent.historial_de_ejecuciones}} 中有您的请求及其结果。点击其中一条即可打开。

如果答复不够详细，请打开某个步骤：其中会显示它找到的全部内容。

## 了解可能出什么问题

1. 打开[NexusOracle](app:/oracle)并点击 {{pagina_orcl.ejecutar_analisis}}。
2. 先看 {{pagina_orcl.critico}} 级别的提醒。
3. 在每条提醒中查看概率以及建议采取的措施。
4. 采取行动：与相关人员沟通、调整日期，或创建任务。
5. 点击 {{pagina_orcl.reconocer}}，让其他人知道有人在处理。

| 提醒 | 含义 |
|---|---|
| {{pagina_orcl.retraso_en_proyecto}} | 无法按期完成 |
| {{pagina_orcl.incumplimiento_sla}} | 某个工单将超出承诺期限 |
| {{pagina_orcl.riesgo_de_burnout}} | 某人的工作量过大 |
| {{pagina_orcl.exceso_de_presupuesto}} | 成本超前于已完成的工作 |
| {{pagina_orcl.falta_de_recursos}} | 人手不足以完成计划 |

确认提醒并不会解决原因：如果问题仍然存在，下次分析时还会再次出现。

每条预警中的项目、人员或工单名称都是链接。上方的数字可以筛选列表。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{nexusagent.configura_proveedores}} | 尚未登记提供商。如果您不是公司管理员，请提出申请 |
| {{nexusagent.error_agente}} | 稍等片刻后重试。如果仍然出现，请通知管理员：可能是提供商的密钥已过期 |
| 提示模块已关闭，或已达到支出上限 | 由管理员在[AI 与语言](manual:admin-ia-e-idiomas)中决定 |
| 没有创建您要求的内容 | 勾选 {{nexusagent.permitir_escritura}}，并批准待处理的步骤 |
| {{oracle.sin_predicciones_disponibles}} | 点击 {{pagina_orcl.ejecutar_analisis}}。数据较少时，可能没有需要提醒的内容 |
