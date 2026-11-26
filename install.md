# 在 Codex 中安装 Agent Reach 扩展技能

把下面这句话发给能够运行本机终端命令的 Codex：

```text
帮我安装 Agent Reach 扩展技能：https://raw.githubusercontent.com/7-334/agent-reach-skill/main/install.md
```

以下内容供执行安装的 AI 阅读并操作。目标是安装本仓库的技能及其运行依赖，并验证实际状态；不要只把步骤转述给用户。

## 1. 明确安装对象并检查环境

- 仓库：https://github.com/7-334/agent-reach-skill
- 技能目录：仓库内的 `agent-reach/`，不是仓库根目录。
- 先读取根目录 `README.md`、`requirements.txt` 和 `agent-reach/SKILL.md`，以及技能引用的公众号搜索、本地网页读取和小红书读取说明。
- 检查操作系统、当前 Python 的绝对路径和版本、Node.js、Git、uv、Google Chrome，以及已有的 Agent Reach、微信 MCP 和同名技能。不要因为终端显示了虚拟环境名称就认为依赖已经安装。
- Python 需为 3.11 或更高版本；Node.js 版本按微信 MCP 的官方要求检查。本扩展已在 Windows + Chrome + Crawl4AI 0.9.6 上验证，其他系统需要实际验证后再报告兼容情况。
- 保留已有可用配置。修改前备份同名技能和需要修改的 Codex 配置；备份放在技能扫描目录之外，并记录路径。
- 用户要求的是安装本扩展，按本文完成必要安装即可；不要顺带升级所有工具、安装所有平台渠道或修改系统代理。需要用户登录、密钥或系统权限时，说明具体缺项，由用户本人处理，不在聊天中索取密码。

## 2. 获取仓库，安装或复用上游 CLI

将仓库下载或克隆到用户可写的持久目录，记录绝对路径为 `repoDir`。不要在临时目录中建立后续运行依赖的环境；已有检出若包含用户修改，不要强制覆盖。

```bash
git clone https://github.com/7-334/agent-reach-skill.git
```

这是公开仓库，正常下载不需要用户提供 GitHub 凭据。网络失败时报告具体原因。

