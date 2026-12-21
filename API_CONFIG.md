# API 配置说明

配置文件默认是项目根目录的 `config.json`（`auto_exam.py --config <path>` 可指定其他文件）。`config.example.json` 只有占位符，可以直接复制为 `config.json`。

## 1. 配置项总表

### `auto_exam.py`（`config.json`）

| 字段 | 必填 | 类型 | 默认值 | 用途 |
|---|---|---|---|---|
| `api_base` | 是 | string | `http://127.0.0.1:11434/v1` | OpenAI 兼容 API 地址（不含 `/chat/completions`） |
| `api_key` | 是 | string | 空（回退环境变量 `OPENAI_API_KEY`） | API Key；`config.json` 中的值优先于环境变量 |
| `model` | 是 | string | `qwen2.5:7b` | 模型名/ID |
| `port` | 否 | int | `9333` | DevTools 端口，需与启动参数一致 |
| `prefer_url` | 否 | string | 无 | 优先选择的页面 URL 片段，如 `pta-oms.pintia.cn` |
| `min_question_len` | 否 | int | `10` | 题目文本少于该长度不处理 |
| `interval` | 否 | float | `2` | 每轮轮询间隔（秒） |
| `temperature` | 否 | float | `0.1` | 采样温度 |
| `timeout` | 否 | int | `60` | API 请求超时（秒） |
| `system_prompt` | 否 | string | 见示例 | 系统提示词 |
| `show_overlay` | 否 | bool | `false` | 是否在页面右下角显示答案浮层 |
| `double_check` | 否 | bool | `false` | 二次复核：答案不一致时再调用第三次并按多数票决定 |
| `prefer_url` | 否 | string | 无 | 目标页面 URL 过滤 |

### `oms_bypass.py`（命令行参数）

| 参数/环境变量 | 默认值 | 用途 |
|---|---|---|
| `--exe` / `OMS_CLIENT_EXE` | 自动检测 | OMSClient.exe 路径 |
| `--port` | `9333` | DevTools 端口 |
| `--drop` | `5,6,7,9,10` | 要改写的 AlertType 列表 |
| `--drop-all` | false | 丢弃所有 REPORT |
| `--keep-screenshots` | false | 保留实时截图（只丢弃含“显示器”的截图类事件） |
| `--restart` | false | 先结束已有 OMSClient 再启动 |
| `--attach-only` | false | 只附加到已运行的 OMSClient |
| `--with-stealth` | false | 自动注入 `stealth.js` |
| `--with-watch` | false | 自动启动页面抓取 |
| `--with-auto` | false | 自动启动自动答题 |
| `--verbose` | false | 打印每条 WebSocket 消息 |
| `--test` | false | 运行协议解析器自检并退出 |
| `--no-elevate` | false | 不自动请求管理员权限（调试用） |

### `watch_dump.py`

| 参数 | 默认值 | 用途 |
|---|---|---|
| `--out` | `watch` | 快照输出目录 |
| `--port` | `9333` | DevTools 端口 |
| `--interval` | `2.0` | 轮询间隔（秒） |
| `--timeout` | `1800` | 运行总时长（秒） |

## 2. 示例

### DeepSeek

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

### 火山方舟（Ark）

```json
{
  "api_base": "https://ark.cn-beijing.volces.com/api/v3",
  "api_key": "YOUR_ARK_API_KEY",
  "model": "YOUR_ARK_MODEL_ID",
  "temperature": 0.1,
  "timeout": 60,
  "double_check": false
}
```

### 本地 Ollama

```json
{
  "api_base": "http://127.0.0.1:11434/v1",
  "api_key": "ollama",
  "model": "qwen2.5:7b"
}
```

## 3. 环境变量写法

```bat
set OPENAI_API_KEY=YOUR_API_KEY
set OMS_CLIENT_EXE=D:\Path\To\OMSClient.exe
omslauncher.exe oms_cdp.py list
```

`config.json` 中的 `api_key` 优先于 `OPENAI_API_KEY`；`OMS_CLIENT_EXE` 只在未安装注册表/常见路径时生效。

## 4. 敏感信息处理

- **不要把 `config.json` 提交到 Git**；`.gitignore` 已忽略它，只保留 `config.example.json`。
- 不要把真实 Key 写进 Issue、PR、截图、日志或 README。
- 不要把 `logs\`、`watch\`、`oms_bypass.log` 打包或上传；其中可能包含考生姓名、考号、题目快照。
- 不要使用他人 API Key；Key 泄露后立即在服务商后台吊销并重新生成。
- 不要将 Key 通过聊天/工单公开；需要共享配置时只共享 `config.example.json` 和填写说明。
