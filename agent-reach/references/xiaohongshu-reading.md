# 小红书读取路径

## 直接读取笔记

优先调用本机 `scripts/read_page.py`，由 Crawl4AI 使用已有 Chrome 渲染，再用 `scripts/xiaohongshu_page.py` 从已返回 DOM 提取笔记。这个路径不调用 OpenCLI、不安装 CloakBrowser、不导入登录状态。

```powershell
python -X utf8 ./scripts/read_page.py '完整笔记分享链接' --backend crawl4ai --timeout 45 --out ./request_result
```

支持 `/explore/ID`、`/discovery/item/ID`、`/search_result/ID` 和 `xhslink.com` 短链接。保留原始 `xsec_token`、`xsec_source` 等参数，不自行改写 token 或删除参数；以浏览器实际重定向地址记录结果。不要把作者主页、推荐流或搜索页当成指定笔记。

无需为小红书指定 `--selector` 或 `--wait-for`。脚本保存整页 HTML，再以唯一 `.note-container` 下的 `#detail-desc` 提取正文；页面结构不匹配时报告未取得笔记，不拿整页文字兜底冒充正文。

## 结果文件

- `article.md`：笔记标题（若页面有独立标题）、正文与去重后的笔记图片引用，不包含推荐流、评论和导航。
- `note.json`：正文、作者、页面显示的时间标签、正文链接、图片引用、已加载评论及完整性标记。图片仅取笔记轮播区，排除头像与推荐图片；不保证尚未加载的轮播图已齐全。
- `comments.json`：已加载评论及回复，保留可取得的 ID 和父 ID。`loaded_comments_count` 包含已加载回复，不等于页面显示的总评论数；`comments_complete` 始终为 false。
- `full-page.md`、`page.html`、`raw-result.json`：原始提取依据。整页字符数不能作为笔记正文长度；以 `result.json.characters` 或 `note.json.characters` 为准。

正文可读而存在登录横幅，或只提示“登录查看全部评论”，不应把正文读取判为失败：保留公开正文，标明评论不全，停止获取受限部分。只有登录/验证页且无正文时报告 blocked，不切换账号或后端继续请求。仅有笔记图片时报告 needs_review，先查看图片再解释内容。图片链接不是 OCR 结果；图文总结或统计必须覆盖相关配图，未能查看时说明范围。

## 原生渠道保留的用途

`agent-reach xiaohongshu search` 用于站内搜索；`comments` 可在已配置、已授权的会话中按需读取已加载评论。用户明确指定原生接口时可使用，但先检查本机状态；缺依赖时报告缺项，不把普通读取变成安装任务。

本机曾出现原生 `agent-reach read` 小红书调用自动初始化 CloakBrowser、超过指定超时的情况。因此普通笔记阅读不默认经过该入口，也不先走 Jina/Exa 再逐层回退。需要原生浏览器操作时检查依赖是否已准备好，使用进程总时限并在超时后仅停止该次调用的子进程，避免残留后台安装；不要关闭用户浏览器。登录由用户本人完成。

## 验证范围

选择器来自本机真实页面样本，并有本地回归测试；平台改版、登录状态和网络环境仍可能影响结果。可直接对保存的 HTML 调用 `xiaohongshu_page.save_extraction` 检查解析，不必重新请求已经出现访问限制的页面。
