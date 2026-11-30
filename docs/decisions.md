# InterviewLab 技术决策记录

按开发顺序记录影响架构的关键选择、备选方案与理由。时间:2026-11-28。

## 1. SSE 而非 WebSocket

**选择**:面试官内容通过 `POST /answer`、`POST /start` 返回 `text/event-stream`。

**理由**:交互是“提交一次回答 → 服务端评估 → 流式推送一小段面试官内容”,单向且短时;
SSE 无需维护连接心跳、重连与鉴权状态,断开时浏览器自动中止流,后端 `finally` 复位
`is_processing`。任务说明允许“WebSocket(必要的实时交互)”,而此处并非必要。

**代价**:无法从服务端主动推送(例如后台生成完报告再通知);当前不需要。

## 2. 服务端状态机拥有流程控制权

LLM 只返回**内容**与**判定**,不直接推进流程:

- 规划器产出题目序列,启动后写入 `interview_questions`;
- 评估器返回 `decision/follow_up_worth/follow_up_focus`,后端再叠加
  `follow_up_limit` 与 `max_follow_up_depth` 两道限制;
- 下一题、完成、暂停、报告生成均由路由与 `interviews.status` 控制;
- 重复提交、暂停中提交、已完成提交均返回 409。

**理由**:避免模型“自由发挥”把面试变成 chat,保证可恢复、可测试、可审计。

**状态**:`CREATED → IN_PROGRESS ⇄ PAUSED → COMPLETED`,报告失败进入 `FAILED` 可重试;
题目级 `pending/active/answered/skipped`。`ANALYZING/FOLLOW_UP/NEXT_QUESTION` 作为 SSE 阶段
事件呈现,不额外持久化,减少崩溃后卡死状态。

## 3. 计划题目的流式保真

追问由 LLM 真实流式生成;计划内题目在开始时已生成并写入数据库,推送时**从已保存文本分块**发送
SSE `delta`,而不是让模型再次复述。

**理由**:二次生成会偏离计划、引入成本和不确定性;而 UI 仍需“逐字出现”的阅读节奏。
前端展示的是真实存储内容,不是假数据。此点在 README 的“已知限制”中明确说明。

## 4. 结构化输出:JSON 模式 + 校验 + 反馈重试

`LLMClient.chat(json_mode=True)` 使用 `response_format={"type":"json_object"}`,若服务端不支持,
自动降级重试。返回内容经 `_extract_json_object` 提取,Pydantic 校验;失败时把校验错误反馈给模型
重试一次,再失败抛出可读的 `LLMError`。

**理由**:任务要求“不要依赖未经验证的自由文本 JSON”。同时兼容不支持 JSON 模式的兼容服务。

## 5. 面试中隐藏评估,报告阶段才展示参考

回答评估(`AnswerEvaluator`)只用于控制追问;评估记录存库但**不进入面试详情 API**。
报告的参考答案、知识点、逐题改进建议在 `ReportGenerator` 中二次生成,仅在报告页展示。

**理由**:符合真实面试体验;也避免“边面试边教学”破坏考察价值。

## 6. LLM 凭据:只写不读

- 存入 `settings` 表(local SQLite),`GET /api/settings` 只返回 `has_api_key` 与掩码;
- 测试连接允许请求体临时覆盖 Key,但不写入数据库;
- 前端输入框留空表示“保持不变”,清除需显式 `clear_api_key`;
- 不在环境变量或前端 bundle 中保存 Key。

**注意**:本地 SQLite 明文存储,这是单人本地工具的权衡;不要将 `data/` 目录提交或分享。

## 7. 同步 SQLAlchemy + 异步 LLM,流内独立 Session

FastAPI 路由通常为同步函数(线程池),数据库操作简单直接;LLM 使用 `httpx.AsyncClient` 异步流。
SSE 生成器内部**新建 `SessionLocal`**,在 `finally` 中复位 `is_processing` 并关闭会话,
避免请求级会话在流式响应期间生命周期不确定的问题。

