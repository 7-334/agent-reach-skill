"""Extract only visible note DOM from an already rendered Xiaohongshu page."""
import json
import re
from urllib.parse import urlparse, urljoin
from bs4 import BeautifulSoup


def is_note_url(url):
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if host in ("xhslink.com", "www.xhslink.com"):
        return True
    return (host in ("xiaohongshu.com", "www.xiaohongshu.com") and
            bool(re.fullmatch(r"/(?:explore|discovery/item|search_result)/[a-zA-Z0-9_-]+/?", parsed.path)))


def extract(html, url, http_status=None):
    soup = BeautifulSoup(html, "html.parser")
    for node in soup.select("script,style,noscript"):
        node.decompose()
    text = lambda node: node.get_text("\n", strip=True) if node else ""
    visible = text(soup)
    containers = soup.select(".note-container")
    note = containers[0] if len(containers) == 1 else None
    description = note.select_one("#detail-desc") if note else None
    title = text(note.select_one("#detail-title")) if note else ""
    body = text(description)
    images = []
    if note:
        for img in note.select(".swiper-slide img, .note-slider-img img"):
            src = img.get("src") or img.get("data-src")
            if not src:
                continue
            src = urljoin(url, src)
            if urlparse(src).scheme in ("https", "http") and src not in images:
                images.append(src)
    comments_root = note.select_one(".comments-container") if note else None
    comments = []
    seen = set()
    if comments_root:
        for item in comments_root.select(".comment-item"):
            ident = item.get("id")
            if ident and ident in seen:
                continue
            if ident:
                seen.add(ident)
            parent = item.find_parent(class_="comment-item")
            own = BeautifulSoup(str(item), "html.parser").select_one(".comment-item")
            for nested in own.select(".comment-item"):
                nested.decompose()
            comments.append({"id": ident, "parent_id": parent.get("id") if parent else None,
                             "author": text(own.select_one(".author .name")),
                             "text": text(own.select_one(".content")),
                             "visible_text": text(own)})
    comments_text = text(comments_root)
    login_for_comments = bool(re.search(r"登录.{0,8}(全部|更多).{0,5}评论", comments_text))
    total_match = re.search(r"共\s*([\d,]+)\s*条评论", comments_text)
    warnings = ["Only rendered note content is extracted; image text and complete comments are not verified."]
    # Gate detection is scoped: an optional login banner does not invalidate an available body.
    if http_status in (401, 403, 429):
        status = "blocked"
    elif body:
        status = "ok"
    elif note and images:
        status = "needs_review"
        warnings.append("Image-only or unloaded-text note; inspect images before explaining its content.")
    elif any(s in visible for s in ("安全验证", "完成验证", "访问过于频繁", "登录", "扫码")):
        status = "blocked"
        warnings.append("No note body available; login or verification page detected. Stop this attempt.")
    else:
        status = "failed"
        warnings.append("No unique note container with usable content; do not treat the feed as this note.")
    if login_for_comments:
        warnings.append("Login is required for additional comments; retained only already loaded comments.")
    links = []
    if description:
        for a in description.select("a[href]"):
            links.append({"text": text(a), "url": urljoin(url, a["href"])})
    return {"status": status, "warnings": warnings, "platform": "xiaohongshu",
            "title": title or None, "body": body, "characters": len(body),
            "author": text(note.select_one(".author-container .username")) if note else None,
            "published_label": text(note.select_one(".note-content .date")) if note else None,
            "images": images, "images_reviewed": False, "links": links,
            "comments": comments, "loaded_comments_count": len(comments),
            "displayed_comments_total": int(total_match[1].replace(",", "")) if total_match else None,
            "comments_login_required": login_for_comments, "comments_complete": False,
            "completeness": "not_verified", "content_scope": "rendered_note_dom"}


def save_extraction(html, url, out, http_status=None, full_markdown=""):
    data = extract(html, url, http_status)
    (out / "full-page.md").write_text(full_markdown, encoding="utf-8")
    (out / "note.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "comments.json").write_text(json.dumps({k: data[k] for k in (
        "comments", "loaded_comments_count", "displayed_comments_total", "comments_login_required", "comments_complete")},
        ensure_ascii=False, indent=2), encoding="utf-8")
    parts = (["# " + data["title"]] if data["title"] else []) + [data["body"]]
    parts += [f"![笔记图片 {i}]({src})" for i, src in enumerate(data["images"], 1)]
    (out / "article.md").write_text("\n\n".join(part for part in parts if part), encoding="utf-8")
    return {k: v for k, v in data.items() if k not in ("body", "comments", "images", "links")} | {
        "images": len(data["images"])}
