import asyncio
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import read_page
from xiaohongshu_page import extract, is_note_url, save_extraction

URL = "https://www.xiaohongshu.com/discovery/item/abc123?xsec_token=fixture&xsec_source=app_share"
HTML = '''<html><title>Page title</title><body><aside>登录后推荐更懂你</aside><section>推荐流噪音<img src="/feed.jpg"></section>
<div class="note-container"><div class="author-container"><span class="username">测试作者</span><img src="/avatar.jpg"></div>
<div class="note-content"><div id="detail-title">笔记标题</div><div id="detail-desc">这是目标笔记正文。<a href="/tag/topic">话题</a></div><span class="date">14小时前 广东</span></div>
<div class="swiper-slide"><img src="/note.jpg"></div><div class="swiper-slide"><img src="/note.jpg"></div>
<div class="comments-container">共 1170 条评论<div class="comment-item" id="c1"><div class="author"><a class="name">甲</a></div><div class="content">主评论</div>
<div class="comment-item" id="c2"><div class="author"><a class="name">乙</a></div><div class="content">回复内容</div></div></div>登录查看全部评论内容</div></div></body></html>'''


class XiaohongshuTests(unittest.TestCase):
    def test_mobile_and_short_routes(self):
        for u in (URL, "https://www.xiaohongshu.com/explore/abc", "https://www.xiaohongshu.com/search_result/abc", "https://xhslink.com/a/abc"):
            self.assertTrue(is_note_url(u))
        for u in ("https://www.xiaohongshu.com/user/profile/abc", "https://www.xiaohongshu.com/explore", "https://www.xiaohongshu.com.evil.test/explore/abc"):
            self.assertFalse(is_note_url(u))

    def test_scope_and_partial_comments(self):
        result = extract(HTML, URL, 200)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["author"], "测试作者")
        self.assertNotIn("噪音", result["body"])
        self.assertEqual(result["images"], ["https://www.xiaohongshu.com/note.jpg"])
        self.assertEqual(result["loaded_comments_count"], 2)
        self.assertEqual(result["displayed_comments_total"], 1170)
        self.assertTrue(result["comments_login_required"])
        self.assertFalse(result["comments_complete"])
        self.assertEqual(result["comments"][1]["parent_id"], "c1")
        self.assertNotIn("回复内容", result["comments"][0]["visible_text"])

    def test_gate_and_feed_are_not_body(self):
        self.assertEqual(extract('<div>登录后查看笔记</div>', URL)["status"], "blocked")
        self.assertEqual(extract('<div>安全验证</div>', URL)["status"], "blocked")
        self.assertEqual(extract('<div>推荐内容</div>', URL)["status"], "failed")
        self.assertEqual(extract(HTML, URL, 429)["status"], "blocked")

    def test_image_only_requires_review(self):
        r = extract('<div class="note-container"><div class="swiper-slide"><img src="/p.jpg"></div></div>', URL)
        self.assertEqual(r["status"], "needs_review")
        self.assertFalse(r["images_reviewed"])

    def test_artifact_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            save_extraction(HTML, URL, out, 200, "整页推荐流")
            article = (out / "article.md").read_text(encoding="utf-8")
            self.assertIn("目标笔记正文", article)
            self.assertNotIn("主评论", article)
            self.assertNotIn("推荐流", article)
            self.assertEqual((out / "full-page.md").read_text(encoding="utf-8"), "整页推荐流")
            self.assertEqual(json.loads((out / "comments.json").read_text(encoding="utf-8"))["loaded_comments_count"], 2)

    def test_crawl_routes_to_note_extraction(self):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(HTML.encode("utf-8"))
            def log_message(self, *_):
                pass
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                args = SimpleNamespace(url=f"http://127.0.0.1:{server.server_port}/", selector=None, wait_for=None, timeout=30)
                # Exercise actual Crawl4AI and the routing branch without contacting Xiaohongshu.
                with patch.object(read_page, "is_note_url", return_value=True):
                    r = asyncio.run(read_page.crawl(args, Path(tmp)))
                self.assertEqual(r["platform"], "xiaohongshu")
                self.assertEqual(r["status"], "ok")
                self.assertEqual(r["images"], 1)
                self.assertTrue((Path(tmp) / "note.json").exists())
                self.assertNotIn("推荐流", (Path(tmp) / "article.md").read_text(encoding="utf-8"))
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
