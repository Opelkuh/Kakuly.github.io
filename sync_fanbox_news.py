#!/usr/bin/env python3
"""Sync pixiv FANBOX posts into _data/news.json for the site NEWS section."""

from __future__ import annotations

import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from html import unescape
from typing import Any
import requests

CONFIG_FILE = "fanbox_sync.json"
NEWS_FILE = os.path.join("_data", "news.json")
API_ROOT = "https://api.fanbox.cc"
POST_ID_RE = re.compile(r"/posts/(\d+)")


def load_json(path: str, default: Any) -> Any:
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(path: str, data: Any) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def load_config() -> dict[str, Any]:
    cfg = load_json(CONFIG_FILE, {})
    if not cfg.get("creator_id"):
        raise SystemExit(f"{CONFIG_FILE} に creator_id がありません。")
    return cfg


def api_headers(cfg: dict[str, Any]) -> dict[str, str]:
    username = cfg.get("creator_username", "www")
    origin = f"https://{username}.fanbox.cc"
    return {
        "Accept": "application/json, text/plain, */*",
        "Origin": origin,
        "Referer": f"{origin}/",
        "User-Agent": "KakulyPortfolioFanboxSync/1.0",
    }


def fanbox_session() -> str | None:
    return os.environ.get("FANBOXSESSID") or os.environ.get("FANBOX_SESSION_ID")


def parse_post_id(url: str) -> str | None:
    match = POST_ID_RE.search(url or "")
    return match.group(1) if match else None


def iso_to_date(value: str) -> str:
    if not value:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d")
    except ValueError:
        return value[:10]


def strip_html(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text or "")
    return unescape(text).strip()


def post_url(cfg: dict[str, Any], post_id: str) -> str:
    template = cfg.get("post_url_template") or (
        "https://{username}.fanbox.cc/posts/{post_id}"
    )
    return template.format(
        post_id=post_id,
        username=cfg.get("creator_username", ""),
    )


def default_content(post: dict[str, Any]) -> str:
    for key in ("excerpt", "title"):
        value = strip_html(str(post.get(key) or ""))
        if value:
            return value
    return ""


def fanbox_item_from_post(cfg: dict[str, Any], post: dict[str, Any]) -> dict[str, Any]:
    post_id = str(post["id"])
    return {
        "id": f"fanbox_{post_id}",
        "date": iso_to_date(post.get("publishedDatetime", "")),
        "title": cfg.get("default_title", "pixiv fanboxにて記事を公開しました"),
        "content": default_content(post),
        "url": post_url(cfg, post_id),
        "source": "fanbox",
        "fanbox_post_id": post_id,
    }


