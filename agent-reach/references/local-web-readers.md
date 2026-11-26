# 本地网页增强

此扩展用于 Agent Reach 技能调度，未修改上游 Python 包，也未添加 `agent-reach wechat` 或其他 CLI 命令。

## 工具选择

- 公众号关键词搜索使用 [公众号搜索路径](wechat-search.md)：默认 Exa 搜索，微信 MCP 读正文。
- `mp.weixin.qq.com` 的文章优先用已注册的 `wechat-mp` MCP 的 `wechat_fetch_article`。工具未出现在当前会话时，用下面的脚本读取 Codex 已有注册配置并通过 stdio 调用同一服务器。
- 小红书笔记优先用 Crawl4AI；自动识别笔记 URL 并提取独立正文、笔记图片引用和已加载评论，详见 [小红书读取路径](xiaohongshu-reading.md)。
- 普通网页先按主技能使用现有读取能力；动态内容、懒加载或需要保存结构时用 Crawl4AI。用户明确要求 Crawl4AI 时直接用它。
- 同一链接已触发验证码、环境异常、登录要求、限流或工具安全拦截时停止，不把此扩展作为换后端绕过限制的路径。网络或解析失败可记录原因后换一次合适方法；不是无限重试。

## 调用方式

脚本只读页面，不导入浏览器 Cookie、不代登录、不更改系统代理。默认以独立无头 Chrome 运行 Crawl4AI。Python 3.11+；安装依赖后可同时运行两种后端；以下命令从技能目录执行。

```powershell
python -X utf8 ./scripts/read_page.py 'https://mp.weixin.qq.com/s/ARTICLE_ID' --out ./request_result

python -X utf8 ./scripts/read_page.py 'https://example.com/article' --backend crawl4ai --selector 'article' --wait-for 'css:article' --out ./request_result
```

`--backend auto` 默认微信用 MCP、其他 HTTP(S) 页面用 Crawl4AI。`--selector` 和 `--wait-for` 需根据页面确定，不随意猜正文选择器；不指定则读取整页。CSDN 已知正文容器可用 `#content_views`。可用 `--timeout 90` 调整本次执行期限（秒）。每次在 `--out` 下创建唯一子目录，不覆盖旧结果。没有 `--out` 时写入 `~/.agent-reach/read-results/`。

## 返回文件和判断

- `result.json`：统一摘要、来源后端、时间、质量标记和产物位置。
- `raw-result.json`：MCP 完整工具返回，或 Crawl4AI 完整序列化结果。
- `article.md`：后端提取的 Markdown，未经摘要截断。微信后端上限为 200000 字符，`truncated` 为真时仍须标记不完整。
- 小红书的 `article.md` 专门保存笔记部分；另有 `note.json`、`comments.json` 和 `full-page.md`，避免把整页推荐内容当成笔记。
- Crawl4AI 另保存 `page.html`（渲染后的 DOM HTML，不是 HTTP 原始响应字节）、`cleaned.html`、`structure.json`。结构记录范围内的标题、代码块、表格、链接和图片数量，以及文本在 Markdown 中的覆盖估计。

`status=ok` 表示取得了非空且没有已识别拦截信号的提取内容，**不保证全文完整**；`needs_review` 表示截断、正文很短或文本覆盖率偏低。`blocked` 和 `failed` 不可当作成功读取。查看 `warnings`，必要时核对正文首尾、章节、表格、代码和图片。图片链接不等于识别了图片中的文字；微信文章大量信息在截图时，须另行查看图片再总结。分段读取长 Markdown，不只看终端预览。

Crawl4AI 使用 JS 渲染、可选等待条件和有上限的滚动（最多 12 步），保留原始 Markdown，不使用内容裁剪过滤器。它不自动点击“阅读全文”、跨页或处理无限滚动；滚动和固定等待不证明所有内容加载完成。实现参数依据 [Crawl4AI 页面交互文档](https://docs.crawl4ai.com/core/page-interaction/)。

## 维护

依赖配置来自 `~/.codex/config.toml` 的 `mcp_servers.wechat-mp`，不会复制密钥到技能。不要把本机路径当成可移植安装包：换电脑需重新安装依赖并注册 MCP。

上游 `agent-reach setup/update` 可能覆盖技能。更新前备份整个本地技能目录，更新后检查并合并本地引用、路由和 `scripts/` 中的读取器及测试，勿直接以旧版主文件覆盖新版内容。更新前请自行备份本地扩展。
