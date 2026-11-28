# 小何（xiaohe）项目架构说明

## 1. 项目定位

`xiaohe` 是一个 **Windows 桌面智能助手**（产品名「好课优选-小何」），提供三条交互链路：

- **文字聊天**：图形聊天窗，流式 Markdown 回复。
- **语音聊天**：离线唤醒词 → 麦克风识别 → 大模型回答 → TTS 朗读，支持打断（barge-in）与连续对话。
- **能力工具**：查天气 / 计算 / 时间 / 搜索 / 文件读写 / 商品库查询 / Python 执行 / PowerShell 执行 / 发邮件 / 唱歌 / 后台进程管理 / 外部 MCP 工具。

技术形态为 **PySide6 桌面 GUI + 常驻系统托盘 + 悬浮宠物窗**，用 PyInstaller 打包为 onedir 分发版。

---

## 2. 分层架构

代码按依赖方向分层，上层依赖下层，下层不反向依赖上层：

```
┌─────────────────────────────────────────────────────────────┐
│ app/          入口 + 表现层（PySide6 UI / 装配 / 打包）        │
│               main.py(组合根)  ui/*  aec_selftest.py         │
└──────────────────────────────┬──────────────────────────────┘
                               │ 调用
┌──────────────────────────────▼──────────────────────────────┐
│ services/     业务编排层（纯逻辑 + Qt 线程编排）               │
│               chat_service / voice_service / memory_service  │
│               settings_service / utterance                   │
└──────────────────────────────┬──────────────────────────────┘
                               │ 调用
┌──────────────────────────────▼──────────────────────────────┐
│ agent/        Agent 层（ReAct 循环 + 工具层）                 │
│               runtime / prompts / mcp_tools / tools/*        │
└──────────────┬───────────────────────────────┬──────────────┘
               │                               │
       ┌───────▼────────┐              ┌───────▼────────┐
       │ abilities/     │              │ core/          │
       │ 能力适配层     │              │ 基础设施层     │
       │ base 接口 +    │              │ config/env/    │
       │ 各家实现       │              │ events/logging │
       └───────┬────────┘              │ /secrets       │
               │                       └───────┬────────┘
               │                       ┌───────▼────────┐
               │                       │ storage/       │
               │                       │ 持久化层       │
               │                       │ sqlite/song_cache
               └───────────────────────┴────────────────┘
```

**分层要点：**

- `app/main.py` 是唯一产品入口和「组合根」：它把下层各对象装配起来，GUI 只订阅信号 / 事件，不直接触碰 LLM / ASR / TTS 实现。
- `services/` 是业务编排层：`ChatService` 编排一轮 ReAct 对话，`VoiceService` 编排语音状态机，二者共享同一个 `AgentRuntime` 与同一份短期记忆。
- `agent/` 是智能体层：`AgentRuntime` 实现 ReAct 循环与「危险操作确认」暂停机制；`agent/tools` 是全部内置工具与工具注册表；`agent/mcp_tools` 是外部 MCP 工具适配器。
- `abilities/` 是能力适配层：每类能力先定义 `base.py` 抽象接口，再给具体厂商实现，上层只依赖抽象。
- `core/` 与 `storage/` 是基础设施与持久化层，被各层复用。
- `app/ui` 只依赖 `services`（`ChatService`）、`core` 与自身，不依赖 `agent` / `abilities` 的具体实现。

---

## 3. 技术栈

