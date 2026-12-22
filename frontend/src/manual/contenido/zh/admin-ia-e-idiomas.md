---
titulo: 人工智能与语言
resumen: 选择公司使用哪种人工智能、用于什么以及用到什么程度，并配置语言、翻译、分配和会议。
---
## 开始之前

由管理层操作。自动分配，人力资源也可以操作。

应用本身不自带任何人工智能，也不强制您使用：由您选择。它可以是互联网服务，按使用量付费并需要密钥；也可以是安装在你们自己服务器上的，数据不会外传。没有人工智能，其他功能照常运行。

> [!importante] 发送给外部服务的内容会离开公司。在开启之前，请与负责数据保护的人一起核查数据处理合同。

## {{ajustes.s_ai_hub}}：登记第一个

1. 打开[{{ajustes.s_ai_hub}}](app:/settings/ai-hub)并点击 {{ai.add_provider}}。
2. 选择 {{ai.provider}}。页面会告诉您到哪里获取密钥。
3. 粘贴 {{aihub.api_key}}。安装在你们服务器上的需要填写地址。
4. 点击 {{aihub.discover_models}}，并在 {{ai.default_model}} 中选择一个。
5. 点击 {{aihub.test_without_saving}}。如果有响应，勾选 {{ai.set_global_default}} 并保存。

它会出现在 {{ai.providers}} 中，助手开始工作。密钥之后不会再显示。

![人工智能提供商](captura:admin-ia-e-idiomas-proveedores)

### 为不同的用途使用不同的提供商

在 {{aihub.tab_routing}} 中，为每个功能选择提供商和模型：用便宜的来分类工单，用更好的来撰写文字。保持默认的功能使用主提供商。如果所选的失败，会尝试下一个。

### 监控支出

在 {{ai.usage}} 中可以看到调用次数和费用。上方显示今天已花费的金额和上限。达到上限后，人工智能会暂停到次日，其余功能继续运行。上限在[{{ajustes.s_runtime_flags}}](app:/settings/runtime-flags)的 AI 分组中设置。

### 规定哪些内容不得外传

在 {{aihub.tab_governance}} 中点击 {{aihub.nueva_politica}}。选择需要检测的个人数据、隐藏方式以及禁用词。策略可以编辑或停用，但不能删除。

## {{ajustes.s_ai_governance}}：开启了什么

示例：您不希望它分析合同。

1. 打开[{{ajustes.s_ai_governance}}](app:/settings/ai-governance)，进入 {{governance.tab_modules}} 选项卡。
2. 关闭 {{governance.contract_intelligence_label}}。

它会立即对所有人停止工作。在 {{governance.tab_usage}} 和 {{governance.tab_audit}} 中可以看到使用了什么以及是谁请求的。

### 更改助手的回答方式

1. 在 {{governance.tab_instrucciones}} 中点击 {{governance.instrucciones_nueva}}。
2. 写明助手应遵循的语气和规则。请不要删除花括号中的部分：数据会填入那里。
3. 点击 {{governance.guardar_como_version}}。

如果效果不理想，请在较早的版本上点击 {{governance.instrucciones_usar}}。在 {{governance.tab_paquetes}} 中登记公司承诺执行的控制措施；勾选它们不会更改任何设置。

## {{ajustes.s_idiomas}}

人员使用西班牙语、英语或中文工作；客户门户支持更多语言。在[{{ajustes.s_idiomas}}](app:/settings/idiomas)中：

- {{settingsadvanced.tab_operador}}：您自己的语言，仅限此浏览器。不会改变其他人的语言。
- {{settingsadvanced.tab_backoffice}}：在整个应用中更改某个词。如果贵公司把项目称为“工程”，请选择语言，搜索文本，输入新词并点击 {{settingsadvanced.guardar_traduccion}}。
- {{settingsadvanced.tab_portal}}：对客户看到的内容也一样。

### 门户提供哪些语言

在{{settingsadvanced.tab_portal}}顶部的{{idiomas_del_portal.titulo}}中：

1. 只勾选客户使用的语言，例如西班牙语和法语。
2. 在{{idiomas_del_portal.por_defecto}}中选择其中一种。
3. 点击 {{idiomas_del_portal.guardar}}。

客户选择语言时只会看到这些语言。未选择语言或所选语言已被你移除的客户会看到默认语言，发给他们的通知和邮件也是如此。重新勾选其语言后，客户会恢复原来的语言。至少要保留一种。公司人员使用的语言不变。

## {{ajustes.s_traduccion}}：用另一种语言与客户沟通

客户用法语写信，Luis 用西班牙语阅读并用西班牙语回复。

1. 打开[{{ajustes.s_traduccion}}](app:/settings/traduccion)。在 {{traduccion_admin.ajustes_titulo}} 中选择由谁翻译以及在哪些渠道使用。保存。
2. 在 {{traduccion_admin.glosario_titulo}} 中，对不应翻译的内容点击 {{traduccion_admin.nuevo_termino}}，例如您的产品名称。
3. 在 {{traduccion_admin.probar_titulo}} 中输入一句话并点击 {{traduccion_admin.probar}}。

如果显示 {{traduccion_admin.prueba_ok}}，之后的消息就会被翻译。

## {{ajustes.s_ia_asignacion}}：每张工单由谁处理

1. 打开[{{ajustes.s_ia_asignacion}}](app:/settings/ia-asignacion)。
2. 在 {{semanticengine.modo_del_motor}} 中保持 {{semanticengine.modo_hybrid}}。如果不想使用人工智能，选择 {{semanticengine.modo_rules_only}}。
3. 保存，并让它提出建议几周。
4. 如果它准确，开启 {{semanticengine.auto_tickets}}，并设置较高的最低置信度。

关闭时，它向某人提出建议，由人确认。开启后，它不再询问直接分配。向量和模型选项供负责系统的人使用：默认值就够用。

## {{ajustes.s_reuniones}}

1. 打开[{{ajustes.s_reuniones}}](app:/settings/reuniones)。
2. 在 {{reuniones.config.consentimiento}} 中，保持 {{reuniones.config.aviso_obligatorio}}，并决定是否需要所有人同意。
3. 在 {{reuniones.config.retencion}} 中设置音频和转录保存多少天。越少越好。
4. 点击 {{common.save}}。

它适用于新的会议；摘要和任务会保留。再往下，可以用管理员提供的信息连接 Teams、Zoom 和 Google Meet。{{reuniones.config.bot}} 和外部转录要求先登记与该提供商的合同。

如果有人要求查看其数据，可在 {{reuniones.rgpd.titulo}} 中下载其发言内容或将其删除。删除无法撤销。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{aihub.test_config_ko}} | 检查密钥、账户余额和模型 |
| 助手提示没有提供商 | 登记一个并将其设为默认 |
| 昨天还正常，今天不行了 | 查看是否已达到支出上限，或模块是否已关闭 |
| 某个词总是翻译错误 | 把它加入 {{traduccion_admin.glosario_titulo}} |
| {{reuniones.config.bot_sin_contrato}} | 填写合同编号并保存 |