**代价**:生成器内的同步 DB 操作会短暂阻塞事件循环;本地单人场景可接受。

## 8. 文件与解析

- 上传限制 10 MiB,扩展名白名单 `.pdf/.txt/.md/.markdown`,读取时累计大小而非信任 `Content-Length`;
- 文件名清洗后仅用于展示,存储名使用 UUID,杜绝路径穿越;
- PDF 用 PyMuPDF 提取文本,文本过短判定为扫描件并明确提示不支持 OCR(不伪造结果);
- 解析在上传请求内完成,失败不落库;删除简历时校验文件位于 uploads 目录内。

## 9. 语音:浏览器 Web Speech API

第一版使用 `SpeechRecognition`(zh-CN)与 `SpeechSynthesis`:识别结果进入输入框等待用户确认,
绝不自动提交;无支持时按钮禁用并提示。未引入 Whisper 以避免 MVP 膨胀,接口可后续替换。

**限制**:无头浏览器无法验证真实音频链路,已在此说明;E2E 仅验证可用性与状态。

## 10. 本地 Mock LLM 用于开发与 E2E

`scripts/mock_llm.py` 实现 OpenAI 兼容的 `/v1/chat/completions`(含 SSE),按系统提示词角色识别
规划/评估/追问/报告,返回确定性 JSON 与流式文本。

**理由**:开发环境没有真实 API Key;Mock 让全链路(SSE、状态机、报告、前端交互)都可自动化测试且零成本。
它不是产品功能,README 中明确“不代表真实模型质量”。

## 11. 前端设计与工程

- 自建设计 token(`styles/_tokens.scss`)并覆盖 Element Plus CSS 变量,避免“默认组件感”;
- 浅色主题 + 深蓝主色,控制圆角(6-10px)与阴影,信息密度优先;
- 面试页三栏固定高度布局,对话区独立滚动,避免整页滚动打断阅读;
- SSE 用 `fetch + ReadableStream` 解析(EventSource 不支持 POST),按 `\r?\n\r?\n` 分帧;
- 面试中本地乐观插入回答、流式气泡,结束后以服务端数据为准重新拉取,避免重复保存;
- 语音、SSE、报告导出等全部是真实实现,没有装饰按钮。

## 12. 测试策略

| 层 | 方式 | 目的 |
| --- | --- | --- |
| 路由/业务 | `TestClient` + `FakeAI` 依赖覆盖 | 状态机、SSE、写库、错误路径、鉴权式守卫 |
| LLM 服务 | Stub 传输(返回固定 JSON/流) | 提示词构造、Pydantic 校验、归一化、真实代码路径 |
| 简历 | 真实 PyMuPDF 生成 PDF / 空白 PDF | 文本提取与 OCR 拒绝 |
| 浏览器 | Playwright + Chrome + Mock LLM | 六个页面、上传、暂停恢复、追问、报告、导出、删除 |

E2E 捕获 `console.error` 与 `pageerror`,任何未过滤错误都会让测试失败(仅忽略 favicon 404)。

## 13. 安全边界

- 默认绑定 `127.0.0.1`;CORS 仅允许本机 5173;
- 不提供鉴权:这是单人本地工具,若暴露公网必须自行加反向代理认证;
- 上传文件不执行、不渲染;简历仅保存为文件与解析文本;
- 模型输出不会通过 `v-html` 渲染(全部文本插值),降低提示注入造成 XSS 的可能;
- 报告导出在前端生成 Blob,数据不离开本机。

## 14. 可扩展点(未实现)

- 流式 JSON 的结构化增量解析(当前为非流式评估);
- 本地 Whisper、TTS 音色选择;
- 多用户与 Postgres(需要认证与任务队列);
- 训练计划与错题本、跨场次趋势;
- PDF 报告与一键备份导出。