| 类别 | 技术 | 用途 |
|------|------|------|
| 语言 | Python >= 3.10 | 主体 |
| GUI | PySide6（Qt 6） | 聊天窗、设置窗、宠物窗、托盘、QThread 后台任务 |
| 大模型 | DeepSeek（OpenAI 兼容接口，`openai` SDK） | 对话与 ReAct 决策；`deepseek-chat` |
| ASR | 火山引擎大模型识别（`httpx` POST，flash 接口） | 语音转文字 |
| TTS | 火山引擎 TTS（`httpx` SSE 流式，seed-tts-2.0） | 文字转 PCM 语音 |
| 唱歌 | 火山引擎 Duplex 实时对话（`websockets`，enable_music） | 点歌合成歌词 + 歌声 |
| 唤醒词 | `sherpa-onnx`（离线 KeywordSpotter，CPU） | 本地「小何小何」唤醒，不依赖网络 |
| 音频 | `sounddevice` + `numpy` | 麦克风采集、播放、全双工流、AEC 回声消除 |
| 密钥 | `keyring`（Windows 凭据管理器） | 保存邮箱授权码等敏感信息 |
| MCP | `mcp`（>=2.0,<3） | stdio / streamable HTTP 外部工具接入 |
| 数据 | 内置 `sqlite3`、`json`、`smtplib`/`email` | 长期记忆、缓存、后台任务、发邮件 |
| 打包 | PyInstaller（`xiaohe.spec`） | onedir 分发，`console=False` |

非运行时依赖：`unittest`（测试）、PyInstaller（构建）。

---

## 4. 目录结构

```
xiaohe/
├─ app/                      # 入口 + UI 表现层
│  ├─ main.py                # 唯一产品入口，组合根：装配 ChatService / VoiceService / 窗口 / 托盘
│  ├─ aec_selftest.py        # AEC 声卡自检入口（验证机器人不会自己打断自己）
│  └─ ui/
│     ├─ chat_window.py      # 文字聊天窗（Markdown 气泡、流式渲染、打断）
│     ├─ chat_input.py       # 复合输入框（多行输入 + 权限选择 + 发送/打断二合一）
│     ├─ chat_worker.py      # 聊天后台 QThread Worker（流式执行 + 中断）
│     ├─ pet_window.py       # 悬浮宠物窗（无边框透明异形窗、拖拽/点击、应用图标生成）
│     ├─ settings_window.py  # 设置窗（基本配置 + 高级配置折叠区）
│     ├─ tray.py             # 系统托盘与菜单
│     └─ resources/          # pet.png / pet.ico / style_dark.qss / style_light.qss
├─ services/                 # 业务编排层
│  ├─ chat_service.py        # 一轮聊天编排：文字 stream / 语音 chat，共用同一 AgentRuntime
│  ├─ voice_service.py       # 语音闭环状态机 idle/listening/thinking/speaking + 打断
│  ├─ memory_service.py      # 长期记忆(SQLite) + 短期记忆(会话消息列表)
│  ├─ settings_service.py    # 设置读写：.env / keyring / 长期记忆
│  └─ utterance.py           # 话语分类：唤醒词剥离 / 结束语 / 清空记忆口令
├─ agent/                    # Agent 层
│  ├─ runtime.py             # AgentRuntime：ReAct 循环、流式、危险操作确认暂停
│  ├─ prompts.py             # 系统提示词 + 文字/语音风格提示
│  ├─ mcp_tools.py           # MCP 工具 → ToolRegistry 适配（schema 清洗、confirmer）
│  └─ tools/                 # 工具注册表 + 全部内置工具
│     ├─ __init__.py         # build_tool_registry 装配所有工具
│     ├─ registry.py         # ToolRegistry：schema / callable / needs_confirmation
│     ├─ weather.py  calc.py  current_time.py  web_search.py
│     ├─ read_file.py  write_file.py  list_files.py  search_in_files.py
│     ├─ query_database.py  execute_python.py  save_user_info.py  get_user_info.py
│     ├─ send_email.py  execute_powershell.py  stop_background_process.py  sing_song.py
│     ├─ code_safety.py      # Python 代码安全校验
│     └─ powershell_safety.py# PowerShell 命令风险分级
├─ abilities/                # 能力适配层（base 抽象 + 具体实现）
│  ├─ llm/       base.py(LLMProvider)  deepseek.py(DeepSeekProvider)
│  ├─ mcp/       base.py(MCPProvider/MCPTool)  client.py(stdio/http 桥接)
│  ├─ asr/       base.py(ASRProvider)  volcengine.py
│  ├─ tts/       base.py(TTSProvider)  volcengine.py
│  ├─ wakeword/  base.py(WakeWordProvider)  sherpa_onnx.py
│  ├─ music/     base.py(MusicProvider)  volcengine_duplex.py
│  └─ audio/     base.py(AudioSource/AudioPlayer)  sounddevice.py  fullduplex.py  aec.py
├─ core/                     # 基础设施层
│  ├─ config.py              # 配置读取、默认值、缺失检查、MCP 配置加载
│  ├─ env.py                 # .env 读写
│  ├─ events.py              # 线程安全 EventBus（发布/订阅）
│  ├─ logging.py             # safe_print、stdio UTF-8 重配
│  └─ secrets.py             # keyring 封装 SecretStore
├─ storage/                  # 持久化层
│  ├─ sqlite.py              # SQLiteStore 通用 KV 表封装
│  └─ song_cache.py          # 唱歌结果 JSON 缓存
├─ config/                   # 配置模板
│  ├─ .env.example           # 环境变量模板
│  └─ xiaohe_mcp.example.json
├─ tests/                    # unittest 测试套件
├─ pyproject.toml            # 项目元数据与依赖
├─ xiaohe.spec              # PyInstaller 打包定义
└─ (运行时数据)              # .env / xiaohe_memory.db / xiaohe_memory.json /
                             # xiaohe_song_cache.json / xiaohe_mcp.json /
                             # xiaohe_background_jobs.json / *.log
```

