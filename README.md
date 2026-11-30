# InterviewLab

本地运行的 AI 模拟面试工作台。上传简历、选择岗位与面试配置,由你配置的 LLM 扮演真实面试官:
按计划提问、根据回答动态追问、结束后生成基于真实对话的面试报告。所有数据保存在本机 SQLite 与本地目录,
不需要注册账号,不依赖云端数据库。

![工作台](docs/screenshots/dashboard-filled.png)

## 功能

- **工作台**:真实统计(面试数、平均分、上次训练、能力维度)、7 个快速训练入口、最近面试、空状态。
- **创建面试**:岗位/公司/候选人口径、三种面试模式、难度与风格、题量(5/10/15/20/自定义)、可选时长、
  简历上传(PDF/TXT/Markdown,解析预览/替换/删除)、岗位 JD、16 个考察范围多选 + 自定义主题。
- **AI 面试计划**:根据简历、JD、岗位、模式、难度生成结构化计划(Pydantic 严格校验,失败自动重试),
  每题包含主题、维度、难度、来源、考察目标与内部参考要点。
- **面试工作台**:状态机驱动;面试官开场、逐题提问;追问由 LLM 流式输出;答案分析只用于控制流程,
  不向用户泄露评分;暂停/恢复真正落库;结束/生成报告;计时与题目进度。
- **动态追问**:评估回答的准确性、完整性、深度、逻辑,决定是否追问、追问方向;追问次数与深度受配置限制。
- **面试报告**:综合评分、六个能力维度、优势/不足、逐题复盘(原题、追问、回答、得分、参考要点、知识点、
  改进建议)、五类改进计划;支持复制 / 导出 Markdown / 导出 HTML / 删除。
- **历史记录**:按岗位、状态、日期筛选,查看报告、查看完整对话、删除。
- **语音**:浏览器 SpeechRecognition 中文语音输入(识别结果先进入输入框,用户确认后提交);
  SpeechSynthesis 自动/手动朗读题目、停止朗读、语速配置;不支持时给出明确提示。
- **设置**:OpenAI 兼容 LLM 配置与连接测试(Key 只写不读、返回掩码)、面试默认参数、本地数据统计与清理。

截图见 [`docs/screenshots/`](docs/screenshots/):工作台、创建面试、面试中、追问、暂停、报告、历史、设置。

## 技术栈

| 层 | 技术 |
| --- | --- |
| 前端 | Vue 3 + TypeScript + Vite + Element Plus + Pinia + Vue Router + SCSS + Lucide |
| 后端 | Python 3.11 + FastAPI + Pydantic + SQLAlchemy 2 + SQLite |
| 流式 | HTTP SSE(面试官追问 / 下一题) |
| AI | OpenAI Chat Completions 兼容协议(DeepSeek / OpenAI / Ollama / vLLM 等) |
| 文档解析 | PyMuPDF(PDF)、UTF-8 / GB18030(TXT / Markdown) |
| 测试 | pytest(24 项) + Playwright(Chrome)浏览器 E2E |

## 目录结构

```
InterviewLab/
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI 工厂、统一错误响应、SPA 静态托管
│   │   ├── config.py          # 路径/端口/上传限制(localhost)
│   │   ├── database.py        # SQLite engine / session / FK pragma
│   │   ├── models.py          # 7 张表:interviews/questions/messages/evaluations/reports/resumes/settings
│   │   ├── schemas.py         # Pydantic 请求/响应 + LLM 结构化输出模型
│   │   ├── prompts.py         # 面试官/评估器/规划器/报告器提示词
│   │   ├── routers/           # interviews/resumes/settings/dashboard/system
│   │   └── services/          # llm_client, planner, interviewer, evaluator, reporter,
│   │                          # resume_parser, settings_service, ai(依赖注入门面)
│   ├── tests/                 # 24 项自动化测试(Mock LLM,不花钱)
│   ├── requirements.txt
│   └── run.py
├── frontend/
│   ├── src/
│   │   ├── views/             # 6 个页面
│   │   ├── components/        # PageHeader / StatusTag / ScoreRing / DimensionBars / EmptyState
│   │   ├── api/               # fetch + SSE 客户端
│   │   ├── stores/            # Pinia 设置与健康状态
│   │   ├── composables/       # 语音识别 / 语音合成
│   │   └── styles/            # 设计 token 与全局样式
│   └── vite.config.ts         # /api 代理到 127.0.0.1:8000
├── data/                      # 本地数据库、上传的简历(已 gitignore)
├── docs/                      # 截图与技术决策
├── scripts/
│   ├── mock_llm.py            # 本地 OpenAI 兼容 Mock(开发/E2E)
│   └── e2e.mjs                # Playwright 浏览器端到端测试
└── README.md
```

## 快速开始

环境要求:**Python 3.11+**、**Node.js 20+**。以下命令均在 `E:\InterviewLab` 下执行。

