"""Find WeChat article candidates through Agent Reach's Exa public index."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from urllib.parse import urlsplit, parse_qs
import uuid


def article_key(url):
    try:
        p = urlsplit(url)
        if p.scheme not in ("http", "https") or p.hostname != "mp.weixin.qq.com" or p.username or p.password or p.port not in (None, 80, 443):
            return None
        if p.path.startswith("/s/") and len(p.path.rstrip("/")) > 3:
            return p.path.rstrip("/")
        q = parse_qs(p.query)
        if p.path == "/s" and all(q.get(k) for k in ("__biz", "mid", "idx", "sn")):
            return tuple((k, q[k][0]) for k in ("__biz", "mid", "idx", "sn"))
    except (TypeError, ValueError):
        pass
    return None


def select_articles(payload, limit):
    items, seen = [], set()
    rejected = duplicates = 0
    for row in payload.get("items", []) if payload.get("ok") else []:
        key = article_key(row.get("url", ""))
        if key is None:
            rejected += 1
            continue
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        items.append({"title": row.get("title"), "url": row["url"],
                      "author_from_index": row.get("author"),
                      "published_at_from_index": row.get("published_at"),
                      "snippet": (row.get("text") or "")[:1000],
                      "body_verified": False, "source": "exa_public_index"})
    return items[:limit], rejected, duplicates


def search(query, limit, timeout, out):
    effective_query = query.strip() + " site:mp.weixin.qq.com"
    executable = shutil.which("agent-reach")
    if not executable:
        raise RuntimeError("agent-reach executable was not found on PATH")
    command = [executable, "web", "search", effective_query, "--backend", "exa",
               "--limit", str(limit), "--timeout", str(timeout)]
    proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, encoding="utf-8")
    timed_out = False
    try:
        stdout, stderr = proc.communicate(timeout=timeout + 10)
    except subprocess.TimeoutExpired:
        timed_out = True
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
        else:
            proc.kill()
        stdout, stderr = proc.communicate(timeout=5)
    (out / "raw-response.txt").write_text(stdout, encoding="utf-8")
    if timed_out:
        payload = {"ok": False, "error": {"code": "TIMEOUT", "message": "Public search exceeded its process deadline; no retry performed."}}
    else:
        try:
            payload = json.loads(stdout)
            if not isinstance(payload, dict):
                raise ValueError("Expected JSON object")
        except ValueError:
            payload = {"ok": False, "error": {"code": "INVALID_RESPONSE", "message": "Search did not return a JSON object."}}
    (out / "raw-result.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    articles, rejected, duplicates = select_articles(payload, limit)
    result = {"query": query, "effective_query": effective_query,
              "time": datetime.now(timezone.utc).isoformat(), "backend": "agent-reach/exa",
              "status": "ok" if articles else ("no_results" if payload.get("ok") else "failed"),
              "count": len(articles), "items": articles,
              "rejected_non_article_results": rejected, "duplicates_removed": duplicates,
              "error": payload.get("error"), "output_dir": str(out),
              "scope": "Public search candidates only; not WeChat native search or verified full text."}
    (out / "search-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query")
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--out", type=Path, default=Path.home() / ".agent-reach/search-results")
    args = parser.parse_args()
    if not args.query.strip() or not 1 <= args.limit <= 20 or not 1 <= args.timeout <= 120:
        parser.error("Provide a query, limit 1..20 and timeout 1..120 seconds.")
    out = args.out.resolve() / (datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:8])
    out.mkdir(parents=True)
    try:
        result = search(args.query, args.limit, args.timeout, out)
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        result = {"status": "failed", "error": str(exc), "output_dir": str(out)}
        (out / "search-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["status"] in ("ok", "no_results") else 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