---

## 5. 模块职责

### 5.1 app（入口 + 表现层）

- **app/main.py**
  - 计算 `_PROJECT_ROOT` 并加入 `sys.path`，保证 `python app/main.py` 在项目根目录可直接启动。
  - `_runtime_root()`：区分源码版（项目根）与 exe 版（exe 所在目录），所有运行时数据统一放这里。
  - `build_chat_service()`：装配 LLM / 长期记忆 / 唱歌用 TTS+Music+Player / SongCache / ToolRegistry / MCP 工具 / AgentRuntime / ChatService。
  - `build_voice_service()`：依赖注入装配 `VoiceService`（便于测试）。
  - `_setup_voice()`：按 `VOICE_MODE` 装配 headset（独立采集+播放）或 auto/aec（全双工流 + chirp 校准）两种语音模式。
  - `_calibrate_aec()` / `_retrack_aec_loop()`：后台校准与 AEC 延迟重跟踪。
  - `main()`：启动流程（见「关键流程」）。

- **app/ui/chat_window.py**：可缩放聊天气泡列表（用户 Markdown / 助手 Markdown→HTML 排版）、流式增量填充、工具状态气泡、原生标题栏跟随内容主题、打断；关闭时先取消并等待后台线程。
- **app/ui/chat_worker.py**：`ChatWorker` 在 QThread 中跑 `chat_service.stream`，逐 chunk 发回答信号、通过独立 `activity` 信号更新当前步骤，并把 `requestInterruption` 转为工具可读取的取消检查；QThread 真正退出后才恢复输入或关闭窗口。
- **app/ui/chat_input.py**：多行输入、回车发送 / Shift+Enter 换行、权限下拉（请求批准 / 完全访问）、发送·打断二合一按钮。
- **app/ui/pet_window.py**：无边框透明置顶宠物窗，按 `pet.png` alpha 通道做不规则遮罩，支持拖动 / 点击，生成托盘图标。
- **app/ui/settings_window.py**：基本配置 4 项 + 高级配置折叠区，读写 `SettingsService`，保存后发 `restart_requested`。
- **app/ui/tray.py**：托盘图标 + 菜单（显示聊天窗 / 设置 / 退出），菜单可复用给宠物窗右键。
- **app/aec_selftest.py**：真实声卡下用 SAPI 本地 TTS 播两句台词，验证 AEC 不会把机器人回声误判成用户打断；与产品 TTS 无关。

### 5.2 services（业务编排层）

- **chat_service.py**
  - `ChatService`：一个实例同时服务文字（`stream`，不朗读）与语音（`chat`，朗读），共享 `ShortTermMemory` 与 `AgentRuntime`。
  - 处理危险操作确认：有 `runtime.pending` 时，把用户回复用 `confirmation_decision()` 映射为 confirm/cancel。
  - `TurnAudio`：一轮对话的「音频出口」，唱歌工具把 `(歌词, PCM)` 放这里，由链路取走播放。
