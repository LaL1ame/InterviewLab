# InterviewLab 给朋友的使用说明

你收到的是 **InterviewLab 本地 AI 面试工具**。它是一个完全运行在你自己电脑上的网页应用:
数据不会上传云端,只保存在本文件夹里。你和发送者各用各的,互不影响。

## 你需要准备什么

| 要求 | 说明 |
|---|---|
| 操作系统 | Windows / macOS / Linux 都可以 |
| Python 3.11 或更高 | **必须**,[下载地址](https://www.python.org/downloads/)<br>Windows 安装时请勾选 "Add Python to PATH" |
| Node.js | **不需要**;前端已经预构建好 |
| 一个 AI 模型服务的 Key | 必须能用;DeepSeek / OpenAI / 本地 Ollama 都可以 |
| 网络 | 首次启动需要联网安装 Python 依赖;之后面试时需要联网调用模型 |

## 怎么启动

先把整个文件夹解压/复制到任意位置(路径可以有中文,但不要放在 C:\Program Files 下),
然后:

**Windows**:双击 `start.bat`

**macOS / Linux**:
```bash
chmod +x start.sh
./start.sh
```

第一次启动会自动创建 Python 虚拟环境并安装依赖,需要 1-3 分钟。看到
`Starting InterviewLab on http://127.0.0.1:8000` 后,用浏览器打开:

```
http://127.0.0.1:8000
```

按 `Ctrl+C` 可以随时停止。下次启动会快很多。

> 如果 Windows 双击后窗口一闪而过,请在该文件夹的地址栏输入 `cmd` 回车,
> 然后运行 `start.bat`,这样能看到错误信息。

## 第一次用:配置 AI

打开网页后,点击左侧 **「设置」**,填写:

| 字段 | 填什么 |
|---|---|
| API Base URL | `https://api.deepseek.com`(推荐)<br>或 `https://api.openai.com/v1` |
| API Key | 你自己申请的密钥 |
| 模型名称 | `deepseek-chat` 或 `gpt-4o-mini` |

点 **「测试连接」**,看到“连接成功”就可以用了。

> 你的 API Key 只保存在本文件夹的 `data/interviewlab.db` 里,不会发给我们,
> 也不会出现在代码中。把文件夹发给别人时,记得先删除 `data/` 里的数据。

## 使用流程

1. **工作台** → 点「新建面试」或选一个快速训练场景
2. **创建面试** → 填目标岗位,可上传简历(PDF/TXT/MD),可贴岗位 JD
3. **开始面试** → AI 面试官逐题提问,答完会根据内容追问
4. **结束面试** → 生成报告,可导出 Markdown / HTML
5. **历史记录** → 随时回来看之前的面试

语音输入和朗读需要 Chrome / Edge,并允许麦克风权限。

## 常见问题

**Q: 要联网吗?**
A: 网页是本地的,但 AI 回答需要联网调用你配置的模型服务。

**Q: 数据存在哪?**
A: 全部在 `data/` 文件夹里(SQLite 数据库 + 简历文件)。想备份就复制这个文件夹。

**Q: 能用手机访问吗?**
A: 这是本地单机版,只监听 `127.0.0.1`。手机访问需要改代码并注意安全,
请先不要这么做。

**Q: 启动时报错 "Python was not found"?**
A: 没有安装 Python 或没有加入 PATH。重新安装并勾选 "Add Python to PATH",
或在命令行用 `py start.bat` 代替。

**Q: 提示端口 8000 被占用?**
A: 可能上一次的 InterviewLab 还在运行;关掉那个窗口,或者重启电脑后再试。

## 删除

直接删除整个文件夹即可,没有后台服务、注册表或其他残留。
