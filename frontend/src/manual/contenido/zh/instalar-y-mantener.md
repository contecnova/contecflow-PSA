---
titulo: 安装与维护平台
resumen: 在服务器上启动应用、更新、备份和恢复。技术页面。
---
## 开始之前

这是手册中唯一的技术页面，面向负责服务器的人。一切操作都通过同一个程序完成，它位于应用文件夹中：

| 系统 | 如何调用每条命令 |
|---|---|
| Windows，经典控制台 | `setup.bat 命令` |
| Windows，PowerShell | `.\setup.bat 命令` |
| Linux、macOS 或 Git Bash | `./setup.sh 命令` |

示例使用 `setup.bat`。所有系统上的命令都相同。

您需要：

- 安装 Compose 2 版本的 Docker。如果缺少，程序会尝试安装。在 Windows 上，Docker Desktop 还需要 WSL2。
- Docker 的内存：至少 4 GB；不足 6 GB 会比较吃紧。
- 可用磁盘：至少 10 GB；建议 20 GB。
- Git，如果希望更新时自动获取代码。
- 首次需要联网。

## 首次安装

1. 在应用文件夹中打开控制台。
2. 用 `setup.bat check` 检查设备。如果缺少什么，它会说明缺什么以及如何解决。
3. 运行 `setup.bat install`。
4. 选择数据：1 表示示例公司，2 表示从空白开始，只有用户 `admin`。
5. 请等待。第一次需要几分钟，因为要准备所有组件。

完成后，控制台会显示地址和用户。

| 内容 | 本机上的地址 |
|---|---|
| 应用 | `http://localhost:8080` |
| 客户门户 | `http://localhost:8080/portal` |

### 首次登录

1. 打开应用并输入用户 `admin`。
2. 使用控制台显示的密码。它也在 `.env` 文件的 `SUPERADMIN_PASSWORD` 中。
3. 继续阅读[配置公司](manual:admin-empresa)。

使用示例数据时，您也可以用 Luis Vega 或 Ana Torres 登录：其密码为 `DEFAULT_USER_PASSWORD` 的值。

> [!ojo] `.env` 文件保存着所有密码和密钥。不要通过邮件发送，也不要上传到任何地方。请另外保存一份受保护的副本，与其他备份分开：没有它，就无法读取数据库中保存的凭据。

### 投入生产

您设备上的安装用于测试。若要让公司使用，必须在 `.env` 中设置 `production` 环境、带 `https` 的公网地址、邮件服务器和自有密钥。如果缺少任何一项或强度不足，应用将无法启动，并会指出是哪一项。完整指南见 `docs/DESPLIEGUE.md`。

## 日常命令

| 命令 | 作用 |
|---|---|
| `start` | 启动。保留数据 |
| `stop` | 全部停止。保留数据 |
| `status` | 显示正在运行的内容和地址 |
| `check` | 检查 Docker、内存、磁盘和端口 |
| `backup` | 创建备份 |
| `restore` | 恢复备份 |
| `update` | 安装新版本 |
| `actualizar` | 应用已在应用内批准的版本 |
| `prueba-recuperacion` | 演练一次恢复，不触碰您的数据 |
| `demo` | 用示例数据从头重建数据库 |
| `clean` | 删除除 `admin` 外的所有数据 |
| `docker-clean` | 删除可再生成的内容；保留数据库和文件 |
| `help` | 显示帮助 |

> [!ojo] `demo` 和 `clean` 会清除现有数据。不要在有实际业务的安装上使用。

## 备份

1. 运行 `setup.bat backup`。
2. 在 `backups` 中找到新文件夹，名称中带有日期。其中包含数据库、文件和一张用于检查完整性的清单。
3. 把它转移到另一台设备或磁盘。它没有加密且含有个人数据：请存放在只有相关人员才能访问的地方。

没有自动备份。请用服务器的任务计划程序，让该命令每晚运行。系统会保留最近 14 份。

## 恢复备份

1. 通知大家：该备份之后所做的内容将会丢失。
2. 运行 `setup.bat restore backups\contecflow-docker-FECHA`，使用文件夹的实际名称。
3. 程序会检查备份。如果已损坏，不会继续。
4. 提示时输入 `RESTAURAR`。

事先请为当前的内容再保存一份备份，以防出错。完成后会自动启动。登录并打开一份文档，确认一切都在。

### 无风险演练

从未测试过的备份是不可靠的。至少每年运行一次 `setup.bat prueba-recuperacion`。它会在单独的位置恢复最新备份，测量耗时，并在 `backups/actas-dr` 中留下记录。请把它附在[认证](manual:certificaciones)中。

## 更新

### 从控制台

1. 通知大家：应用会暂停一段时间。
2. 运行 `setup.bat update`。

它会获取新代码、创建备份、更新数据库并检查是否响应。如果备份失败，则不会更新。之后，请查看 `.env.example` 中是否有新设置。

### 从应用内

由两个人提出并批准版本，详见[在平台上管理多家公司](manual:plataforma-empresas)。然后，在服务器上：

1. 运行 `setup.bat actualizar estado` 查看待执行的命令。
2. 运行 `setup.bat actualizar`。

如果出现问题，会自动回退到上一个版本。使用 `setup.bat actualizar vigilar` 时，服务器会持续等待，并在版本获批后立即应用。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| Docker 不可用 | 打开 Docker Desktop，等待其启动后重试。`check` 会说明缺少什么 |
| WSL2 不可用 | 在管理员控制台中运行 `wsl --install`，重启后重试 |
| Docker 内存不足 | 在 Docker Desktop 设置的 Resources 中调高 |
| 端口被其他程序占用 | 关闭该程序，或在 `.env` 中按提示修改端口 |
| 存在未提交的本地更改 | `update` 没有获取新代码。保存或放弃这些更改后重试 |
| 没有发出邮件 | 缺少邮件服务器：请在[连接其他工具](manual:admin-integraciones)中设置 |
| 登录时提示来源不被允许 | 把应用的地址添加到 `.env` 的 `ALLOWED_ORIGINS` 中 |
| 无法用 `admin` 登录 | 使用 `.env` 中 `SUPERADMIN_PASSWORD` 的密码，而不是示例用户的密码 |
