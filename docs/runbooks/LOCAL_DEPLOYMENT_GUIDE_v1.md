# PillTime 本机部署说明 v1.0

- 版本：`v1.0`
- 状态：`frozen`
- 日期：`2026-03-31`
- 目标：`仅在本电脑运行，不对外网开放`

## 1. 当前交付形态

当前项目已经收口为一个**本机网页应用**：

- 后端服务运行在本地端口
- 浏览器通过 `http://127.0.0.1:8020/` 访问网页
- 聊天记录、review queue 和回答日志都保存在本机

这版不再依赖：

- 云服务器
- 域名
- DNS
- HTTPS
- 公网部署流程

## 2. 你会用到的文件

根目录下：

- [start_local_web.ps1](C:/Users/krosh/Desktop/pilltime/start_local_web.ps1)
- [stop_local_web.ps1](C:/Users/krosh/Desktop/pilltime/stop_local_web.ps1)
- [start_local_web.bat](C:/Users/krosh/Desktop/pilltime/start_local_web.bat)
- [stop_local_web.bat](C:/Users/krosh/Desktop/pilltime/stop_local_web.bat)
- [local_web_config.example.ps1](C:/Users/krosh/Desktop/pilltime/local_web_config.example.ps1)

服务入口仍然是：

- [run_web_backend.py](C:/Users/krosh/Desktop/pilltime/scripts/run_web_backend.py)

## 3. 第一次配置

如果你想使用 ModelScope：

1. 复制 [local_web_config.example.ps1](C:/Users/krosh/Desktop/pilltime/local_web_config.example.ps1) 为 `local_web_config.ps1`
2. 在 `local_web_config.ps1` 里填入：
   - `MODELSCOPE_ACCESS_TOKEN`
   - `MODELSCOPE_MODEL`
   - 如有需要可改 `LocalWebPort`
   - 如有需要可改本地日志和数据库路径

推荐配置示例：

```powershell
$script:LocalWebHost = "127.0.0.1"
$script:LocalWebPort = 8020
$script:LocalWebOpenBrowser = $true

$env:PILLTIME_LLM_PROVIDER = "modelscope"
$env:MODELSCOPE_ACCESS_TOKEN = "你的 ModelScope Access Token"
$env:MODELSCOPE_MODEL = "Qwen/Qwen3.5-35B-A3B"
$env:MODELSCOPE_BASE_URL = "https://api-inference.modelscope.cn/v1/"
```

如果你不填任何模型 key，启动脚本会自动回退到 `evidence_only`，这样也能本地演示，只是不会调用外部大模型。

## 4. 启动方式

### 方式 A：双击启动

直接双击：

- [start_local_web.bat](C:/Users/krosh/Desktop/pilltime/start_local_web.bat)

### 方式 B：PowerShell 启动

在项目根目录运行：

```powershell
.\start_local_web.ps1
```

启动成功后会自动打开：

```text
http://127.0.0.1:8020/
```

## 5. 停止方式

### 方式 A：双击停止

直接双击：

- [stop_local_web.bat](C:/Users/krosh/Desktop/pilltime/stop_local_web.bat)

### 方式 B：PowerShell 停止

```powershell
.\stop_local_web.ps1
```

## 6. 本地数据保存位置

默认会写入这些本地文件：

- 会话状态数据库：`ops/runtime/local_web_state.sqlite3`
- 回答日志：`ops/answer_logs/local_web_answer_log.jsonl`
- 运行中的 PID：`ops/runtime/local_web_backend.pid`
- 本地状态文件：`ops/runtime/local_web_backend.state.json`

## 7. 日常使用建议

- 日常使用只需要 `start_local_web` 和 `stop_local_web`
- 不需要每次手动输入 Python 命令
- 如果网页已经打开过，再次启动会直接复用当前服务并打开浏览器

## 8. 常见问题

### 端口被占用

如果 `8020` 被别的程序占用：

1. 关闭占用 `8020` 的程序
2. 或在 `local_web_config.ps1` 中修改：

```powershell
$script:LocalWebPort = 8030
```

### 启动失败

如果启动脚本报错，最稳的排查方式是直接在终端前台运行：

```powershell
.\.runtime\python311-3.11.9\python.exe .\scripts\run_web_backend.py
```

这样能直接看到报错信息。

常见原因：

- `.runtime/python311-3.11.9/python.exe` 不存在
- `MODELSCOPE_ACCESS_TOKEN` 未设置但强制指定了 `modelscope`
- `GEMINI_API_KEY` 未设置但强制指定了 `gemini`
- KB 或 rules 快照缺失

### 浏览器没自动打开

可以手动访问：

```text
http://127.0.0.1:8020/
```

或者在 `local_web_config.ps1` 中保持：

```powershell
$script:LocalWebOpenBrowser = $true
```

## 9. 当前范围边界

这版目标是：

- 在这台电脑上稳定运行
- 本地浏览器可访问
- 本地保存聊天历史和 review queue

这版不追求：

- 任何人都可访问
- 外网 beta
- 服务器部署

## 10. 推荐使用流程

1. 双击 [start_local_web.bat](C:/Users/krosh/Desktop/pilltime/start_local_web.bat)
2. 在浏览器里使用聊天页
3. 如需查看 review queue，打开 `/review`
4. 用完后双击 [stop_local_web.bat](C:/Users/krosh/Desktop/pilltime/stop_local_web.bat)

