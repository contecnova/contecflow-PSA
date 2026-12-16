---
titulo: 月度关账
resumen: 工时完整、已审批并已开票，收款已登记，并关闭月份，使过去的数据不再被更改。
---
## 示例

今天是 12 月 1 日，需要关闭 11 月。完成后，11 月的工时已审批并已开票，收款已登记，数字不会再变动。

| 人员 | 角色 | 工作内容 |
|---|---|---|
| Luis Vega | 开发人员 | 补全并提交其每周工时 |
| Ana Torres | 项目经理 | 审批、开票、登记收款并关账 |
| 管理层 | 管理公司 | 必要时批准重新开启 |

顺序很重要：每一步都需要上一步已完成。

| 何时 | 做什么 |
|---|---|
| 当月最后一天 | 所有人提交工时和费用 |
| 第 1 天 | 审批 |
| 第 2、3 天 | 开票 |
| 第 4 天 | 复核收款 |
| 第 5 天 | 关账 |

这些日期仅供参考。请自行选定，并每个月保持一致。

## 1. 补全工时

**由 Luis 操作**，整个团队也一样。

1. 打开[工时](app:/time)，进入 {{time_page.tab_week}} 选项卡。
2. 检查 11 月是否缺少哪一天。
3. 在每个待办的周上点击 {{timesheets.enviar}}。状态变为 {{timesheets.submitted}}。

11 月的费用也在此时提交：[从费用到报销](manual:flujo-gasto-a-reembolso)。

## 2. 查看谁还没提交

**由 Ana 操作。**

1. 打开[工时 › 周](app:/timesheets)，进入 {{timesheets.tab_equipo}} 选项卡。
2. 在 {{timesheets.equipo_desde}} 和 {{timesheets.equipo_hasta}} 中填写 11 月的日期。
3. 按 {{timesheets.estado_borrador}} 筛选。这些是还没有人提交的周：请提醒相关人员。

> [!importante] 某一周什么都没记录的人，可能不会出现在列表中。请与您团队的人员名单对照。

## 3. 审批工时

**由 Ana 操作。** 没有人审批自己的工时。

1. 打开待审批选项卡，在 Luis 所在行点击 {{timesheets.revisar}}。
2. 核对工时是否在其项目中，以及可计费的是否已标记。
3. 点击 {{timesheets.approve}}。如果有问题，填写备注并点击 {{timesheets.rechazar}}：Luis 更正后重新提交。
4. 重复，直到 11 月没有任何待审批的内容。

同时审批费用。未审批的工时不会进入发票。

## 4. 开票

**由 Ana 操作**，逐个项目进行。

1. 打开[{{nav.invoices}}](app:/invoices)，点击 {{invoices.new_invoice}}。
2. 选择项目，期间填 11 月 1 日至 30 日，然后点击 {{invoices.generate_lines}}。
3. 核对明细行、税费和到期日，然后点击 {{invoices.create_invoice}}。状态为 {{invoices.status_draft}}。
4. 确认无误后，点击 {{invoices.send}}，下载文档并交给客户。
5. 如果有按阶段收款的项目，打开[{{nav.milestone_billing}}](app:/milestone-billing)，为已批准的里程碑生成发票。

更详细的说明见[发票与收款](manual:facturas-y-cobros)。

> [!consejo] 完成后，在每个项目上针对 11 月再点击一次 {{invoices.generate_lines}}。如果没有任何内容出现，说明没有遗漏已审批但未开票的工时。

## 5. 更新收款

**由 Ana 操作**，对照银行对账单。

1. 打开每张已收款的发票，在 {{cobros.titulo}} 中点击 {{cobros.registrar}}。
2. 核对金额和日期，抄下 {{cobros.referencia}}，然后点击 {{cobros.guardar}}。
3. 对已在对账单上核实的款项点击 {{cobros.conciliar}}。
4. 查看状态为 {{invoices.status_overdue}} 的发票并催收。

## 6. 复核数字

**由 Ana 操作。** 这是无需申请权限即可更正的最后机会。

1. 打开[{{nav.profitability}}](app:/profitability)，查找利润率异常的项目。通常是费率有误，或工时记到了其他项目。
2. 在继续之前，更正需要更正的内容。

## 7. 关闭月份

**由 Ana 操作。** 管理层和人力资源也可以。

1. 打开[{{ajustes.s_cierre_de_periodos}}](app:/settings/cierre-de-periodos)。
2. 在 {{cierre.cerrar_titulo}} 中，于 {{cierre.col_ambito}} 选择 {{cierre.ambito_imputaciones}}，于 {{cierre.col_periodo}} 选择 11 月。
3. 点击 {{cierre.cerrar}}。它会出现在 {{cierre.cerrados}} 中，并带有您的姓名。
4. 对 {{cierre.ambito_gastos}} 和 {{cierre.ambito_facturas}} 重复操作。
5. 如果你们使用收入确认，还要关闭 {{cierre.ambito_ingresos}}。

从现在起，任何人都不能添加、修改或删除 11 月的任何内容。但仍可以登记其发票的收款。

## 检查结果

- 11 月没有任何未审批的周。
- 11 月的所有发票均已发送。
- 收款与银行对得上。
- 11 月的工时、费用和发票都出现在 {{cierre.cerrados}} 中。

## 常见问题

### 月份已关账后发现了错误

1. 在该月所在行，点击 {{cierre.pedir_reapertura}}，并说明 {{cierre.motivo}}。
2. 由不是您本人的管理层人员点击 {{cierre.aprobar}}。
3. 更正错误，然后重新关闭该月。

如果三天内没有人答复，该申请会过期，需要重新提出。

### Luis 忘了记录某一天

月份关账后他无法再记录。要么重新开启，要么保持现状。因此关账前最好提醒所有人。

### 无法关账

您选择的是尚未开始的月份，或者它已经关闭：请在 {{cierre.cerrados}} 中查找。如果选择当前月份，系统会提示它尚未结束，并要求您确认：只有在确实没有需要记录的内容时才关闭。

### 必须一次性全部关闭吗？

不必。可以先关闭工时，避免被人改动，而让发票再开放几天。
