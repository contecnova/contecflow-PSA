---
titulo: 供应商门户
resumen: 提交报告和证据，查看委托给您的工作，并确认您将获得多少付款。
---
## 开始之前

这是供应商使用的页面。由每家公司的联系人使用，并且只显示其自己公司的内容。

访问权限由您在公司内的负责人授予。如果登录后看到 {{proveedores.portal_sin_acceso}}，请联系他。

打开[{{nav.supplier_portal}}](app:/supplier-portal)。以下是各选项卡：

| 选项卡 | 用途 |
|---|---|
| {{proveedores.informes}} | 提交报告，并查看是否已被审核 |
| {{proveedores.tab_paquetes}} | 委托给您的工作 |
| {{proveedores.tab_servicios}} | 您提供的服务，以及是否满足时限 |
| {{proveedores.consumo}} | 您的合同已使用了多少 |
| {{proveedores.estados_de_cuenta}} | 每个期间的已结账汇总 |
| {{demanda.mis_solicitudes}} | 您自己提出的内容 |
| {{aud.ext_autoevaluaciones}} | 要求您填写的问卷 |

## 提交报告

示例：您汇报所承接开发工作的进展。

1. 在 {{proveedores.informes}} 中，点击 {{proveedores.portal_subir_informe}}。
2. 选择 {{proveedores.tipo_de_informe}}。下方会说明其用途。
3. 选择您所说的工作包或服务。
4. 填写日期 {{proveedores.desde}} 和 {{proveedores.hasta}}，如果是进度报告，再填写 {{proveedores.avance_pct}}。
5. 填写 {{proveedores.resumen}}。如果发现交付存在风险，请在 {{proveedores.riesgos}} 中说明。
6. 在 {{proveedores.evidencias}} 中添加文件，或粘贴一个网址到 {{proveedores.evidencia_enlace}}。
7. 点击 {{proveedores.portal_enviar}}。报告会显示为 {{proveedores.informe_estado_submitted}}。

被阅读后，它会变为 {{proveedores.informe_estado_reviewed}}。如果对方留了评论，您会在 {{proveedores.notas_revision}} 中看到。

### 该选哪种类型

| 类型 | 何时使用 |
|---|---|
| {{proveedores.informe_tipo_progress}} | 汇报一项委托工作的进展 |
| {{proveedores.informe_tipo_periodic}} | 汇总某项服务的当月情况 |
| {{proveedores.informe_tipo_service_log}} | 详细列出您做了什么：服务、变更、值班 |
| {{proveedores.informe_tipo_sla_evidence}} | 证明您已满足时限 |

### 更正已提交的报告

在有人审阅之前，点击 {{prov88.corregir}} 进行修改，或点击 {{prov88.retirar}} 撤回。审阅之后就不能再改：请另外提交一份。

## 查看委托给您的工作

在 {{proveedores.tab_paquetes}} 中，每项工作都显示其状态和 {{proveedores.criterios_aceptacion}}。交付之前请先阅读：这就是对方要检查的内容。

您不能自己把工作标记为已验收；由项目经理来做。如果他将其标记为 {{proveedores.paquete_estado_rejected}}，您会看到原因。

## 查看您是否满足时限

1. 打开 {{proveedores.tab_servicios}}。
2. 在对应服务上，点击 {{proveedores.ver_sla}}。
3. 查看您已解决多少工单，以及有多大比例按时响应并按时解决。

> [!importante] 如果您的合同有此约定，违反时限会被扣款，超额达成则会加款。您会在用量中看到 {{proveedores.creditos}} 和 {{proveedores.bonus}}。

## 了解您将收到多少款项

1. 打开 {{proveedores.consumo}} 并选择日期。在 {{proveedores.esperado}} 中是该期间计算出的金额。
2. 公司关闭该期间后，它会出现在 {{proveedores.estados_de_cuenta}} 中。
3. 把该金额与您的发票对比。如果有 {{externos.col_diferencia}}，请在再开一张发票之前，先与您的负责人沟通。

## 回答问卷

1. 打开 {{aud.ext_autoevaluaciones}}，点击您待办的那一份。
2. 作答，并添加对方要求的证明材料。
3. 提交。从此刻起不能再修改。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 发送按钮是灰色的 | 缺少摘要，或没有选择工作包或服务 |
| {{proveedores.portal_solo_lectura}} | 请问您的负责人缺少什么，例如某份文件已过期 |
| {{proveedores.sin_paquetes}} | 您目前没有委托的工作 |
| {{proveedores.portal_sin_consumo}} | 请更改日期；如果仍为空，说明您的合同未启用 |
| {{proveedores.sin_estados}} | 目前还没有关闭任何期间 |
