import unittest
from search_wechat import article_key, select_articles


class WechatSearchTests(unittest.TestCase):
    def test_filter_and_deduplicate(self):
        result = {"ok": True, "items": [
            {"url": "https://mp.weixin.qq.com/s/abc?scene=1", "text": "preview"},
            {"url": "http://mp.weixin.qq.com/s/abc?scene=2"},
            {"url": "https://mp.weixin.qq.com.evil.test/s/abc"},
            {"url": "https://mp.weixin.qq.com/"},
            {"url": "https://example.com/article"},
            {"url": "https://mp.weixin.qq.com/s?__biz=b&mid=m&idx=1&sn=s"}]}
        rows, rejected, duplicates = select_articles(result, 5)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rejected, 3)
        self.assertEqual(duplicates, 1)
        self.assertFalse(rows[0]["body_verified"])
        self.assertEqual(rows[0]["url"], result["items"][0]["url"])

    def test_failure_does_not_promote_stale_items(self):
        self.assertEqual(select_articles({"ok": False, "items": [{"url": "https://mp.weixin.qq.com/s/abc"}]}, 3)[0], [])

    def test_article_link_validation(self):
        for url in ("javascript:alert(1)", "https://mp.weixin.qq.com/s", "https://user:pass@mp.weixin.qq.com/s/abc"):
            self.assertIsNone(article_key(url))
        a = "https://mp.weixin.qq.com/s?__biz=b&mid=m&idx=1&sn=s&scene=1"
        b = "https://mp.weixin.qq.com/s?sn=s&idx=1&mid=m&__biz=b&scene=2"
        self.assertEqual(article_key(a), article_key(b))


if __name__ == "__main__":
    unittest.main(verbosity=2)
