---
titulo: 电子签名
resumen: 申请对文档签名，跟踪谁已签署，并撤销不再需要的申请。
---
## 开始之前

申请和撤销签名由管理层负责。项目经理可以进入此页面，但只能看到属于自己的申请。

根据贵公司购买的服务，有两种签署方式：

| 方式 | 工作原理 |
|---|---|
| 使用签名服务 | 文档通过邮件发送，每个人在线签署 |
| {{pagina_esign.manual}} | 在线下签署，例如在纸上，然后在这里记录谁已经签了 |

页面顶部会显示已连接哪些服务。它们在“设置”中配置。

文档必须事先已在[文档](app:/documents)中。如果不在，请先上传：具体方法见[文档、Wiki 与搜索](manual:documentos-y-wiki)。

## 申请签名

需要签署与 Acme Industries 的维护合同。先由 Ana Torres 签，再由 Acme 的总监签。

1. 打开[电子签名](app:/esign)，点击 {{esign.nueva_solicitud}}。
2. 在 {{esign.document}} 中选择该合同。
3. 填写 {{esign.subject}}：“Acme 维护合同”。
4. 选择 {{esign.provider}}。如果没有连接任何服务，请保持手动选项。
5. 在 {{esign.valid_days}} 中填写签署期限的天数，范围为 1 到 30。
6. 填写 Ana 的姓名和邮箱，顺序为 1。
7. 点击 {{esign.add_signer}}，填写 Acme 总监的信息，顺序为 2。
8. 点击 {{esign.request_signature}}。

该申请会排在列表的第一位，并显示已有多少人签署以及何时到期。

![申请文档签名](captura:firma-electronica-nueva)

> [!importante] 发送前请仔细核对邮箱。如果填错一个，文档就会发给别人。

## 了解还有谁没签

1. 在列表中找到该申请。签署人一列显示进度。
2. 点击主题，逐人查看。

| 状态 | 含义 |
|---|---|
| {{esign.status_draft}} | 尚未发送给任何人。手动签署时这是正常状态 |
| {{esign.status_sent}} | 签署人已收到邮件 |
| {{esign.status_delivered}} | 他们已收到，但仍缺少某些签名 |
| {{esign.status_completed}} | 所有人都已签署 |
| {{esign.status_declined}} | 有人不愿签署 |
| {{esign.status_voided}} | 由你们自己撤销 |

![签名申请](captura:firma-electronica-lista)

点击上方的某个数字，只保留该状态的请求；点击 {{esign.ver_todas}} 返回。在请求中还可以打开要签署的文件。

## 记录纸质签名

**仅限手动签署。**

1. 把已签署的文档保存到[文档](app:/documents)中。
2. 在[电子签名](app:/esign)中点击该申请的主题。
3. 找到相应的人，点击 {{pagina_esign.marcar_firmado}}。
4. 每个人签署后，依次重复此操作。

收到最后一个签名时，申请变为 {{esign.status_completed}}。

> [!ojo] 只有在您亲眼看到已签署的文档后，才可标记签名。系统会记录是您登记的，并附上日期和时间。

## 撤销申请

Acme 要求修改一项条款，因此该合同不能用了。

1. 在该申请所在行点击 {{pagina_esign.anular}} 并确认。
2. 上传修改后的合同版本。
3. 用该文档创建新的申请。

已撤销的申请无法恢复，也不能再接受签名。已完成的申请不能撤销。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{esign.sin_proveedor_configurado}} | 您可以使用手动签署，或在“设置”中连接一项服务 |
| 没有申请签名的按钮 | 只有管理层才有。请把文档和邮箱交给他们 |
| 列表中没有该文档 | 请先把它上传到[文档](app:/documents) |
| 无法发送申请 | 缺少文档、主题，或某位签署人的邮箱 |
| 某位签署人什么也没收到 | 手动签署不会发送邮件。如果使用服务，请让对方查看垃圾邮件 |
| 日期被高亮显示 | 期限已过。请撤销后重新创建 |
