---
titulo: 内部客户
resumen: 把公司内部的部门当作客户来对待，包括其成本、预算和结算。
---
## 开始之前

由管理层和项目经理使用。开具、作废和导出结算仅限管理层。

内部单位是指从您的团队获得工作成果的部门、区域或集团公司。其员工可在[我的部门](manual:mi-departamento)中跟踪其项目和请求。

## 创建单位

1. 打开[{{nav.clients}}](app:/clients)，点击 {{clients.new_client}}。
2. 在 {{internos.campo_tipo}} 中，选择 {{internos.tipo_interno}}。
3. 填写名称，并选择 {{internos.campo_departamento}}、{{internos.campo_centro_coste}} 和 {{internos.campo_responsable}}。凭这些信息可以判断哪些人属于该单位。
4. 选择 {{internos.campo_modo}}（见下表）和 {{internos.campo_metodo}}。
5. 点击 {{internos.crear_unidad}}。

| 模式 | 成本如何处理 |
|---|---|
| {{internos.modo_showback}} | 向该单位展示，但不收费 |
| {{internos.modo_chargeback}} | 每月在会计中向其计费 |
| {{internos.modo_intercompania}} | 集团公司之间的结算 |

> [!importante] 如果要对成本计费，请填写 {{internos.campo_cuenta_erp}}：没有它，结算无法导出。

## 查看每个单位的成本

1. 打开[{{nav.internal_clients}}](app:/internal-clients)。{{internos.tab_cuadro}} 对比所有单位的预算和实际支出。
2. 如果想回顾往年，请更改 {{internos.anio}}。
3. 点击某个单位打开其档案：其人员、资金花在了哪里、其应用，以及支持是否及时。

![内部单位的成本与预算](captura:clientes-internos-cuadro)

### 更正哪些人属于该单位

人员会根据其部门、区域或成本中心自动归入。如果某人还有特殊角色（例如负责签收交付物的人），请在 {{internos.persona}} 和 {{internos.designacion}} 中选择，然后点击 {{internos.designar}}。

在详情中，每项项目成本都会链接到对应的项目。

## 出具当月结算

1. 在 {{internos.tab_cargos}} 中，点击 {{internos.generar_borrador}}。
2. 选择单位和月份，然后点击 {{internos.generar}}。
3. 打开该结算，查看其 {{internos.lineas}}。
4. 管理层点击 {{internos.accion_issue}}。该结算会获得编号。

如果提示 {{internos.excede_presupuesto}}，则状态为 {{internos.cargo_estado_por_aprobar}}：必须由与生成者不同的人，附上说明后作出决定。

![按单位和月份的内部结算](captura:clientes-internos-cargos)

### 转入会计

1. 点击 {{internos.exportar_legible}} 并检查文件。此操作不会改变任何内容。
2. 点击 {{internos.exportar_csv}}，下载用于导入会计的文件。结算会变为 {{internos.cargo_estado_exportado}}。

## 衡量项目是否值得

1. 在 {{internos.tab_beneficios}} 中，选择项目。
2. 点击 {{internos.nuevo_beneficio}}。填写改善了什么、{{internos.linea_base}}（之前的状态）、{{internos.objetivo}}，以及由谁负责实现。
3. 点击 {{common.save}}。有数据后，编辑它并填写 {{internos.real}} 值：{{internos.consecucion}} 会自动计算。

使用情况另行处理：在单位的档案中，{{internos.adopcion}} 记录了计划的行动及其覆盖了多少人。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{internos.sin_unidades}} | 在客户页面创建该单位，类型选内部 |
| {{internos.sin_personas}} | 补全该单位以及人员档案中的部门、区域或成本中心 |
| 草稿中出现 {{internos.sin_lineas}} | 该月没有以该单位名义产生的成本：请确认其项目以它为客户 |
| 无法批准结算 | 由您生成：需要由另一个人来批准 |
| 某笔结算无法导出 | 该单位缺少 {{internos.campo_cuenta_erp}} |