### 1. 安装后端

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r backend\requirements.txt
```

### 2. 构建前端(生产模式,单端口)

```powershell
cd frontend
npm install
npm run build        # 产出 frontend/dist,后端会自动托管
cd ..
```

### 3. 启动

```powershell
cd backend
..\.venv\Scripts\python run.py
```

打开 <http://127.0.0.1:8000>。首次启动会自动创建 `data/interviewlab.db`。
服务默认只绑定 `127.0.0.1`,不会暴露到公网。

前端开发模式(热更新,可选):

```powershell
cd frontend
npm run dev          # http://127.0.0.1:5173,/api 代理到 8000
```

> 两种模式可以同时开;开发时访问 5173,生产/演示访问 8000。

## 配置 LLM

进入 **设置 → LLM 配置**,填写:

| 字段 | 示例 |
| --- | --- |
| API Base URL | `https://api.deepseek.com`、`https://api.openai.com/v1`、`http://127.0.0.1:11434/v1` |
| API Key | 你的密钥(本地 Ollama 等可留空) |
| 模型名称 | `deepseek-chat`、`gpt-4o-mini`、`qwen2.5:7b` |
| Temperature | 0.3 - 0.7 |

点击 **测试连接** 验证,再 **保存配置**。Key 保存在本地 SQLite,接口只返回掩码,不会进入前端 bundle,
也不会写进代码。创建面试前必须先配置 LLM。

**不想用真实 API 费用?** 仓库自带本地 Mock:

```powershell
# 终端 A
cd scripts
..\.venv\Scripts\python.exe mock_llm.py      # http://127.0.0.1:8010

# 终端 B(或在设置里)
# Base URL: http://127.0.0.1:8010/v1
# 模型: mock-model,API Key 留空
```

Mock 是确定性的,用于验证流程与界面,不代表真实模型质量。

## 数据库与本地数据

- 数据库:`data/interviewlab.db`(SQLite)
- 简历文件:`data/uploads/`
- 备份:直接复制整个 `data/` 目录;清除:设置页的「数据管理」,或停止服务后删除 `data/`。

表结构(节选,完整字段见 `backend/app/models.py`):

| 表 | 作用 |
| --- | --- |
| `interviews` | 面试配置、状态机字段、当前题目、追问限制、计划摘要 |
| `interview_questions` | 题序、题目、主题/维度/难度/来源、考察目标、内部参考要点、追问次数 |
| `interview_messages` | 面试官问题/追问/过渡、候选人回答,按 id 排序 |
| `interview_evaluations` | 每次回答的内部评估(流程控制用,面试中不返回给前端) |
| `interview_reports` | 总评分、摘要、维度、改进计划、完整报告 JSON |
| `resumes` | 原文件名、存储路径、解析文本 |
| `settings` | LLM 与面试默认配置(Key Value JSON) |

## API 概览

所有接口前缀 `/api`,错误统一为 `{"error": {"code", "message"}}`。

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/health` | 服务/数据库/LLM 配置状态 |
| GET/PUT | `/settings` | 读取/保存配置(Key 掩码) |
| POST | `/settings/test-llm` | 测试连接 |
| POST | `/resumes/upload` | 上传并解析简历 |
| GET | `/resumes`、`/resumes/{id}` | 列表 / 含全文详情 |
| DELETE | `/resumes/{id}` | 删除简历与文件 |
| POST | `/interviews` | 创建会话并生成面试计划 |
| GET | `/interviews` | 列表(岗位/状态/日期/分页) |
| GET/DELETE | `/interviews/{id}` | 详情(含题目与消息)/ 删除 |
| POST | `/interviews/{id}/start` | 开始,SSE 返回第一题 |
| POST | `/interviews/{id}/answer` | 提交回答,SSE 返回评估后的追问或下一题 |
| POST | `/interviews/{id}/next` | 跳过当前题 |
| POST | `/interviews/{id}/pause`、`/resume` | 暂停 / 恢复(持久化) |
| POST | `/interviews/{id}/finish` | 结束并生成报告 |
| GET/POST | `/interviews/{id}/report` | 读取 / 重新生成报告 |
| GET | `/dashboard` | 工作台聚合统计 |
| GET | `/data/stats`;DELETE `/data/interviews`、`/data/resumes` | 数据统计与清理 |

SSE 事件:`status`、`delta`、`question`、`progress`、`completed`、`error`、`done`。

## 状态机

```
CREATED ──start──▶ IN_PROGRESS ──answer──▶ (FOLLOW_UP | NEXT_QUESTION)
                       │  ▲                          │
                  pause│  │resume                    │
                       ▼  │                          ▼
                     PAUSED                    COMPLETED
                                                   │
                                          ReportGenerator
                                            成功│   │失败
                                               ▼   ▼
                                          COMPLETED FAILED(可重试)
