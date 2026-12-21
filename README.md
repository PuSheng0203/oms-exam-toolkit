# OMS 考试客户端本地研究与自动化测试工具

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

> 本项目仅用于本机已授权环境的逆向、自动化测试与研究。使用者应自行确保使用行为符合所在机构的规定。

## 项目简介

本项目针对 **OMS 考试客户端 v2.1.3（Windows x64，Qt6 WebEngine + VMProtect）** 提供一套本地研究与自动化测试工具：

- 通过 Frida Hook `Qt6WebSockets.dll!QWebSocket::sendBinaryMessage`，把客户端上报的监控事件改写成 `UNKNOWN_COMMAND`（默认丢弃 `5/6/7/9/10` 类 AlertType）；
- 通过 `QTWEBENGINE_REMOTE_DEBUGGING` 打开仅监听 `127.0.0.1` 的 QtWebEngine DevTools 端口；
- 通过 Chrome DevTools Protocol（CDP）读取考试页面 DOM、提取题目与选项、调用 OpenAI 兼容 API 自动作答；
- 支持单选题、多选题、判断题（T/F、TRUE/FALSE）、一页多题、自动切题；
- 提供一键启动、页面快照、运行日志、API 配置校验和便携安装脚本。

> 本仓库不包含 OMS 考试客户端本身，也不包含任何官方题库或标准答案。

## 功能特性

- **监控事件过滤**：Frida Hook 改写 `ClientReportRequest`，支持 `--drop` 自定义丢弃的 AlertType；`--keep-screenshots` 可保留截图事件。
- **DevTools 自动化**：`oms_cdp.py` 提供 `list / eval / inject / dump / click / type / key / auto` 子命令。
- **自动答题循环**：`auto_exam.py` 读取当前页面所有题目 → 调用模型 → 点击选项 → 保存 → 下一题。
- **题型支持**：单选题（radio）、多选题（checkbox）、判断题（`T/F` / `TRUE/FALSE`）。
- **自动切题兼容**：检测到页面自行切题时不会重复点“下一题”；未开启自动切题时由脚本点击保存和下一题。
- **可选二次复核**：`config.json` 中 `double_check: true` 时对同一题调用多次模型并按多数票取答案。
- **页面快照与日志**：`watch_dump.py` 持续保存页面文本/表单快照；`logs/` 保存自动答题和绕过日志。
- **便携安装**：`setup.bat` 自动安装依赖、生成 `omslauncher.exe` 并复制配置模板。
- **自动定位 OMSClient**：优先读取 `OMS_CLIENT_EXE`，其次查询注册表卸载项和常见安装目录，也可 `--exe` 手动指定。

## 目录结构

```text
oms-bypass-release/
├── LICENSE
├── README.md
├── INSTALL.md
├── API_CONFIG.md
├── CONTRIBUTING.md
├── CHANGELOG.md
├── SECURITY.md
├── GITHUB_RELEASE_CHECKLIST.md
├── .gitignore
├── setup.bat                  # 初始化入口（调用 setup.py）
├── setup.py                   # 安装依赖、生成 omslauncher.exe、生成 config.json
├── oms_start_all.bat          # 一键启动：绕过 + stealth + 抓取 + 自动答题
├── oms_bypass_only.bat        # 只启动绕过，不自动答题
├── open_config.bat            # 打开 config.json
├── test_ai.bat                # 验证 API 配置
├── start_auto.bat             # 单独启动自动答题
├── start_watch.bat            # 单独启动页面抓取
├── config.example.json        # API 配置示例（DeepSeek）
├── config.ark.example.json    # API 配置示例（火山方舟）
├── oms_bypass.py              # 启动 OMSClient + Frida Hook + 子进程管理
├── oms_hook.js                # Frida Hook 脚本
├── oms_cdp.py                 # CDP 客户端工具
├── auto_exam.py               # 自动答题循环
├── extract.js                 # 页面题目/选项提取脚本
├── stealth.js                 # 页面焦点/可见性反检测 + 自动切题兜底
├── inject_stealth.py          # 自动注入 stealth.js
├── watch_dump.py              # 页面快照抓取
├── probe.js                   # CDP dump 的页面探测脚本
└── test_ai.py                 # API 配置验证脚本
```

## 环境要求与必需软件

使用前需要用户自行下载并安装以下软件；本仓库不打包第三方安装程序或 OMS 客户端：

