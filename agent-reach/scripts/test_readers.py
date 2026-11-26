"""Local integration checks: real MCP parser with mocked HTTP; rendered dynamic page."""
import asyncio
import json
import os
from pathlib import Path
import tempfile
import threading
import tomllib
from types import SimpleNamespace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
import unittest

import read_page


def configured_wechat():
    path = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))) / "config.toml"
    try:
        return tomllib.loads(path.read_text(encoding="utf-8")).get("mcp_servers", {}).get("wechat-mp")
    except (OSError, ValueError):
        return None


class ReaderTests(unittest.TestCase):
    def test_verification_is_not_article(self):
        status, _ = read_page.assess("## 环境异常\n当前环境异常，完成验证后即可继续访问。")
        self.assertEqual(status, "blocked")
        self.assertEqual(read_page.assess("article " * 40, truncated=True)[0], "needs_review")
        self.assertEqual(read_page.assess("")[0], "failed")

    @unittest.skipUnless(configured_wechat(), "Wechat MCP is not configured in this environment")
    def test_mcp_real_parser_offline(self):
        config = configured_wechat()
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            fixture = out / "fixture.mjs"
            fixture.write_text('''globalThis.fetch = async (input) => {
                if (String(input) !== 'https://mp.weixin.qq.com/s/LOCAL_EXTENSION_TEST') throw new Error('Offline: unexpected URL');
                return new Response('<html><head><meta charset="utf-8"></head><body><h1 id="activity-name">Offline integration article</h1><span id="js_name">Fixture author</span><div id="js_content"><h2>Heading</h2><p>This paragraph belongs to a local integration fixture, not a real public article. The reader should preserve all the structure below.</p><pre><code>print(42)</code></pre><table><tr><th>Name</th><th>Value</th></tr><tr><td>Water</td><td>100</td></tr></table><p>END_MARKER</p></div></body></html>', {status:200,headers:{'content-type':'text/html; charset=utf-8'}});
            };''', encoding="utf-8")
            settings = out / "config.json"
            read_page.save_json(settings, {"cache": {"enabled": False, "dir": str(out / "cache")},
                                          "safetyDir": str(out / "state"), "images": {"mode": "skip"}})
            config = {**config, "args": ["--import", fixture.as_uri(), *config["args"]],
                      "env": {**config.get("env", {}), "WECHAT_MP_CONFIG": str(settings)}}
            args = SimpleNamespace(url="https://mp.weixin.qq.com/s/LOCAL_EXTENSION_TEST", timeout=20)
            result = read_page.wechat(args, out, config)
            body = (out / "article.md").read_text(encoding="utf-8")
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["title"], "Offline integration article")
            for expected in ("Heading", "print(42)", "Water", "100", "END\\_MARKER"):
                self.assertIn(expected, body)
            self.assertFalse(result["truncated"])
            self.assertTrue((out / "raw-result.json").is_file())

    def test_mcp_success_envelope_with_gate(self):
        with tempfile.TemporaryDirectory() as td:
            record = {"result": {"content": [{"type": "text", "text": json.dumps({"content": "当前环境异常，完成验证后即可继续访问。"})}]}}
            with patch.object(read_page, "mcp_fetch", return_value=record):
                result = read_page.wechat(SimpleNamespace(url="https://mp.weixin.qq.com/s/fixture", timeout=10), Path(td), {})
            self.assertEqual(result["status"], "blocked")

    def test_crawl_dynamic_structure(self):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                body = b'''<html><head><title>Dynamic fixture</title></head><body><nav>Navigation noise</nav><article id="story"><h1>Dynamic heading</h1><p>This is a local fixture with enough article text to test the extraction process and preservation of multiple document structures.</p><pre><code>const value = 42;</code></pre><table><tr><th>Item</th><th>Quantity</th></tr><tr><td>Concrete</td><td>123</td></tr></table><a href="/reference">Reference</a></article><script>setTimeout(()=>{let p=document.createElement('p');p.id='loaded';p.textContent='DYNAMIC_END_MARKER';document.querySelector('article').appendChild(p)},300)</script></body></html>'''
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(body)
            def log_message(self, *_):
                pass
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory() as td:
                args = SimpleNamespace(url=f"http://127.0.0.1:{server.server_port}/", selector="article", wait_for="css:#loaded", timeout=40)
                result = asyncio.run(read_page.crawl(args, Path(td)))
                body = (Path(td) / "article.md").read_text(encoding="utf-8")
                self.assertIn(result["status"], ("ok", "needs_review"))
                self.assertEqual(result["title"], "Dynamic fixture")
                for expected in ("DYNAMIC_END_MARKER", "const value = 42;", "Concrete", "123", "Reference"):
                    self.assertIn(expected, body)
                self.assertNotIn("Navigation noise", body)
                self.assertEqual(result["structure"]["table"], 1)
                self.assertEqual(result["structure"]["pre"], 1)
                self.assertTrue((Path(td) / "page.html").exists())
                self.assertIn("Navigation noise", (Path(td) / "page.html").read_text(encoding="utf-8"))
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