- **voice_service.py**
  - `VoiceService`：语音闭环状态机 `idle / listening / thinking / speaking`。
  - `VoiceThinkWorker` / `VoiceGreetingWorker`：后台 QThread Worker（ASR→分类→Agent→TTS）。
  - 打断处理：耳麦模式播放中监听人声；外放 AEC 模式用 `EchoCanceller.process` 残余判定；`_no_barge` 保证告别语完整播完。
- **memory_service.py**
  - `LongTermMemory`：SQLite 长期记忆，含旧 JSON 迁移。
  - `ShortTermMemory`：会话消息列表，按「固定 system+首条用户 + 最近对话 + 条数/字符双预算」裁剪，不拆散 `assistant(tool_calls)` 与后续 `tool` 结果。
- **settings_service.py**：统一读写 `.env`（连接参数）、长期记忆（发件邮箱）、keyring（邮箱授权码）。
- **utterance.py**：剥离唤醒词「小何小何」、识别结束语（再见/拜拜等）、识别「清空记忆」口令，返回 `(kind, payload)`。

### 5.3 agent（Agent 层）

- **runtime.py**
  - `AgentRuntime`：ReAct 循环。非流式 `run()`、流式 `run_stream()`、`resolve_pending()` 处理确认。
  - `PERMISSION_ASK`（默认）会先列出整批工具调用，再等待明确确认；`PERMISSION_FULL` 跳过确认直接执行。
  - 通过 `contextvars.ContextVar` 把「当前请求的取消检查函数」传给工具；取消后回滚本轮未提交的短期记忆。
