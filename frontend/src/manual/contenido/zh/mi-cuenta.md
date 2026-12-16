---
titulo: 您的账户
resumen: 修改您的资料、语言、外观、通知和密码，并保护您的登录安全。
---
## 开始之前

您的所有设置都在一个面板中，点击右上角您的姓名即可打开。面板有五个选项卡。您所做的修改会跟随您，在任何设备上登录都生效。

## 修改您的资料

1. 点击顶部栏中您的姓名。会打开 {{perfilpanel.tab_perfil}} 选项卡。
2. 修改 {{userprofilepanel.nombre}}、{{userprofilepanel.apellidos}}、{{userprofilepanel.cargo}} 或 {{userprofile.telefono}}。
3. 点击 {{userprofilepanel.guardar_perfil}}。

页面显示 {{userprofilepanel.perfil_actualizado}}，您的姓名会在整个应用中更新。

> [!importante] 如果您修改邮箱，新地址会收到一个链接。必须在已登录的状态下打开该链接，修改才会生效。

## 选择语言

1. 打开 {{perfilpanel.tab_idioma}} 选项卡。
2. 选择西班牙语、英语或中文。
3. 点击 {{userprofilepanel.guardar_idioma}}。在您选择其他语言之前，该按钮为灰色。

## 更改外观

1. 打开 {{perfilpanel.tab_apariencia}} 选项卡。
2. 选择一个 {{userprofile.tema_de_color}}。立即就能看到效果。
3. 如有需要，更改 {{userprofile.color_de_acento}} 和 {{userprofile.densidad_de_la_interfaz}}：密度更紧凑时，表格中能显示更多行。
4. 点击 {{userprofilepanel.guardar_apariencia}}。

在同一选项卡中，{{menu_personal.personalizar}} 可以让您调整侧边菜单的顺序，并隐藏不用的项目。隐藏某个页面不会取消您的访问权限：您仍可通过搜索找到它。完成后点击 {{menu_personal.hecho}}。

## 决定接收哪些通知

1. 打开 {{perfilpanel.tab_avisos}} 选项卡。
2. 在每一行中，选择是否在应用内（{{userprofilepanel.col_app}}）、通过邮件（{{userprofilepanel.col_correo}}）或两处都接收通知。
3. 如果您希望每天只收到一条消息，请勾选 {{userprofile.resumen_diario}}。
4. 点击 {{common.save}}。

## 修改密码

1. 打开 {{perfilpanel.tab_seguridad}} 选项卡。
2. 填写 {{userprofilepanel.pwd_actual}}、{{userprofilepanel.pwd_nueva}}，并在 {{userprofilepanel.pwd_confirmar}} 中再输入一遍。
3. 点击 {{userprofilepanel.guardar_seguridad}}。

页面显示 {{userprofilepanel.contrasena_actualizada}}。下次请使用新密码登录。如果您使用公司账户（Microsoft、Google 等）登录，这里没有可修改的密码：请在那边修改。

## 启用第二重验证

启用第二重验证后，仅凭密码无法进入您的账户。您需要在手机上安装验证码应用，例如 Google Authenticator 或 Authy。

1. 打开 [MFA安全](app:/settings/mfa)，点击 {{mfa.activate}}。
2. 用手机应用扫描二维码。
3. 输入应用给出的 6 位验证码，再次点击 {{mfa.activate}}。
4. 保存出现的备用码，然后点击 {{mfa.understood}}。

页面会显示 {{mfa.enabled}}。从此登录时会要求输入验证码。

![第二重验证页面](captura:mi-cuenta-segundo-factor)

> [!ojo] 备用码不会再次显示。每个只能使用一次，是您丢失手机后登录的方法。

## 使用通行密钥免密码登录

通行密钥使用您设备上的指纹、面部或安全密钥。

1. 在 {{perfilpanel.tab_seguridad}} 选项卡中，找到 {{passkeys.title}}。
2. 填写一个便于识别的名称，例如“笔记本电脑”。
3. 点击 {{passkeys.add}}，并在设备上确认。

通行密钥会出现在列表中。下次在登录页面点击 {{login.passkey_button}} 即可。

## 申请您的数据副本

1. 在 {{perfilpanel.tab_seguridad}} 中，向下滚动到个人数据部分。
2. 在 {{mis_datos_rgpd.derecho}} 中选择您想要的内容，然后点击 {{mis_datos_rgpd.pedir}}。

申请会连同期限显示在 {{mis_datos_rgpd.mis_solicitudes}} 中。如果您申请的是副本，准备好后可以从那里下载。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 保存密码的按钮无法点亮 | 信息不全、新密码不足 8 个字符，或两次输入不一致 |
| 新密码被拒绝 | 您的公司要求更严格：请加长密码，不要重复使用旧密码，也不要包含您的姓名 |
| {{mfa.code_error}} | 验证码每 30 秒更换一次：请等待下一个。同时检查手机的时间是否准确 |
| {{passkeys.unsupported}} | 请使用更新版本的浏览器或换一台设备 |
| 您丢失了手机和备用码 | 请让管理员帮助您恢复访问 |