def merge_fanbox_posts(
    existing: list[dict[str, Any]],
    fetched: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    by_post_id: dict[str, dict[str, Any]] = {}
    manual: list[dict[str, Any]] = []

    for item in existing:
        if item.get("source") == "manual" or item.get("locked"):
            manual.append(item)
            continue
        post_id = item.get("fanbox_post_id") or parse_post_id(item.get("url", ""))
        if post_id:
            item = dict(item)
            item.setdefault("source", "fanbox")
            item.setdefault("fanbox_post_id", post_id)
            item.setdefault("id", f"fanbox_{post_id}")
            by_post_id[str(post_id)] = item
        else:
            manual.append(item)

    fetched_ids: set[str] = set()
    for post in fetched:
        post_id = str(post["fanbox_post_id"])
        fetched_ids.add(post_id)
        if post_id in by_post_id:
            prev = by_post_id[post_id]
            merged = dict(post)
            merged["title"] = prev.get("title") or merged["title"]
            merged["content"] = prev.get("content") or merged["content"]
            if prev.get("bg_img"):
                merged["bg_img"] = prev["bg_img"]
            if prev.get("id") and not str(prev["id"]).startswith("fanbox_"):
                merged["id"] = prev["id"]
            by_post_id[post_id] = merged
        else:
            by_post_id[post_id] = post

    active_fanbox = [by_post_id[pid] for pid in fetched_ids if pid in by_post_id]
    active_fanbox.sort(key=lambda x: x.get("date", ""), reverse=True)
    manual.sort(key=lambda x: x.get("date", ""), reverse=True)
    return manual + active_fanbox


def fetch_posts_via_api(cfg: dict[str, Any], session_id: str) -> list[dict[str, Any]]:
    headers = api_headers(cfg)
    headers["Cookie"] = f"FANBOXSESSID={session_id}"
    creator_id = cfg["creator_id"]
    max_posts = int(cfg.get("max_posts", 30))

    paginate_url = f"{API_ROOT}/post.paginateCreator"
    resp = requests.get(
        paginate_url,
        params={"creatorId": creator_id},
        headers=headers,
        timeout=30,
    )
    resp.raise_for_status()
    page_urls = resp.json().get("body") or []
    if not isinstance(page_urls, list):
        raise RuntimeError("post.paginateCreator の応答が想定外です。")

    posts: list[dict[str, Any]] = []
    for page_url in page_urls:
        if len(posts) >= max_posts:
            break
        page_resp = requests.get(page_url, headers=headers, timeout=30)
        page_resp.raise_for_status()
        body = page_resp.json().get("body")
        if isinstance(body, dict):
            chunk = body.get("items") or []
        elif isinstance(body, list):
            chunk = body
        else:
            chunk = []
        posts.extend(chunk)

    posts.sort(
        key=lambda p: p.get("publishedDatetime", ""),
        reverse=True,
    )
    return [fanbox_item_from_post(cfg, p) for p in posts[:max_posts]]


def _rss_text(node: ET.Element | None) -> str:
    if node is None:
        return ""
    return "".join(node.itertext()).strip()


def fetch_posts_via_rss(cfg: dict[str, Any], rss_url: str) -> list[dict[str, Any]]:
    resp = requests.get(rss_url, timeout=30, headers={"User-Agent": "KakulyPortfolioFanboxSync/1.0"})
    resp.raise_for_status()
    root = ET.fromstring(resp.content)
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    items = root.findall("channel/item")
    if not items:
        items = root.findall("atom:entry", ns)

    max_posts = int(cfg.get("max_posts", 30))
    posts: list[dict[str, Any]] = []
    for item in items[:max_posts]:
        link = (item.findtext("link") or "").strip()
        if not link:
            link_node = item.find("atom:link", ns)
            if link_node is not None:
                link = link_node.attrib.get("href", "")
        post_id = parse_post_id(link)
        if not post_id:
            continue
        title = strip_html(item.findtext("title") or "")
        description = strip_html(
            item.findtext("description")
            or item.findtext("summary")
            or item.findtext("atom:summary", ns)
            or ""
        )
        pub = (
            item.findtext("pubDate")
            or item.findtext("published")
            or item.findtext("atom:published", ns)
            or item.findtext("atom:updated", ns)
            or ""
        )
        date = iso_to_date(pub) if "T" in pub else pub[:10]
        posts.append(
            {
                "id": f"fanbox_{post_id}",
                "date": date,
                "title": cfg.get("default_title", "pixiv fanboxにて記事を公開しました"),
                "content": description or title,
                "url": link or post_url(cfg, post_id),
                "source": "fanbox",
                "fanbox_post_id": post_id,
            }
        )
    return posts


def fetch_fanbox_posts(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    rss_url = (os.environ.get("FANBOX_RSS_URL") or cfg.get("rss_url") or "").strip()
    if rss_url:
        print(f"RSS から取得: {rss_url}")
        return fetch_posts_via_rss(cfg, rss_url)

    session_id = fanbox_session()
    if not session_id:
        raise SystemExit(
            "FANBOXSESSID が未設定です。\n"
            "GitHub リポジトリの Secrets に FANBOXSESSID を登録するか、\n"
            "fanbox_sync.json の rss_url に RSS の URL を設定してください。"
        )

    print("Fanbox API から取得")
    return fetch_posts_via_api(cfg, session_id)


def main() -> int:
    cfg = load_config()
    existing = load_json(NEWS_FILE, [])
    if not isinstance(existing, list):
        existing = []

    try:
        fetched = fetch_fanbox_posts(cfg)
    except requests.HTTPError as exc:
        print(f"HTTP エラー: {exc}", file=sys.stderr)
        return 1
    except requests.RequestException as exc:
        print(f"通信エラー: {exc}", file=sys.stderr)
        return 1

    merged = merge_fanbox_posts(existing, fetched)
    save_json(NEWS_FILE, merged)
    print(f"NEWS を更新しました（fanbox {len(fetched)} 件、合計 {len(merged)} 件）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
