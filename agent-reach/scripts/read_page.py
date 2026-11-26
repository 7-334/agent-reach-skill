"""Read one page through registered Wechat MCP or local Crawl4AI; preserve artifacts."""
import argparse
import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import queue
import re
import subprocess
import sys
import threading
import time
import tomllib
from urllib.parse import urlparse
import uuid
from xiaohongshu_page import is_note_url, save_extraction


def save_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def assess(text, *, truncated=False, success=True, http_status=None):
    warnings = []
    # Inspect returned visible content, never scripts or arbitrary captcha assets in HTML.
    gate = ("当前环境异常，完成验证后即可继续访问", "访问过于频繁，请稍后再试", "verify you are human", "checking your browser")
    lower = text.lower()
    if http_status in (401, 403, 429) or (len(text) < 6000 and any(x in lower for x in gate)):
        return "blocked", ["Returned access restriction or verification page; stop this attempt."]
    if not success or not text.strip():
        return "failed", ["No usable body was extracted."]
    if truncated:
        warnings.append("Upstream reported truncated content.")
    plain = re.sub(r"!\[[^\]]*\]\([^\n]*?\)", "", text).strip()
    if len(plain) < 100:
        warnings.append("Very short text; inspect the saved body before summarizing.")
    return ("needs_review" if warnings else "ok"), warnings


def mcp_fetch(url, config, timeout):
    env = os.environ.copy()
    env.update(config.get("env", {}))
    proc = subprocess.Popen([config["command"], *config.get("args", [])],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, encoding="utf-8", env=env, cwd=config.get("cwd"))
    messages = queue.Queue()
    def receive():
        for line in proc.stdout:
            try:
                messages.put(json.loads(line))
            except ValueError:
                pass
        messages.put({"eof": True})
    def drain_errors():
        for _ in proc.stderr:
            pass  # Do not echo possible credentials from server diagnostic output.
    threading.Thread(target=receive, daemon=True).start()
    threading.Thread(target=drain_errors, daemon=True).start()
    deadline = time.monotonic() + timeout
    def send(message):
        proc.stdin.write(json.dumps(message, ensure_ascii=False) + "\n")
        proc.stdin.flush()
    def call(number, method, params):
        send({"jsonrpc": "2.0", "id": number, "method": method, "params": params})
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("MCP request deadline exceeded")
            try:
                message = messages.get(timeout=remaining)
            except queue.Empty:
                raise TimeoutError("MCP request deadline exceeded") from None
            if message.get("eof"):
                raise RuntimeError("MCP server closed its output before responding")
            if message.get("id") == number:
                if "error" in message:
                    raise RuntimeError("MCP protocol error: " + str(message["error"]))
                return message["result"]
    try:
        init = call(1, "initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                    "clientInfo": {"name": "agent-reach-local-reader", "version": "1.0"}})
        send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        listing = call(2, "tools/list", {})
        if not any(t["name"] == "wechat_fetch_article" for t in listing["tools"]):
            raise RuntimeError("Registered MCP has no wechat_fetch_article tool")
        result = call(3, "tools/call", {"name": "wechat_fetch_article", "arguments": {
            "url": url, "format": "markdown", "downloadImages": False,
            "includeImages": True, "maxChars": 200000}})
        return {"server": init.get("serverInfo"), "result": result}
    finally:
        if proc.poll() is None:
            proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        for stream in (proc.stdin, proc.stdout, proc.stderr):
            stream.close()


def wechat(args, out, config=None):
    cfg_path = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))) / "config.toml"
    cfg = config if config is not None else tomllib.loads(cfg_path.read_text(encoding="utf-8"))["mcp_servers"]["wechat-mp"]
    record = mcp_fetch(args.url, cfg, args.timeout)
    save_json(out / "raw-result.json", record)
    result = record["result"]
    data = result.get("structuredContent")
    if not isinstance(data, dict) or "content" not in data:
        data = None
        for block in result.get("content", []):
            if block.get("type") == "text":
                try:
                    candidate = json.loads(block["text"])
                    if isinstance(candidate, dict):
                        data = candidate
                        break
                except ValueError:
                    pass
    data = data or {}
    body = data.get("content", "")
    if not isinstance(body, str):
        body = ""
    (out / "article.md").write_text(body, encoding="utf-8")
    evidence = body or json.dumps(result, ensure_ascii=False)
    status, warnings = assess(evidence, truncated=data.get("truncated", False),
                              success=bool(body) and not result.get("isError"))
    return {"status": status, "warnings": warnings, "title": data.get("title"),
            "author": data.get("author") or data.get("account"),
            "published_at": data.get("publishTime"), "characters": len(body),
            "images": len(data.get("images", [])), "truncated": data.get("truncated"),
            "completeness": "not_verified", "server": record.get("server")}