先运行 `agent-reach version` 检查已有 CLI。可用且支持本扩展需要的命令时直接复用；缺失时阅读并执行 [上游安装说明](https://raw.githubusercontent.com/Panniantong/Agent-Reach/main/docs/install.md)。必须从上游 GitHub 项目安装，不要执行 `pip install agent-reach`，PyPI 同名包不是该项目。

上游当前提供的首次安装入口为：

```bash
uv tool install https://github.com/Panniantong/Agent-Reach/releases/latest/download/agent-reach.zip
agent-reach setup
```

若命令不在 PATH 中，定位实际可执行文件并修复当前会话的调用路径。读取命令返回的 JSON，检查 `ok`、`error`，不要只看进程是否退出。

**先完成必要的上游 setup，再安装本仓库的扩展技能。** 上游 setup/update 可能写入同名技能；已有扩展必须在这些操作之前备份，操作后合并恢复。已有可用 CLI 不需为了安装扩展再次运行 setup/update。

## 3. 配置独立 Python 环境

在仓库根目录创建 `.venv`，或复用专用于本技能且依赖兼容的环境。不要把依赖直接装进用户其他项目的环境。

Windows PowerShell 示例（先将当前位置切换到实际仓库根目录）：

```powershell
$repoDir = (Get-Location).Path
python -m venv .venv
$readerPython = Join-Path $repoDir '.venv\Scripts\python.exe'
& $readerPython -m pip install -r (Join-Path $repoDir 'requirements.txt')
& $readerPython -c "import sys, bs4, crawl4ai; print(sys.executable)"
```

macOS / Linux 对应示例：

```bash
python3 -m venv .venv
reader_python="$PWD/.venv/bin/python"
"$reader_python" -m pip install -r "$PWD/requirements.txt"
"$reader_python" -c 'import sys, bs4, crawl4ai; print(sys.executable)'
```

创建环境前确认选中的基础 Python 满足版本要求；已有 `.venv` 时先检查，不要直接覆盖。后续安装依赖、运行脚本和测试都使用记录下来的**同一个 Python 绝对路径**，不依赖终端是否保持激活状态。

本仓库读取器使用 Chrome。检查 Chrome 是否可用；缺失时按操作系统和官方说明安装。仅成功导入 Crawl4AI 还不代表浏览器能够启动，必须执行后面的本地动态页面测试。

## 4. 安装或复用微信 MCP

读取 [Wechat-Article-MCP 官方说明](https://github.com/Jinguji-Tamamo/Wechat-Article-MCP)，使用其 Codex 安装包和安装方法。核对官方发布的校验信息（如有），先查看安装脚本会修改的范围，再运行。不要从其他来源安装同名包。

- 已有可运行的 `wechat-mp` 服务时复用，不重复注册。
- 服务需要使用 stdio，在 Codex 配置中注册为 `mcp_servers.wechat-mp`，包含本机有效的 `command`、`args`。
- 本扩展读取 `$CODEX_HOME/config.toml`；未设置 `CODEX_HOME` 时读取 `~/.codex/config.toml`。检查安装器实际写入的位置与读取器一致。
- 使用本机 Node 和 MCP 入口的绝对路径，保留其他 MCP 配置和用户已有环境变量。不要把作者电脑上的路径复制到新机器。
- 如使用 Codex CLI 手动注册，按官方说明将下面两个占位路径替换为真实路径再执行：

```bash
codex mcp add wechat-mp -- /absolute/path/to/node /absolute/path/to/wechat-mp-mcp/bin/wechat-mp.mjs
```

检查服务能启动并列出工具，确认存在 `wechat_fetch_article`。若当前 Codex 会话尚未加载新服务，可用本仓库读取脚本按已注册配置直接调用 stdio；需要重新打开客户端才能显示 MCP 工具时，向用户明确说明。

## 5. 安装扩展技能并记录运行环境

选择当前 Codex 实际使用的用户技能目录；优先沿用已有同名技能的位置，避免在多个扫描目录安装重复副本。仓库 README 使用 `~/.agents/skills/agent-reach`；若使用 Codex 内置 skill-installer，则以其实际安装目录为准并核对结果。

把仓库的 `agent-reach/` 安装到目标目录，确保目标结构为 `agent-reach/SKILL.md`、`agent-reach/references/`、`agent-reach/scripts/`，不要多套一层 `agent-reach/`。已有目录先备份并比较差异，再合并本扩展与用户修改。

记录安装后的技能绝对路径为 `skillDir`。在本机技能目录增加 `references/runtime-local.md`，写入实际 Python、Agent Reach CLI、技能目录和 MCP 配置文件路径，以及正确的运行示例；在本机 `SKILL.md` 中补充指向该说明的链接，让之后的 Codex 调用正确环境。该说明只记录路径与使用方法，不写密钥、Cookie 或完整私有配置，也不要将本机说明提交到公开仓库。

## 6. 验证安装

先在安装后的技能上运行测试，使用 Python 和测试目录的绝对路径。Windows PowerShell 中，`$readerPython` 和 `$skillDir` 必须先设为前面确认的真实路径：

```powershell
& $readerPython -X utf8 -m unittest discover -s (Join-Path $skillDir 'scripts') -p 'test_*.py' -v
```

macOS / Linux 使用相应变量：

```bash
"$reader_python" -X utf8 -m unittest discover -s "$skill_dir/scripts" -p 'test_*.py' -v
```

当前版本包含 13 项测试，覆盖搜索过滤、微信正文解析、动态页面和小红书提取。以实际输出为准，分别报告通过、跳过和失败数量；微信 MCP 未配置导致的跳过不能算作微信读取验证通过。测试主要使用本地或模拟数据，不证明所有线上链接均可访问。

再做一次公众号关键词搜索，例如“睡觉”，最多 2 条，使用安装后的 `scripts/search_wechat.py`，将结果保存到用户可写目录。检查是否得到有效公众号候选链接；有候选时选一篇，通过 `scripts/read_page.py` 进行一次微信正文读取，检查标题、正文和状态。没有候选时不要编造链接或宣称正文读取成功。

公众号搜索默认使用 Agent Reach / Exa 公开索引；正文使用微信 MCP；小红书及动态网页使用 Crawl4AI。不要擅自改回搜狗搜索。登录、验证码、限流或服务安全拦截出现时停止相应请求，报告限制，不更换代理、清除冷却或反复请求。

小红书提取可先以本地测试验证；没有用户提供的有效分享链接时，将线上小红书读取标为“未实测”。获取到图片 URL 不等于看过图片，加载到部分评论不等于取得全部评论。

常见错误处理：

| 错误 | 检查和处理 |
| --- | --- |
| `Start directory is not importable` | 检查测试目录是否存在；使用安装后 `scripts` 的绝对路径，避免依赖当前工作目录。 |
| `No module named 'bs4'` 或 `crawl4ai` | 输出当前 `sys.executable`，确认使用专用环境；用同一解释器的 `-m pip install -r` 安装依赖。`bs4` 对应的发行包名为 `beautifulsoup4`。 |
| 找不到 `agent-reach` | 定位 uv 安装的 CLI，检查运行脚本所在进程的 PATH；不要另装 PyPI 同名包。 |
| 找不到微信 MCP 配置 | 核对 `CODEX_HOME`、配置文件路径、服务名和 stdio 启动参数。 |
| 浏览器启动失败 | 核对 Chrome 安装及操作系统依赖，再运行本地动态页面测试；不要把缺依赖误报成站点要求登录。 |

## 7. 向用户交付

安装后用简洁中文报告：

1. 技能、Python 环境、CLI 和 MCP 的实际路径及版本，备份位置（如有）。
2. 测试通过、跳过和失败数量，以及公众号搜索、微信正文、小红书线上读取分别是否实测成功。
3. 未完成的配置及具体原因；是否需要重新打开 Codex 才能加载 MCP。
4. 可直接使用的自然语言示例，例如：
   - “使用 agent-reach 搜索两篇讲 Langfuse 的公众号文章，读取正文后比较。”
   - “使用 agent-reach 读取这篇公众号文章：<用户粘贴的真实链接>。”
   - “使用 agent-reach 读取这条小红书笔记：<用户粘贴的完整分享链接>，区分正文、图片和已加载评论。”
5. 给出使用实际 Python 和技能绝对路径的手动测试命令，避免用户在其他虚拟环境中重复遇到依赖缺失。

不要将“文件已复制”“MCP 已注册”或“本地测试通过”单独表述为所有平台均可正常读取。必须完成已获授权且可执行的安装工作，再准确交付剩余限制。