- **prompts.py**：`BASE_SYSTEM_PROMPT`（人格 + 工具清单 + 做事规则 + 工程任务规则 + 两条底线）+ `TEXT_TURN_HINT` / `VOICE_TURN_HINT`。
- **mcp_tools.py**：MCP 工具 schema 清洗（去 title、解析 `$defs` 内 `$ref`、`anyOf/oneOf/allOf` 降级 object）、包装 callable、默认给外部工具登记确认。
- **tools/registry.py**：`ToolRegistry` 维护 `schema 列表 + callable 字典 + confirmer 字典`，支持调用前预检。
- **tools/**：各内置工具，见「关键流程 / 安全」与下表。

### 5.4 abilities（能力适配层）

每类能力：`base.py` 定义抽象接口（ABC），实现类在独立文件，便于注入 fake 做测试。

| 能力 | 抽象接口 | 实现 | 关键方法 |
|------|----------|------|----------|
| LLM | `LLMProvider` | `DeepSeekProvider` | `chat()` / `stream()`，OpenAI 兼容 |
| MCP | `MCPProvider` | `StdioMCPClient` / `HttpMCPClient` | `list_tools()` / `call_tool()` / `close()` |
| ASR | `ASRProvider` | `VolcengineASR` | `transcribe(pcm_bytes)` |
| TTS | `TTSProvider` | `VolcengineTTS` | `synthesize(text) -> PCM` |
| 唤醒词 | `WakeWordProvider` | `SherpaOnnxWakeWord` | `process(samples, rate)` |
| 唱歌 | `MusicProvider` | `VolcengineDuplexMusic` | `sing(request_audio) -> (lyrics, pcm)` |
| 音频采集/播放 | `AudioSource` / `AudioPlayer` | `SoundDeviceSource` / `SoundDevicePlayer` / `FullDuplexStream` | `start/stop/play` |
| 回声消除 | 无（独立模块） | `abilities/audio/aec.py` | `calibrate/process/retrack` |

### 5.5 core（基础设施层）

- **config.py**：硬编码语音运行参数默认值、各厂商连接参数默认值、`REQUIRED_ENV` / `REQUIRED_START`、`missing_env()`、`load_mcp_servers()`。
- **env.py**：`.env` 解析并写入 `os.environ`（文件值优先）。
- **events.py**：`EventBus` 线程安全发布/订阅；handler 异常隔离。
- **logging.py**：`safe_print`（GBK 降级 `?`、pythonw 下 stdout 为 None 静默）、`reconfigure_stdio_utf8`。
- **secrets.py**：`SecretStore` 封装 keyring，服务名 `xiaohe`。

### 5.6 storage（持久化层）

- **sqlite.py**：`SQLiteStore`，通用 KV 表 `user_facts(key TEXT PRIMARY KEY, value TEXT)`，带锁。
- **song_cache.py**：`SongCache`，歌曲 `{lyrics, pcm_base64}` JSON 落盘。

---

## 6. 数据设计

### 6.1 配置（`.env` + `core/config.py`）

`SettingsService.ENV_FIELDS` 管理的 14 个键：

| 键 | 说明 |
|----|------|
| `DEEPSEEK_API_KEY` | LLM API Key（**启动必需** `REQUIRED_START`） |
| `DEEPSEEK_BASE` / `DEEPSEEK_MODEL` | LLM 地址 / 模型，留空用默认 `api.deepseek.com` / `deepseek-chat` |
| `SPEECH_API_KEY` | 火山语音 Key（语音功能开关，缺省降级纯文字） |
| `ASR_RESOURCE_ID` / `ASR_MODEL` / `ASR_ENDPOINT` | 火山 ASR 参数，留空用默认 |
| `TTS_RESOURCE_ID` / `TTS_ENDPOINT` / `VOICE_TYPE` / `REQUEST_UID` | 火山 TTS 参数，留空用默认 |
| `SMTP_HOST` / `SMTP_PORT` | 发信服务器，默认 `smtp.qq.com:465` |

`core/config.py` 中另有非密钥运行参数（硬编码默认 + 可被环境变量覆盖）：

- `SAMPLE_RATE=16000`、`TTS_SAMPLE_RATE=24000`、`SILENCE_SECONDS=1.5`、`SPEAK_THRESHOLD=400`、`PRE_ROLL_SECONDS=1.5`、`CONVERSATION_TIMEOUT=10.0`、`SKIP_UNTIL_SECONDS=0.5`。
- `VOICE_MODE=auto|aec|headset`、`ECHO_SCORE_THRESHOLD=0.3`、`AEC_BARGE_BLOCKS=6`、`AEC_BARGE_NOISE_FACTOR=16`。
- 唱歌：`SING_VOICE`、`SING_MODEL="1.2.6.1"`。
- 唤醒词模型目录 `KWS_MODEL_DIR` 与关键词文件 `KWS_KEYWORDS_FILE`（用户缓存目录）。

### 6.2 长期记忆（SQLite）

- 文件：`xiaohe_memory.db`。
- 表：`user_facts(key TEXT PRIMARY KEY, value TEXT)`，KV 结构。
- 写入入口：`save_user_info` 工具、`SettingsService.save_sender_email`。
- 旧数据迁移：首次使用且 SQLite 为空时，从 `xiaohe_memory.json` 的 `user_info` 字典读取并写入 SQLite（只读旧 JSON，不修改）。
- 组织进系统提示词：`LongTermMemory.get_context()` 生成「你已知关于用户的信息」列表，拼进 `BASE_SYSTEM_PROMPT`。

### 6.3 短期记忆（内存）

`ShortTermMemory` 维护 OpenAI 消息列表，初始为 `[{"role":"system","content": system_prompt}]`：

- 固定保留：system 消息 + 第一条用户消息（原始需求锚点）。
- 裁剪：`max_messages=60`、`max_chars=60000` 双预算，从最新往回保留。
- 完整性：若裁剪边界落在 `tool` 消息上，向前补一条 `assistant(tool_calls)`。

### 6.4 歌曲缓存（JSON）

- 文件：`xiaohe_song_cache.json`。
- 结构：`{"songs": {song_name: {"lyrics": str, "pcm_base64": str}}}`。
- 音频以 base64 内嵌，命中缓存直接播放，避免重复调用唱歌 API。

### 6.5 后台任务登记（JSON）

- 文件：`xiaohe_background_jobs.json`，由 `execute_powershell(background=true)` 写入，`stop_background_process` 读取。
- 记录项：`pid`、`command`、启动时间、日志路径；最多保留 20 条。

### 6.6 MCP 配置（JSON）

- 文件：`xiaohe_mcp.json`，结构 `{"servers": [ {name,url} | {name,command,args,env} ]}`。
- 加载失败 / 格式不对时返回 `[]`，不影响启动。
- 当前实例配置了 3 个企业微信 HTTP server（msg / todo / schedule）。

### 6.7 密钥（Windows 凭据管理器）

- `SecretStore`，服务名 `xiaohe`。
- 目前保存：`QQ邮箱授权码`（`SettingsService` 写入，`send_email` 读取；旧记忆中的授权码会迁移到 keyring）。

---

## 7. 关键流程

### 7.1 启动流程（app/main.py）

1. `reconfigure_stdio_utf8()` 重配 stdout/stderr 为 UTF-8。
2. 创建 `QApplication`，`setQuitOnLastWindowClosed(False)` 保证关窗后托盘常驻。
3. 创建 `LongTermMemory` 与 `SettingsService`。
4. 检查 `missing_env(REQUIRED_START)`：缺 `DEEPSEEK_API_KEY` 时打开首次设置引导窗，保存后自动重启（避免双击 exe 无反应）。
5. `build_chat_service()` 装配聊天服务，创建 `ChatWindow`。
6. 创建 `PetWindow`（右下角）、`SettingsWindow`、托盘。
7. 若 `SPEECH_API_KEY` 缺失则语音功能跳过；否则 `_setup_voice()` 装配语音（失败也只降级为纯文字）。
8. 进入 `app.exec()` 事件循环。

### 7.2 文字聊天流程

1. 用户回车 → `ChatInputArea.submitted` → `ChatWindow._on_submit`。
2. 添加用户气泡，启动 `QThread + ChatWorker`。
3. `ChatWorker.run()` 调 `chat_service.stream(text, is_cancelled=线程中断检查)`。
4. `ChatService.stream()`：若有 pending 确认先处理；否则 `memory.add(user)` 后进入 `AgentRuntime.run_stream()`。
5. `run_stream()` ReAct 流式循环：
   - 单次调用 `llm.stream_with_tools()`，同时接收文本和工具调用事件；
   - `content` 事件逐段 `yield`；
   - 工具轮结束时预检整批调用，必要时暂停确认；执行后写回完整 tool 消息组并进入下一轮；
   - 最终答案轮把完整回复写入 memory 并结束。
6. UI 侧：`chunk` 信号增量填充最后一条助手气泡；末尾瞬态活动气泡显示当前真实步骤（分析任务、执行具体工具、整理结果、生成回复），完成、失败或取消后清除，不显示耗时。
7. 用户点「打断」→ `QThread.requestInterruption()`；取消检查传入流式循环和工具子进程。窗口保持「停止中」直到 QThread 真正退出，未提交的本轮记忆会回滚。

### 7.3 语音对话流程（VoiceService 状态机）

状态：`idle → thinking(问候) → speaking → listening → thinking → speaking → ... → idle`

1. `idle`：音频块持续喂给 `wakeword.process()`；检测到唤醒词 → `_wake()`。
2. `_wake()`：发布 `EVT_WOKE`，启动 `VoiceGreetingWorker` 合成「我在。」→ `_speak()` → `listening`。
3. `listening`：用 `pre_roll` 滚动保留近段音频；响度超过 `speak_threshold` 开始录音；静音超过 `silence_seconds` 判定一句话结束 → `thinking`。
4. `thinking`：`VoiceThinkWorker` 在后台线程执行 `ASR.transcribe → strip_wake_word → classify_utterance → ChatService.chat（非流式 ReAct）→ TTS 或取唱歌音频`。
5. 分类结果：
   - `empty` → 播「没听清，请再说一遍。」
   - `chat` → 调用 Agent，若本轮产生唱歌音频则直接播放歌曲，否则 TTS 合成回复。
   - `end` → 播告别语，发布 `EVT_ENDED`，`_no_barge=True`，播完回 `idle`。
   - `clear_memory` → `chat_service.clear()`，回复已遗忘。
6. `speaking` 结束回 `listening`；连续对话超时（`conversation_timeout`）无输入回 `idle`。
7. 用户关闭聊天窗 → `on_window_hidden`：停止发声、回到待唤醒；思考中则设 `_suppress_audio`（只出文字不出声）。

### 7.4 打断（barge-in）与 AEC

- **headset 模式**（耳麦无回声）：`listen_while_speaking=True`，播放中也监听，持续人声超过 `barge_in_min_seconds` 即打断。
- **auto 模式**：启动后后台线程做 chirp 校准——warm 2s → 测底噪 0.5s → 播 1.6s 扫频 + 尾巴 → `EchoCanceller.calibrate()` 估延迟并离线训练 NLMS；`echo_score >= 0.3` 才启用 AEC，否则走耳麦打断。
- **aec 模式**：强制启用 AEC。
- **AEC 运行时**：`FullDuplexStream` 同一回调同时给出 `(mic_bytes, played_bytes)`；`EchoCanceller.process(mic, played)` 返回残余与是否打断；连续多块满足残余/能量规则才判打断，避免机器人回声自聊。
- **延迟漂移**：后台线程每 1.5s `retrack()` 重估延迟，应对蓝牙 / MME 延迟漂移。
- 打断成功后：停播 → 用近段音频（残余/原始）作为录音开头 → 回 `listening` 继续说完。

### 7.5 Agent 工具执行与安全分级

1. `ToolRegistry` 给 LLM 提供所有工具的 OpenAI function schema。
2. LLM 返回 `tool_calls` → `_normalize_tool_calls` → 解析参数。
3. `permission_mode == PERMISSION_ASK` 时，先对整批调用运行 `registry.needs_confirmation()`；任一需要确认则保存整批 `self.pending`，提示中逐项列出全部工具及参数摘要。
4. 用户回复经 `confirmation_decision()` 做整句匹配；只有「确认 / 确定 / 同意 / 继续」等明确回复才会执行，「取消 / 放弃 / 停止」等明确回复会放弃。
5. `_execute_tools()` 逐个执行并写回完整的 `assistant(tool_calls)` + 对应 `tool` 结果组；被取消的回合恢复既有短期记忆。
6. 各工具安全策略：
   - `execute_powershell`：`classify_powershell_risk()` 三档——仅 `Get-Date` / `Get-Process` 等简单只读命令为 `safe`，未知命令默认 `dangerous`，禁止模式为 `forbidden`。前台命令 15s 超时、输出截断 2000 字。
   - `execute_python`：`check_code_safety()` 用 AST 检查导入和危险调用；未知模块默认 `dangerous`，语法错误也按危险处理。子进程 10s 超时、支持取消，且只继承最小系统环境变量。
   - Python/PowerShell 前台进程在 Windows 下加入 Job Object；取消或超时时终止整棵进程树。
   - `read_file` / `write_file`：仅允许注册时指定的文件根目录，拒绝目录外路径、`.env`、密钥文件和长期记忆数据库；读取采用有界前缀，不先加载整个文件。
   - `stop_background_process`：接收 pid/port，收集进程快照与端口持有者，解析整棵进程树（含 socket 被存活子进程继承的情形），`taskkill /T /F` 杀树并复查端口；属危险操作需确认。
   - MCP 工具：默认全部登记确认（`make_mcp_confirmer`），防止外部能力未经验证直接执行。
7. 代码内明确说明：当前是保守静态分级与目录边界，**不是操作系统沙箱**。

### 7.6 MCP 工具接入流程

1. 启动时 `load_mcp_servers(xiaohe_mcp.json)` 读取配置。
2. 对每个 server 调 `make_mcp_client()`：有 `url` 走 `HttpMCPClient`（streamable HTTP），否则走 `StdioMCPClient`（stdio）。
3. 客户端内部用常驻 asyncio 事件循环线程 + `run_coroutine_threadsafe`，把异步 MCP 会话桥接成同步 `list_tools()/call_tool()`。
4. `register_mcp_provider()` 清洗每个工具的 input_schema（去 title、解析 `$defs`、`anyOf` 等降级 object）并注册进 `ToolRegistry`，默认登记确认。
5. 单个 server 失败只记录日志并降级，不阻塞主流程。
6. MCP 返回结果经 `result_to_text()` 文本化，并递归剥除 `extra_identity_context` 等敏感字段。

### 7.7 唱歌流程

1. `sing_song(song_request, song_name)`：先查 `SongCache`，命中直接交给 `TurnAudio` 或 player 播放。
2. 未命中：`tts.synthesize(song_request)` 把点歌请求合成 16k 请求语音 → `music.sing(request_audio)` 调火山 Duplex `enable_music` 生成 `(歌词, 24k PCM)`。
3. 写缓存，把 `(歌词, PCM)` 交给 `on_song`（即 `TurnAudio.set`）。
4. 文字链路在回复完成后 `play_turn_audio()` 播放（24k）；语音链路在 `VoiceThinkWorker` 中 `take_turn_audio()` 取走并作为本轮回放音频。

### 7.8 设置保存流程

1. `SettingsWindow` 从 `SettingsService.read()` 拉取 `.env` + 长期记忆（发件邮箱）+ keyring（授权码）。
2. 用户保存 → `SettingsService.save()`：env 键写回 `.env`（保留注释与未管理行）、发件邮箱写长期记忆、授权码非空时写 keyring。
3. `SettingsWindow` 发 `restart_requested` → `restart_app()` 用 `QProcess.startDetached` 拉起新进程后 `os._exit(0)`。

---

## 8. 容错与降级

- **启动最小依赖**：只要求 `DEEPSEEK_API_KEY`；缺省打开引导设置窗而非静默退出。
- **语音降级**：`SPEECH_API_KEY` 缺失或语音装配抛异常，只打印日志并退化为纯文字聊天。
- **AEC 降级**：校准失败时 `voice.aec` 保持 None，退化为「播放中忽略麦克风」。
- **MCP 降级**：单 server 失败不影响其余功能；配置文件缺失/解析失败返回空列表。
- **编码容错**：`safe_print` 处理 GBK stdout 与 pythonw 下 stdout 为 None；日志输出不打断主流程。
- **音频/工具输出截断**：PowerShell/Python 输出、文件读取等均有长度上限，避免撑爆上下文。
- **短期记忆裁剪**：防止超长工具结果挤掉历史。

---

## 9. 测试

`tests/` 为 `unittest` 套件，运行方式 `python -m unittest discover -s tests`。覆盖：

- 核心逻辑：`test_agent.py`（ReAct）、`test_chat_service.py`、`test_voice_service.py`、`test_memory_service.py`。
- 能力适配：`test_llm.py`、`test_asr_tts.py`、`test_wakeword_ability.py`、`test_music.py`、`test_fullduplex.py`、`test_aec.py`。
- 工具与安全：`test_tools.py`、`test_powershell.py`、`test_code_safety.py`、`test_stop_background_process.py`、`test_mcp_client.py`、`test_mcp_tools.py`。
- UI 与工程：`test_chat_window.py`、`test_settings_window.py`、`test_tray.py`、`test_project_layout.py` 等。

---

## 10. 打包与运行

- 开发运行：`python app/main.py`（项目根目录下，不依赖 IDE/PYTHONPATH）。
- 打包：`pyinstaller --noconfirm xiaohe.spec`，产物 `dist/xiaohe/xiaohe.exe`（onedir）。
- 打包约束：`console=False`；只打 UI 资源与离线唤醒词模型；不打 `.env`、记忆库、缓存、日志等个人数据；剔除 sherpa 附带的 ICU DLL 避免与 Qt6Core 的 ICU 版本冲突。
- 分发版数据位置：`.env` 等运行数据放在 exe 同目录（`_runtime_root()`）。

---

## 11. 需要留意的点

- `web_search` 当前为**模拟数据**实现，尚未接真实搜索 API。
- `query_database` 是**内存 SQLite 演示表**（products 4 行），进程重启即重置。
- 安全分级是命令/代码字符串黑名单，非沙箱；工具层注释已明确这一点。
- 当前 MCP 配置文件内嵌了企业微信 HTTP server 的 apikey，属敏感信息，不建议随代码分发（本架构说明未记录其值）。
- 测试用标准库 `unittest`，`pyproject.toml` 不额外声明测试/开发依赖。