```

- 题目级状态:`pending → active → answered / skipped`。
- 追问判定:评估器给出 `decision` + `follow_up_worth`,服务端再叠加 `follow_up_limit` 与
  `max_follow_up_depth` 双限制,不允许模型无限追问。
- `is_processing` 防止重复提交;流中断/异常时在 `finally` 中复位,会话仍可继续。
- 报告失败进入 `FAILED` 并记录原因,可在报告页重试生成。

## 测试

### 后端自动化(24 项,全部通过)

```powershell
cd backend
..\.venv\Scripts\python -m pytest -q
```

覆盖:健康检查、LLM 未配置拦截、设置保存与 Key 掩码/清除、TXT/MD/PDF 解析、扫描件 OCR 明确报错、
简历删除、创建/开始/追问(流式)/下一题/完成、追问上限、暂停恢复与状态守卫、评估失败恢复、
报告失败重试、报告缺失 404、删除面试、历史筛选、数据清理、LLM 服务的提示词与 JSON 校验(Stub 传输)、
真实 ReportGenerator 回归。

### 浏览器 E2E(Chrome + Playwright)

前置:后端运行在 8000、Mock LLM 运行在 8010、已执行 `npm run build`。

```powershell
node scripts/e2e.mjs
```

覆盖:设置 LLM 并测试连接 → 空工作台 → 上传简历 → 创建 5 题专项面试 → 暂停/恢复 →
连续回答直至完成(含追问)→ 生成报告并校验 82 分 → 导出 HTML/Markdown → 工作台统计 →
历史筛选 → 删除记录。截图自动写入 `docs/screenshots/`。

> 本机实测结果:**pytest 24 passed**;**E2E 全流程通过**(10 轮回答,含 5 次追问)。
> 可使用环境变量 `CHROME_PATH`、`BASE_URL`、`MOCK_LLM_URL` 调整。

## 技术决策

详见 [`docs/decisions.md`](docs/decisions.md)。要点:

- 使用 **SSE 而不是 WebSocket**:交互是单向的“提交回答 → 流式返回面试官内容”,SSE 更简单、无重连状态机。
- **计划先行 + 服务端状态机**:LLM 只负责内容与判定,流程推进、追问上限、状态转换由后端强制。
- 计划内问题的文本从**已保存的计划**分块流式推送,保证题目不会被模型改写;追问由 LLM 真实流式生成。
- 结构化输出使用 `response_format=json_object` + 提取 + Pydantic 校验 + 失败反馈重试。
- 面试中的评估结果**不返回前端**,报告页才展示参考答案与知识点。
- API Key 仅存本地库,响应只给掩码;测试连接可覆盖临时值但不落库。

## 已知限制

- **未用真实 LLM Key 做付费实测**:当前开发环境没有可用密钥。全链路已通过 OpenAI 兼容 Mock 验证,
  协议层与真实 DeepSeek/OpenAI 相同;首次使用请先在设置中测试连接。
- 语音识别/朗读依赖 Chrome / Edge 的 Web Speech。E2E 是无头浏览器,无法真实验证麦克风与扬声器,
  只验证了按钮可用性与状态;不支持时页面会明确提示。
- 扫描版 PDF 不支持 OCR,会返回清晰错误;可改用文本 PDF / TXT / Markdown。
- 暂停的面试会出现在历史记录中,状态为「已暂停」,点击「继续面试」即可恢复。
- 面试时长是配置元数据,不强制到时自动结束。
- 无账号体系、无多用户隔离,仅适合本机个人使用;默认绑定 localhost,不要直接暴露公网。
- 暂停期间的计时展示在刷新后按 `started_at` 近似计算,不扣除暂停时长。
- 数据备份通过复制 `data/` 完成;暂未提供一键打包导出(单份报告可导出 Markdown/HTML)。
- SQLite 单写者模型,并发面试请求会被 `is_processing` 拒绝,适合个人串行使用。

## 打包给朋友(本地离线分发)

`InterviewLab-0.1.0.zip`(约 1.6 MiB)是可直接发给朋友的完整包:

- 已包含**预构建前端**(`frontend/dist`),朋友**不需要 Node.js**;
- 不含 `node_modules`、虚拟环境、数据库和日志,首次启动自动创建;
- 解压后双击 `start.bat`(Windows)或 `./start.sh`(macOS/Linux),打开 <http://127.0.0.1:8000>;
- 朋友需要 **Python 3.11+**,首次启动联网安装依赖,然后在「设置」填**自己的** LLM Key;
- 每个人的 `data/` 相互独立;包内附 `README_FOR_FRIENDS.md`。

重新生成压缩包:

```powershell
cd frontend; npm run build; cd ..
# 按需更新 dist-package 后,用任意工具把 dist-package/ 压缩为 zip
```

> 这是**本地单机版**:只监听 `127.0.0.1`,没有账号体系。不要把这份包直接部署到公网服务器;
> 若以后需要多人通过域名访问,必须先加登录鉴权、HTTPS 与调用限额。

## 后续扩展方向

- 语音:可插拔的本地 Whisper 转写、面试官 TTS 音色与停顿控制。
- 训练体系:能力趋势时间线、错题本、按知识点推荐训练、岗位题库。
- 报告:PDF 导出、对比两场面试的进步曲线、分享链接(需鉴权)。
- 工程:PostgreSQL/多用户、队列化长任务、LLM 调用重试与超时策略、Prompt 版本化。
- 模型:流式 JSON 校验、多模型路由(面试官/评估器/报告器使用不同模型)。
