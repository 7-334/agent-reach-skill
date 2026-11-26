# Agent Reach 技能扩展

基于 [Panniantong/Agent-Reach](https://github.com/Panniantong/Agent-Reach) 1.6.1 技能的个人扩展，面向 Codex。增加微信公众号搜索与正文读取，以及小红书、动态网页的 Crawl4AI 提取。此仓库不包含上游 Agent Reach CLI、Wechat-Article-MCP 服务或浏览器二进制。

## 读取路径

| 任务 | 默认方法 |
| --- | --- |
| 公众号关键词搜索 | Agent Reach / Exa 公开索引，筛选并去重公众号链接 |
| 公众号正文 | 已注册的 Wechat-Article-MCP |
| 小红书笔记 | Crawl4AI + 专用 DOM 提取，正文、图片引用、已加载评论分别保存 |
| 动态网页 | Crawl4AI，保存渲染 HTML、Markdown 和结构统计 |

所有操作只读。搜索摘要不等于已读全文；图片引用不等于图片解读；已加载评论不等于全部评论。遇到登录、验证码或限流时保留已有公开结果并报告限制。

## 前置依赖

- Python 3.11+、Google Chrome。
- 按 [Agent Reach 官方安装说明](https://github.com/Panniantong/Agent-Reach/blob/main/docs/install.md) 安装项目，使 `agent-reach` 命令在 PATH 中可用。不要安装 PyPI 上同名的无关包。
- 微信正文读取需另行安装 [Wechat-Article-MCP](https://github.com/Jinguji-Tamamo/Wechat-Article-MCP)，在 Codex 配置中注册为 `mcp_servers.wechat-mp`，使用 stdio 形式的 `command`、`args`。该服务还需其自身要求的 Node.js 版本。
- Python 依赖使用独立环境安装。此仓库经过 Windows + Chrome + Crawl4AI 0.9.6 验证；其他系统尚未完成集成验证。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

程序默认从 `~/.codex/config.toml` 读取 `wechat-mp` 配置；可通过 `CODEX_HOME` 指定 Codex 配置目录。不要把真实配置、Cookie、API Key 或爬取结果提交到仓库。

## 安装技能

推荐直接把下面这句话发给 Codex，由它按 [安装指南](install.md) 检查环境、安装依赖和技能并执行验证：

```text
帮我安装 Agent Reach 扩展技能：https://raw.githubusercontent.com/7-334/agent-reach-skill/main/install.md
```

以下为手动安装说明。

把本仓库的 `agent-reach` 文件夹复制到 `~/.agents/skills/agent-reach`。如果已有同名技能，先备份，再合并本地修改。上游 `agent-reach setup/update` 可能覆盖技能，更新后需检查扩展是否保留。

从技能目录运行（保持上述 Python 环境已激活）：

```powershell
python -X utf8 ./scripts/search_wechat.py '睡觉' --limit 5 --out ./request_result
python -X utf8 ./scripts/read_page.py '完整公众号文章链接' --out ./request_result
python -X utf8 ./scripts/read_page.py '完整小红书笔记分享链接' --backend crawl4ai --timeout 45 --out ./request_result
```

分享链接应保留原始查询参数。每次调用创建独立结果目录。详见 [技能主文件](agent-reach/SKILL.md)、[公众号搜索](agent-reach/references/wechat-search.md)、[小红书读取](agent-reach/references/xiaohongshu-reading.md)。

## 验证

以下命令从**仓库根目录**执行，且 `python` 必须指向已安装本仓库依赖的环境。若测试已安装的技能，请将 `-s` 后的路径替换为该技能 `scripts` 文件夹的绝对路径。

```powershell
python -X utf8 -m unittest discover -s agent-reach/scripts -p 'test_*.py' -v
```

测试包含本地动态页面、正文范围、评论计数、图片去重、验证页识别，以及搜索链接过滤。真实微信 MCP 解析测试只在已配置该服务时执行，其 HTTP 响应使用本地模拟数据；其他测试不访问真实社交平台。需要 Chrome 的测试会启动独立无头浏览器。

## 来源与许可

上游技能和引用说明来自 Agent Reach，保留 MIT 许可及原作者声明；本仓库扩展亦以 MIT 许可发布。Wechat-Article-MCP 和 Crawl4AI 是外部依赖，各自适用其项目许可，本仓库不重新分发其代码。
