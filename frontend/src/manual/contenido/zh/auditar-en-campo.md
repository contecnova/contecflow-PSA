---
titulo: 现场执行审核
resumen: 用手机，即使没有信号，也能扫码、作答、拍照、签名并提交。
---
## 开始之前

- 审核必须分配给您本人。您的审核在[审核](app:/auditorias)的 {{aud.bandeja}} 选项卡中。
- 如果您要去的地方没有信号，请在出发前下载审核。
- 在手机上安装应用：在 {{aud.sc_titulo}} 选项卡中点击 {{aud.sc_instalar}}。在 iPhone 或 iPad 上：分享 › 添加到主屏幕。

## 下载到手机

Diego 要检查一个没有信号的仓库。

1. 在有网络时，用手机打开[审核](app:/auditorias)，进入 {{aud.sc_titulo}} 选项卡。
2. 在 {{aud.sc_para_llevar}} 中，对您要执行的审核点击 {{aud.sc_descargar}}。

审核会转入 {{aud.sc_en_este_dispositivo}}，并显示 {{aud.sc_caduca}} 的日期。请在此之前完成：该日期当天副本会被删除。

![可带在手机上的审核](captura:auditar-en-campo-sin-conexion)

## 执行审核

1. 通过 {{aud.sc_abrir}} 打开审核。
2. 点击 {{aud.empezar}}。从此刻起由您负责。
3. 如果该区域有标签，点击 {{aud.qr_leer}} 并对准摄像头。应显示“{{aud.qr_coincide}}”。
4. 作答。选择 {{aud.sc_una_por_pantalla}} 时，通过 {{aud.sc_siguiente}} 逐题作答；选择 {{aud.sc_todas}} 时，所有问题连续显示。
5. 如果某个问题要求提供证明，点击 {{aud.hacer_foto}}。
6. 在上方查看已回答多少题，以及还有多少 {{frm.errores}}。
7. 点击 {{aud.firma_auditor}}，用手指签名并点击 {{aud.firmar}}。
8. 点击 {{aud.enviar}}。

有网络时，会显示 {{aud.sc_enviada}}。没有网络时，内容会保存在手机上，网络恢复后自动提交。

> [!importante] 不要拍摄人脸或显示个人数据的屏幕。如果无法避免，请选择 {{aud.anotar_difuminar}}，并在点击 {{aud.anotar_usar}} 之前用手指涂抹遮盖。

### 从标签开始

您也可以用手机摄像头扫描该区域的二维码。会打开 {{aud.qr_por_hacer}}：选择您的审核并点击 {{aud.qr_abrir}}。

### 认真作答

- 如果某个答案不合格，请在 {{frm.comentario}} 中说明您看到了什么：审阅的人当时不在现场。
- 只有当该问题在此区域没有意义时才使用 {{frm.resp_na}}。这与“我没有检查”不是一回事。
- 根据您的回答，可能会出现新的问题。这是正常的。

## 确认已送达

1. 重新有网络后，打开 {{aud.sc_titulo}} 选项卡。
2. 点击 {{aud.sc_sincronizar}}。
3. 查看 {{aud.sc_pendientes}} 一列。如果为零，说明全部已送达。

> [!ojo] 只要还有内容未上传，就不要点击 {{aud.sc_quitar}}：否则会丢失。在尚未同步时退出登录也可能将其删除，具体取决于贵公司的设置。

## 提交后修改

1. 在有网络时打开审核并修改答案。
2. 点击 {{aud.guardar_con_motivo}} 并填写 {{aud.motivo}}。

修改会被标记，并附上您的姓名和原因，供审阅人查看。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{aud.sc_no_descargada}} | 请在有网络时下载。没有网络无法下载 |
| {{aud.sc_no_disponible}} | 退出浏览器的隐私模式，或换用其他浏览器 |
| {{aud.qr_no_coincide}} | 您在另一个区域，或标签已被更换。继续之前请先核对 |
| {{aud.qr_desconocido}} | 该标签已失效：请通知负责审核的人 |
| {{aud.qr_sin_camara}} | 在浏览器设置中允许使用摄像头 |
| {{aud.sc_falta_firma}} | 点击 {{aud.firma_auditor}} 后重新提交 |
| 提交时缺少答案或证明 | 回到被标记的问题并补全 |
| {{aud.sc_conflicto}} | 在您没有网络期间，有人修改了该审核。在 {{aud.sc_por_resolver_aqui}} 中点击 {{aud.sc_guardar_como_copia}}，并通知您的负责人：由他决定是否采用 |