1. **Windows 10/11 x64**。
2. **Python 3.12 x64**：从 [Python 官方 Windows 下载页](https://www.python.org/downloads/windows/) 下载并安装。安装界面勾选 `Add python.exe to PATH`。初始化脚本要求 Python 3.12；其他版本会提示退出。
3. **OMS 考试客户端 v2.1.3**：从 [OMS 官方客户端下载页](https://oms.pintia.cn/download-oms-client) 下载并安装。启动工具时如果自动找不到 `OMSClient.exe`，可以用 `--exe "OMSClient.exe 的完整路径"` 指定，或设置环境变量 `OMS_CLIENT_EXE`。
4. **模型 API**：准备自己有权使用的 DeepSeek 或火山方舟 API Key；也可使用兼容 OpenAI API 的本地服务。配置方法见 [API_CONFIG.md](API_CONFIG.md)。

首次运行 `setup.bat` 后，它会用 pip 安装 Python 依赖 `frida`、`psutil`、`websocket-client`。启动 OMS 时需要管理员权限配置 Windows 网络限制，UAC 弹窗请点“是”。

## 安装步骤

### 推荐：使用 setup.bat

1. 解压本目录到任意路径。
2. 双击 `setup.bat`：
   - 检查是否为 Python 3.12；
   - 由独立的 `setup.py` 安装 `frida`、`psutil`、`websocket-client`；
   - 在 Python 目录生成 `omslauncher.exe`，并把路径写入 `python_exe.txt`；
   - 把 `config.example.json` 复制成 `config.json`。
3. 双击 `open_config.bat`，在 `config.json` 里填写自己的 `api_key` 和 `model`。
4. 双击 `test_ai.bat`，看到 `AI OK: OK` 即配置正确。

### 手动安装

```bat
python -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple frida psutil websocket-client
copy config.example.json config.json
```

然后编辑 `config.json`。如果希望避免进程名 `python.exe` 被黑名单命中，可把 Python 目录下的 `python.exe` 复制为 `omslauncher.exe` 并用它来运行脚本（`setup.bat` 会自动完成）。

## 快速开始

1. 完成安装并填好 `config.json`。
2. 关闭正在运行的 OMSClient。
3. 双击 `oms_start_all.bat`（或者只想要绕过不自动答题时双击 `oms_bypass_only.bat`）。
   - UAC 弹窗点“是”；
   - 看到 `WebSocket hooks installed`、`DevTools 就绪: http://127.0.0.1:9333/json`；
   - 随后 OMSClient 窗口打开。
4. 扫码登录，进入考试页。**扫码后不要关闭管理员窗口，也不要再运行 `oms_start_all.bat`**。
5. 自动答题会在检测到题目（radio/checkbox）后开始读题、调用模型、点选项、保存、下一题。
6. 日志：`logs\auto_exam.log`、`logs\watch.log`、`oms_bypass.log`；页面快照：`watch\`。

> 默认不自动交卷；最后交卷仍需手动点击。

## API 配置说明

完整字段表见 [API_CONFIG.md](API_CONFIG.md)。核心配置在 `config.json`：

```json
{
  "api_base": "https://api.deepseek.com/v1",
  "api_key": "YOUR_API_KEY",
  "model": "deepseek-chat",
  "temperature": 0.1,
  "timeout": 60,
  "double_check": false
}
```

- `api_key` 也可以由环境变量 `OPENAI_API_KEY` 提供；`config.json` 中的值优先。
- 火山方舟（Ark）用户参考 `config.ark.example.json`：`api_base` 改为 `https://ark.cn-beijing.volces.com/api/v3`，`model` 填自己账号可用的模型 ID。
- **不要把 `config.json` 提交到仓库**；`.gitignore` 已忽略它。`config.example.json` 只有占位符。

## 常见问题

**Q: 双击 `oms_start_all.bat` 后提示找不到 OMSClient？**
A: 用 `--exe "完整路径\OMSClient.exe"` 指定，或设置环境变量 `OMS_CLIENT_EXE`。脚本会先读取 `OMS_CLIENT_EXE`，再查注册表和常见安装目录。

**Q: 出现“配置网络限制失败”弹窗？**
A: 需要管理员权限。`oms_bypass.py` 会自动请求 UAC，请点“是”。

**Q: `test_ai.bat` 报 401 / 403？**
A: 检查 `api_base`、`api_key`、`model` 是否配套。DeepSeek 与火山方舟的地址和模型名不同，不能混用。

**Q: 提示 `Connection refused 127.0.0.1:9333`？**
A: `oms_start_all.bat` 未运行或端口被占用。确认 `oms_bypass.log` 中出现 `DevTools 就绪`，并确认 `config.json` 的 `port` 与启动参数一致。

**Q: 选项全部被禁用？**
A: 测试账号可能无答题权限（页面会提示“此测试账号无答题权限”），请用正式考试账号。

**Q: 页面一直“不可提交与上次提交完全一样的答案”？**
A: 可能是自动切题/页面回退导致重复提交。脚本会检测限速/重复提示并等待 10 秒；也可以在考试设置里关闭“自动切题”，让脚本自己点保存和下一题。

**Q: 判断题选项是 T/F，能支持吗？**
A: 支持。`TRUE/FALSE` 会映射为 `T/F`，判断题使用独立解析。

**Q: 程序“闪退”了？**
A: 看 `oms_bypass.log` 和 `oms-client.*.log`。若日志显示 `exiting with 0` 且没有 `.dmp`，通常是正常退出（服务端结束测试/你点了结束考试），不是崩溃。绕过日志里的 `[WS-RECV] SERVER CLOSE cmd=6` 表示服务端发来关闭命令。

## 许可证

本项目采用 [MIT License](LICENSE)。Copyright (c) 2026 PuSheng。

## 贡献方式

请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。提交 Issue/PR 时不要包含个人 API Key、日志、页面快照或考生个人信息。

## 安全

漏洞或敏感信息问题请按 [SECURITY.md](SECURITY.md) 私下报告，不要公开提交 Issue。