async def crawl(args, out):
    from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
    from bs4 import BeautifulSoup
    browser = BrowserConfig(headless=True, channel="chrome", chrome_channel="chrome",
                            verbose=False, ignore_https_errors=False)
    run = CrawlerRunConfig(cache_mode=CacheMode.BYPASS, verbose=False,
                          css_selector=args.selector, wait_for=args.wait_for,
                          page_timeout=int(args.timeout * 1000),
                          wait_for_timeout=int(args.timeout * 1000),
                          scan_full_page=True, max_scroll_steps=12, scroll_delay=0.3,
                          delay_before_return_html=1.5, word_count_threshold=1,
                          exclude_external_links=False, exclude_external_images=False)
    captured = {}
    async def preserve_page(page, **kwargs):
        captured["html"] = await page.content()
        (out / "page.html").write_text(captured["html"], encoding="utf-8")
        return page
    async with AsyncWebCrawler(config=browser) as crawler:
        crawler.crawler_strategy.set_hook("before_return_html", preserve_page)
        result = await asyncio.wait_for(crawler.arun(url=args.url, config=run), timeout=args.timeout)
    save_json(out / "raw-result.json", result.model_dump(mode="json"))
    html = captured.get("html", result.html or "")
    (out / "page.html").write_text(html, encoding="utf-8")
    (out / "cleaned.html").write_text(result.cleaned_html or "", encoding="utf-8")
    md = result.markdown
    body = getattr(md, "raw_markdown", md if isinstance(md, str) else "") or ""
    (out / "article.md").write_text(body, encoding="utf-8")
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else None
    for tag in soup.select("script, style, noscript"):
        tag.decompose()
    final_url = getattr(result, "redirected_url", None) or result.url
    if is_note_url(args.url) or is_note_url(final_url):
        note = save_extraction(html, final_url, out, result.status_code, body)
        if not result.success and note["status"] != "blocked":
            note["status"] = "failed"
            note["warnings"].append("Crawler reported failure; inspect raw-result.json.")
        save_json(out / "structure.json", {"scope": "rendered_note_dom",
                  "body_characters": note["characters"], "note_images": note["images"],
                  "loaded_comments_count": note["loaded_comments_count"]})
        return {**note, "http_status": result.status_code, "final_url": final_url,
                "page_title": title}
    roots = soup.select(args.selector) if args.selector else [soup.body or soup]
    text = "\n".join(root.get_text(" ", strip=True) for root in roots)
    counts = {tag: sum(len(root.select(tag)) for root in roots)
              for tag in ("h1,h2,h3,h4,h5,h6", "pre", "table", "a[href]", "img")}
    # Diagnostic heuristic, not a proof: check normalized text chunks against Markdown.
    normalize = lambda s: re.sub(r"\W+", "", s, flags=re.UNICODE).lower()
    source, target = normalize(text), normalize(body)
    chunks = [source[i:i+40] for i in range(0, len(source), 40)]
    ratio = sum(chunk in target for chunk in chunks) / len(chunks) if chunks else None
    save_json(out / "structure.json", {"scope": args.selector or "body", "elements": counts,
              "dom_text_characters": len(text), "markdown_characters": len(body),
              "text_chunk_coverage_estimate": ratio,
              "note": "Heuristic only; hidden text and formatting affect the comparison."})
    visible = (soup.body or soup).get_text(" ", strip=True)
    status, warnings = assess(visible, success=result.success, http_status=result.status_code)
    if status not in ("blocked", "failed"):
        status, body_warnings = assess(body)
        warnings.extend(body_warnings)
        if ratio is not None and ratio < 0.8:
            warnings.append("Low text coverage estimate; compare HTML and Markdown.")
            if status == "ok":
                status = "needs_review"
    warnings.append("Images are references only; image text, pagination and full load are not verified.")
    return {"status": status, "warnings": warnings, "title": title,
            "characters": len(body), "http_status": result.status_code,
            "final_url": getattr(result, "redirected_url", None) or result.url,
            "completeness": "not_verified", "structure": counts,
            "text_chunk_coverage_estimate": ratio}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--backend", choices=("auto", "wechat", "crawl4ai"), default="auto")
    parser.add_argument("--out", type=Path, default=Path.home() / ".agent-reach/read-results")
    parser.add_argument("--selector")
    parser.add_argument("--wait-for")
    parser.add_argument("--timeout", type=float, default=90)
    args = parser.parse_args()
    parsed = urlparse(args.url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or args.timeout <= 0:
        parser.error("Use an HTTP(S) URL and a positive timeout.")
    backend = args.backend if args.backend != "auto" else (
        "wechat" if parsed.hostname == "mp.weixin.qq.com" else "crawl4ai")
    if backend == "wechat" and parsed.hostname != "mp.weixin.qq.com":
        parser.error("The Wechat backend only accepts mp.weixin.qq.com URLs.")
    out = args.out.resolve() / (datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:8])
    out.mkdir(parents=True)
    base = {"url": args.url, "backend": backend, "time": datetime.now(timezone.utc).isoformat(),
            "output_dir": str(out)}
    try:
        result = wechat(args, out) if backend == "wechat" else asyncio.run(crawl(args, out))
    except Exception as exc:
        result = {"status": "failed", "error_type": type(exc).__name__, "error": str(exc) or "Read exceeded the configured deadline.",
                  "warnings": ["No automatic retry or backend switch was performed."]}
    result = {**base, **result}
    result["artifacts"] = [str(p) for p in out.iterdir() if p.is_file()]
    save_json(out / "result.json", result)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["status"] in ("ok", "needs_review") else 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
