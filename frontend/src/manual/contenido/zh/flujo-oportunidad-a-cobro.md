---
titulo: 从商机到收款
resumen: 一笔销售的完整过程，附有可在演示环境中重复操作的示例。
---
## 示例

Acme Industries 想要一个销售门户，按小时付费，每小时 80 €。我们将把这笔销售从首次接触一直做到款项到账。

| 人员 | 角色 | 工作内容 |
|---|---|---|
| Ana Torres | 项目经理 | 销售、建立项目、审批工时、开票并登记收款 |
| Luis Vega | 开发人员 | 完成工作并登记工时 |

> [!consejo] 您可以使用演示用户跟着操作。请修改项目名称，以便认出自己的项目。

## 1. 登记商机

**由 Ana 操作。**

1. 打开[销售管道](app:/pipeline)，点击 {{pipeline.new_opportunity}}。
2. 填写 {{pipeline.opportunity_name}}：“B2B 销售门户”。
3. 在 {{pipeline.cliente_existente}} 中选择 Acme Industries。如果是新客户，保持该列表不变，在 {{pipeline.client_name}} 中填写客户名称。
4. 填写 {{pipeline.value}}（12000）和 {{pipeline.probability}}（60）。
5. 在 {{pipeline.tipo_de_contrato}} 中选择 {{pipeline.contrato_time_material}}，并在 {{pipeline.tarifa_hora}} 中填写 80。
6. 点击 {{pagina_pipe.crear_oportunidad}}。

![准备创建的商机](captura:oportunidad-nueva)

商机会带着编号出现在漏斗的第一列。随着销售推进，可在其卡片上更改阶段。

![销售漏斗中的商机](captura:oportunidad-embudo)

## 2. 赢得商机并创建项目

客户同意后，无需重新填写任何内容：商机会直接转换为项目。

1. 在卡片上点击眼睛图标，打开详情。
2. 点击 {{pagina_pipe.convertir_a_proyecto}} 并确认。

商机变为 {{pipeline.stage_won}}，详情中会显示新项目的编号。每个商机只能转换一次。

![已创建项目的商机详情](captura:oportunidad-convertida)

## 3. 组建团队并激活项目

1. 打开[项目](app:/projects)，点击项目名称。
2. 在 {{proyectos_ui.tab_equipo}} 中点击 {{proyectos_ui.anadir_miembro}}，选择 Luis Vega，然后点击 {{proyectos_ui.confirmar_asignacion}}。
3. 点击 {{proyectos_ui.editar_proyecto}}，将 {{proyectos_ui.col_estado}} 改为 {{proyectos_ui.estado_active}}，然后点击 {{projects.btn_save}}。

![Luis 即将加入团队](captura:proyecto-equipo)

> [!importante] 缺少这两步，Luis 就无法登记工时：项目创建时处于规划阶段，且没有团队成员。

## 4. 登记合同

1. 打开[合同](app:/contracts)，点击 {{contracts.new_contract}}。
2. 填写名称，选择项目和客户。
3. 类型保持按工时计费，将 {{contractspage.campo_estado}} 设为有效，并填写费率：80。
4. 点击 {{contractspage.crear_contrato}}。日期为选填，可以稍后补充。

![按小时计费的合同](captura:contrato-nuevo)

## 5. 登记工时

**由 Luis 操作。** 他在项目上登记 2 小时并提交整周工时。详细步骤见[登记工时](manual:registrar-horas)。

## 6. 审批工时

**由 Ana 操作。** 工时必须由本人以外的人审批后才能开票。

1. 打开[工时 › 周](app:/timesheets)，进入待审批选项卡。
2. 在 Luis 所在行点击 {{timesheets.revisar}}。
3. 核对工时后点击 {{timesheets.approve}}。如有问题，填写备注并点击 {{timesheets.rechazar}}：该周会退回给 Luis 更正。

![审核 Luis 的一周](captura:horas-revisar)

## 7. 创建并发送发票

1. 打开[发票](app:/invoices)，点击 {{invoices.new_invoice}}。
2. 选择项目和期间，点击 {{invoices.generate_lines}}。系统会列出尚未开票的已审批工时及其费率。
3. 核对客户、税费和日期，点击 {{invoices.create_invoice}}。发票处于 {{invoices.status_draft}} 状态：仍可更正。
4. 确认无误后，在该行点击 {{invoices.send}}。状态变为 {{invoices.status_sent}}，此后不能再修改。

![包含 Luis 工时的发票](captura:factura-nueva)

> [!consejo] 同一笔工时不能重复开票：再次为同一期间生成明细时，它们不会再出现。

## 8. 登记收款

1. 点击发票编号将其打开。
2. 在 {{cobros.titulo}} 中点击 {{cobros.registrar}}。建议金额为尚未收到的款项；如果只收到一部分，请修改金额。
3. 选择 {{cobros.medio}}，填写银行 {{cobros.referencia}}，然后点击 {{cobros.guardar}}。

款项全部收齐后，发票变为 {{invoices.status_paid}}。如果只收到一部分，其余部分仍为待收。

![登记收款](captura:factura-cobro)

## 检查结果

- 商机已赢得，并与其项目关联。
- Luis 的工时已审批并已开票。
- 发票已付清，待收金额为零。

## 常见问题

### 生成发票时没有工时

通常是因为工时尚未审批、未标记为可计费，或不在所选期间内。

### 每一步由谁操作？

销售、合同和发票由有财务权限的人操作，即管理层和项目经理。每个人登记自己的工时，任何人都不能审批自己的工时。
