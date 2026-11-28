# 小何（xiaohe）— 教学项目

好课优选「小何」：一个 Windows 桌面智能助手，基于 PySide6 + LLM（DeepSeek，OpenAI 兼容）实现，支持文字连续对话、function calling 工具调用、长期记忆与权限控制。

## 一、项目结构

```
xiaohe/
├── app/               # 入口 + 表现层（PySide6 GUI）
│   └── ui/            #   聊天窗、输入区、主题、Markdown 渲染、后台 Worker
├── services/          # 业务编排层（ChatService、短期/长期记忆）
├── agent/             # Agent 层（ReAct 运行时、提示词、工具注册表）
│   └── tools/         #   内置工具（文件读写、用户信息、系统信息、脚本执行、安全分级）
├── abilities/         # 能力适配层（LLM / MCP / ASR / TTS 等抽象接口与实现）
├── core/              # 基础设施层（配置、环境变量、事件、日志、密钥）
├── storage/           # 持久化层（SQLite）
├── config/            # 配置模板（.env.example、xiaohe_mcp.example.json）
├── scripts/           # 启动脚本（chat_ui.py 等）
├── tests/             # 单元测试（unittest）
├── ARCHITECTURE.md             # 架构设计文档
├── DEVELOPMENT_CONSTITUTION.md # 开发规则（TDD / 增量 / 低耦合等）
├── pyproject.toml              # 项目元数据与依赖
└── requirements.txt            # 依赖锁定清单
```

> 说明：`abilities/` 与 `agent/tools/` 下部分文件为架构预留的**空占位骨架**（仅模块 docstring），用于展现完整设计全貌，尚未实现。

## 二、环境准备（Python 3.10+）

```bash
# 1. 创建虚拟环境
python -m venv .venv

# 2. 激活（Windows Git Bash / CMD / PowerShell 见下）
#    Git Bash:  source .venv/Scripts/activate
#    CMD:       .venv\Scripts\activate.bat
#    PowerShell:.venv\Scripts\Activate.ps1

# 3. 安装依赖
pip install -r requirements.txt
```

> 若安装较慢，可加国内镜像：`pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/`

## 三、配置 API Key（必需）

本项目**不内置任何密钥**，支持两种配置方式（优先读第一种）：

**方式一：JSON 模型配置（推荐，支持自定义 OpenAI 兼容接口）**

```bash
cp config/xiaohe_models.example.json config/xiaohe_models.json
```

编辑 `config/xiaohe_models.json`，填入你自己的接口与 key：

```
[
  {
    "id": "模型ID",
    "name": "显示名称",
    "url": "https://你的接口/v1",
    "apiKey": "你的真实key"
  }
]
```

**方式二：环境变量（兼容旧配置）**

```bash
cp config/.env.example .env
```

编辑 `.env`，填入 `DEEPSEEK_API_KEY` / `DEEPSEEK_BASE` / `DEEPSEEK_MODEL`。

> ⚠️ `config/xiaohe_models.json` 与 `.env` 都已被 `.gitignore` 排除，请勿提交或分享给他人。

## 四、运行

```bash
# 启动图形界面聊天窗口（默认浅色主题）
python scripts/chat_ui.py

# 深色主题
python scripts/chat_ui.py --dark

# 命令行连续对话（无 GUI）
python scripts/chat_cli.py
```

## 五、运行测试

```bash
python -m unittest discover -s tests
```

## 六、核心能力概览

| 能力 | 说明 |
|------|------|
| 文字连续对话 | `ShortTermMemory` 维护多轮上下文，流式回复 |
| function calling | `AgentRuntime` 实现 ReAct 循环，模型自主调用工具 |
| 长期记忆 | SQLite 持久化，模型在合适时机调用 `save_user_info` 记忆个人信息 |
| 权限模式 | 「请求批准」/「完全访问」两档；确认前逐项展示整批工具调用 |
| 脚本安全分级 | Python 使用 AST 保守分级；PowerShell 按 safe / dangerous / forbidden 三档 |
| 文件边界 | 文件工具仅访问项目允许目录，并拒绝 `.env`、密钥和记忆数据库 |

更多实现细节详见 `ARCHITECTURE.md`。
