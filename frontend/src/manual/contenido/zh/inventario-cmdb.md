---
titulo: 系统清单
resumen: 记录有哪些服务器、应用和软件，它们依赖什么，以及存在哪些安全漏洞。
---
## 开始之前

由管理层和项目经理使用。在界面上，清单中的每一项（服务器、应用、数据库）称为 CI，即“配置项”。如果清单保持最新，您几秒钟就能知道故障会影响到谁。

分配给员工的笔记本、手机和许可证见[资产与许可证](manual:activos-y-licencias)。

## 登记配置项

示例：运行 Acme Industries 门户的服务器。

1. 打开[{{nav.cmdb}}](app:/cmdb)，先按名称、编号、主机或 IP 搜索。
2. 如果没有，点击 {{cmdb.new_ci}}。
3. 填写 {{cmdb.ci_name}}，并选择 {{cmdb.ci_type}}、{{cmdb.status}}、{{cmdb.environment}} 和 {{cmdb.criticality}}。根据类型，还会要求填写其他信息。
4. 点击 {{cmdb.create}}。它会获得编号，之后就可以关联工单和变更。

![配置项清单](captura:inventario-cmdb-lista)

点击某个配置项可以打开其详情：数据、依赖关系以及曾经的工单。要修改内容，请点击 {{common.edit}}。

## 说明它依赖什么

1. 在列表中，点击该项的 {{cmdb.relationships}}。
2. 选择 {{cmdb.relation_type}} 和另一个配置项，然后点击 {{cmdb.add_relation}}。

通过 {{cmdb.ver_historial_de_cambios}}，可以看到每项数据是谁在什么时候修改的。

## 了解故障会影响谁

1. 打开 {{sd_mercado.tab_impacto}} 选项卡，搜索该配置项。
2. 查看它出故障时会牵连什么，以及移除它会破坏什么。

如需图形化查看，打开 {{cmdb.tab_topology}}，选择 {{cmdb.central_ci}}，并扩大或缩小 {{cmdb.radio_de_expansion}}。点击图中任意一点可查看其信息。

> [!consejo] 在批准变更之前也请这样做：这样您就知道需要通知哪些客户。

### 如果同一项登记了两次

重复项报告会比较相似的配置项。请打开它们加以确认。由管理层点击 {{soporte88.fusionar}}：工单和关系会转移到保留的配置项，另一个则被停用。此操作无法撤销。

## 管理已安装的软件

1. 在 {{sw.tab_software}} 中，点击 {{sw.nuevo_software}}。填写名称、厂商和负责人。
2. 打开其档案，在 {{sw.versiones}} 中通过 {{sw.version_nueva}} 添加您使用的版本。
3. 在 {{sw.instancias}} 中，说明它安装在哪台机器上。

如果软件已经在资产与许可证中，点击 {{sw.conciliar_activos}}，它们就会自动创建。

### 查找某个软件在哪里

1. 打开 {{sw.tab_donde}}，输入例如“nginx”或“php < 8.2”。
2. 点击 {{sw.buscar}}。系统会列出运行它的机器，以及内含它的软件。

反过来，要查看一台机器上的所有内容，请打开 {{sw.tab_maquina}}。

## 修复漏洞

1. 打开 {{sw.tab_vulns}}。最紧急的在最上面。
2. 点击一条发现。在 {{sw.impacto}} 中可以看到受影响的机器和客户；在 {{sw.corregido_en}} 中是可修复的版本。
3. 在 {{sw.remediar}} 中，选择创建工单还是变更，并创建。它们会保持关联。
4. 如果是误报，请在 {{sw.triaje}} 中标记，并在 {{sw.notas}} 中说明原因。

![按优先级排序的漏洞](captura:inventario-cmdb-vulnerabilidades)

### 如果无法按时修复

在 {{sw.excepcion}} 中，填写 {{sw.motivo}}、在此期间采取的措施，以及 {{sw.caduca}} 日期，然后点击 {{sw.pedir_excepcion}}。由管理层批准。到期后，该发现会重新变为未解决。

该发现项中的机器、服务和客户，点击即可打开。如果已有工单，也可以点击打开。

## 查看支持坐席的工作

打开[{{nav.agent_dashboard}}](app:/agent-dashboard)，选择人员和 {{agent_dashboard.period}}。您会看到其未解决和已解决的工单、平均时间、达标的时限，以及客户对其的评价。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{cmdb.no_match}} | 点击 {{cmdb.clear}}，减少筛选条件再搜索 |
| {{sw.sin_hallazgos}} | 没有已知漏洞，或管理层尚未启用预警来源 |
| 某条发现显示 {{sw.posible}} | 不清楚实际安装的确切版本：请核实后确认或忽略 |
| {{sw.sin_duplicados}} | 没有需要合并的内容：每个软件只出现一次 |
| 看不到 {{cmdb.tab_agents}} 和 {{sd_mercado.tab_descubrimiento}} | 它们自动填充清单，只有管理层可以操作 |
