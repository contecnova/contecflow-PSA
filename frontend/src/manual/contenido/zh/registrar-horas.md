---
titulo: 登记工时
resumen: 记录每天的时间，并提交整周工时以供审批。
---
## 开始之前

您只能在自己所属团队的进行中项目上登记工时。如果列表中没有某个项目，请让项目负责人将您加入。

## 登记今天的工时

1. 打开[工时](app:/time)。{{time_page.tab_log}} 选项卡已默认选中。
2. 选择 {{imputa_page.project_label}}，如有任务，再选择 {{imputa_page.task_label}}。
3. 检查 {{imputa_page.date_label}}。如果登记的是其他日期，请修改。
4. 点击某个小时数按钮，或在 {{imputa_page.horas_a_mano}} 中输入数字。可以使用小数：`2.25` 表示两小时十五分钟。
5. 在 {{imputa_page.description_label}} 中说明您做了什么。客户可能会在发票上看到这段内容。
6. 查看 {{imputa_page.billable_label}}。选择项目后，客户项目默认打开，内部项目默认关闭。如果这项工作是例外，请手动更改：只有可计费工时才会进入发票。
7. 点击 {{imputa_page.submit}}。该记录会出现在下方的 {{imputa_page.today_entries}} 中。

![Luis 在项目上的工时，即将登记](captura:horas-registrar)

> [!consejo] 不想自己计算？在 {{time_page.tab_timer}} 选项卡中，开始工作时启动计时，结束时停止即可。

## 提交整周工时

整周记录完整后，请提交给您的负责人审批。

1. 打开 {{time_page.tab_week}} 选项卡。
2. 找到该周并点击 {{timesheets.enviar}}。其状态变为 {{timesheets.submitted}}。

![已提交的一周](captura:horas-semana)

点击一周中的某一天，可以查看您当天登记的内容。尚未批准的内容可以编辑或删除。如果显示 {{imputa_page.aprobada}} 或 {{imputa_page.facturada}}，则不能再修改。

## 审核团队的每周工时

**由负责审批工时的人员操作。** Ana 审核 Luis 的一周工时。

1. 在 {{time_page.tab_week}} 选项卡中，打开待审核的内容，并在 Luis 所在行点击 {{timesheets.revisar}}。
2. 逐条查看工时：日期、项目以及他填写的说明。
3. 如果没有问题，点击 {{timesheets.approve}}。
4. 如果有遗漏，请说明需要修改的内容，然后点击 {{timesheets.devolver}}。Luis 更正后会重新提交。

已经处理过的周也可以打开，查看由谁在何时审核。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 列表中没有该项目 | 您不在项目团队中，或项目未激活：请联系项目负责人 |
| 该周被退回，状态为 {{timesheets.rejected}} | 阅读审核人的备注，更正工时后重新提交 |
| 今天填错了 | 在提交整周之前，在 {{imputa_page.today_entries}} 中编辑或删除该记录 |
