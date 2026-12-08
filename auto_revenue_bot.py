#!/usr/bin/env python3
"""
Auto Revenue Bot (자동화 수익형 콘텐츠 발행 파이프라인)
======================================================
외부 라이브러리 설치 없이 Python 표준 라이브러리만으로 동작하는
1인 수익화 자동화 프로그램입니다.

[수익화 구조]
1. 최신 트렌드/뉴스 RSS 자동 수집 (SQLite 중복 발행 방지)
2. Gemini API로 오리지널 SEO 블로그 글 + 텔레그램 요약 자동 생성
   (신규 AQ. 인증 키용 x-goog-api-key 헤더 및 최신 gemini-3.5-flash-lite 모델 지원)
3. Google AdSense 광고 슬롯 + 쿠팡 파트너스 실시간 다이나믹 배너 + 제휴 카드 + 공정위 문구 자동 삽입
4. 무료 호스팅용 정적 블로그(HTML, index.html, sitemap.xml, rss.xml) 자동 빌드
5. 선택 연동: 텔레그램 채널 자동 알림 / 워드프레스 REST API 자동 포스팅
6. `--init-github-actions` 옵션으로 서버비 0원 매일 자동 실행 워크플로 생성
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import html
import json
import os
import re
import sqlite3
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any


# =============================================================================
# 1. 기본 설정 (환경변수로 손쉽게 변경 가능)
# =============================================================================
DEFAULT_FEEDS = [
    # Google News Korea - 테크/IT 및 경제 트렌드 RSS
    "https://news.google.com/rss/headlines/section/topic/TECHNOLOGY?hl=ko&gl=KR&ceid=KR:ko",
    "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=ko&gl=KR&ceid=KR:ko",
]

DEFAULT_GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.6-flash",
    "gemini-3.8-flash",
    "gemini-2.5-flash-lite",
]

USER_AGENT = (
    "Mozilla/5.0 (compatible; AutoRevenueBot/1.2; +https://github.com/)"
)

FTC_DISCLOSURE_KO = (
    "이 포스팅은 쿠팡 파트너스 등 제휴 마케팅 활동의 일환으로, "
    "이에 따른 일정액의 수수료를 제공받을 수 있습니다."
)


@dataclass
class NewsItem:
    title: str
    link: str
    published: str
    summary: str


@dataclass
class GeneratedPost:
    slug: str
    title: str
    meta_description: str
    tags: list[str]
    body_html: str
    telegram_summary: str
    source_title: str
    source_link: str
    created_at: str


# =============================================================================
# 2. SQLite 중복 발행 방지 저장소
# =============================================================================
class HistoryDB:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS published_posts (
                    source_link TEXT PRIMARY KEY,
                    slug TEXT NOT NULL,
                    title TEXT NOT NULL,
                    meta_description TEXT NOT NULL,
                    tags_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def is_published(self, source_link: str) -> bool:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT 1 FROM published_posts WHERE source_link = ?",
                (source_link,),
            ).fetchone()
            return row is not None

    def save_post(self, post: GeneratedPost) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO published_posts
                (source_link, slug, title, meta_description, tags_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    post.source_link,
                    post.slug,
                    post.title,
                    post.meta_description,
                    json.dumps(post.tags, ensure_ascii=False),
                    post.created_at,
                ),
            )
            conn.commit()

    def list_recent_posts(self, limit: int = 50) -> list[dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT slug, title, meta_description, tags_json, created_at
                FROM published_posts
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [
                {
                    "slug": r["slug"],
                    "title": r["title"],
                    "meta_description": r["meta_description"],
                    "tags": json.loads(r["tags_json"]),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]


# =============================================================================
# 3. 트렌드 RSS 수집기
# =============================================================================
def strip_html_tags(raw: str) -> str:
    clean = re.sub(r"<[^>]+>", " ", raw or "")
    clean = html.unescape(clean)
    return re.sub(r"\s+", " ", clean).strip()


def fetch_rss_items(feed_urls: list[str], max_per_feed: int = 5) -> list[NewsItem]:
    items: list[NewsItem] = []
    for url in feed_urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=15) as resp:
                xml_bytes = resp.read()
            root = ET.fromstring(xml_bytes)
            for item_el in root.findall(".//item")[:max_per_feed]:
                title = (item_el.findtext("title") or "").strip()
                link = (item_el.findtext("link") or "").strip()
                pub_date = (item_el.findtext("pubDate") or "").strip()
                desc = strip_html_tags(item_el.findtext("description") or "")
                if title and link:
                    items.append(
                        NewsItem(
                            title=title,
                            link=link,
                            published=pub_date,
                            summary=desc[:500],
                        )
                    )
        except Exception as exc:
            print(f"[경고] RSS 수집 실패 ({url}): {exc}", file=sys.stderr)
    return items


def get_demo_items() -> list[NewsItem]:
    today = dt.datetime.now().strftime("%Y-%m-%d")
    return [
        NewsItem(
            title=f"AI 업무 자동화 도구 확산으로 1인 생산성 도구 수요 급증 ({today})",
            link=f"https://example.com/demo/ai-productivity-{today}",
            published=today,
            summary=(
                "생성형 AI와 자동화 스크립트를 활용해 반복 업무를 줄이고 "
                "콘텐츠 제작·뉴스레터 운영을 자동화하는 개인 창작자가 늘고 있습니다."
            ),
        ),
        NewsItem(
            title=f"가성비 스마트 홈·데스크테리어 아이템 인기 상승 ({today})",
            link=f"https://example.com/demo/desk-setup-{today}",
            published=today,
            summary=(
                "재택근무와 1인 미디어 환경이 보편화되면서 인체공학 키보드, "
                "모니터 조명, USB-C 허브 등 실용적인 데스크 장비 관심이 높아졌습니다."
            ),
        ),
    ]


# =============================================================================
# 4. AI SEO 콘텐츠 생성기 (Gemini REST API - x-goog-api-key 헤더 방식)
# =============================================================================
def make_slug(text: str) -> str:
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    ascii_part = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    if len(ascii_part) < 4:
        ascii_part = f"post-{abs(hash(text)) % 100000}"
    return f"{stamp}-{ascii_part[:40]}"


def _call_gemini_model(prompt: str, api_key: str, model: str) -> str:
    endpoint = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{urllib.parse.quote(model)}:generateContent"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
        },
    }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
            "User-Agent": USER_AGENT,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except urllib.error.HTTPError as err:
        detail = ""
        try:
            detail = err.read().decode("utf-8", errors="ignore")[:300]
        except Exception:
            pass
        raise RuntimeError(f"HTTP {err.code} ({model}): {detail or err.reason}") from err


def generate_with_gemini(item: NewsItem, api_key: str, preferred_model: str) -> GeneratedPost:
    prompt = f"""
당신은 한국어 SEO 전문 콘텐츠 에디터입니다.
아래 최신 이슈를 바탕으로 독자에게 실질적인 도움이 되는 오리지널 블로그 글을 작성하세요.
원문을 그대로 베끼지 말고, 핵심 배경·실생활 영향·실천 팁·자주 묻는 질문(FAQ) 중심으로 재구성하세요.

[참고 이슈]
- 제목: {item.title}
- 요약: {item.summary}

반드시 아래 JSON 형식으로만 응답하세요 (코드블록 없이 순수 JSON):
{{
  "title": "클릭을 부르는 자연스러운 SEO 제목 (45자 이내)",
  "meta_description": "검색 결과 요약문 (110자 이내)",
  "tags": ["태그1", "태그2", "태그3"],
  "body_html": "<h2>소제목</h2><p>본문...</p> 형식의 깔끔한 HTML (h2 3개 이상, 실용 팁 리스트 포함, 800~1200자)",
  "telegram_summary": "텔레그램 채널용 3줄 핵심 요약 (이모지 적절히 포함)"
}}
""".strip()

    models_to_try = [preferred_model] + [
        m for m in DEFAULT_GEMINI_MODELS if m != preferred_model
    ]

    last_error: Exception | None = None
    raw_text = ""
    used_model = preferred_model
    for model_name in models_to_try:
        try:
            raw_text = _call_gemini_model(prompt, api_key, model_name)
            used_model = model_name
            break
        except Exception as exc:
            last_error = exc
            if "HTTP 404" in str(exc):
                continue
            raise

    if not raw_text:
        raise RuntimeError(str(last_error or "Gemini 응답을 받지 못했습니다."))

    raw_text = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text, flags=re.DOTALL)
    parsed = json.loads(raw_text)
    print(f"[AI 작성 성공] 모델: {used_model}")

    now_iso = dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds")
    return GeneratedPost(
        slug=make_slug(parsed.get("title", item.title)),
        title=parsed["title"],
        meta_description=parsed.get("meta_description", item.summary[:110]),
        tags=parsed.get("tags", ["트렌드", "정보"])[:5],
        body_html=parsed["body_html"],
        telegram_summary=parsed.get("telegram_summary", parsed["title"]),
        source_title=item.title,
        source_link=item.link,
        created_at=now_iso,
    )


def generate_fallback_post(item: NewsItem) -> GeneratedPost:
    """GEMINI_API_KEY가 없거나 데모 실행 시 동작하는 안전한 로컬 템플릿 생성기"""
    now_iso = dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds")
    safe_title = html.escape(item.title)
    safe_summary = html.escape(item.summary or "최신 트렌드 핵심 내용을 정리했습니다.")

    body_html = f"""
    <p><strong>핵심 요약:</strong> {safe_summary}</p>
    <h2>1. 왜 지금 주목해야 할까?</h2>
    <p>최근 <strong>{safe_title}</strong> 이슈가 빠르게 확산되면서 관련 시장과 소비자의 관심도 함께 높아지고 있습니다. 변화의 흐름을 미리 파악하면 불필요한 시행착오를 줄이고 더 효율적인 선택을 할 수 있습니다.</p>
    <h2>2. 실생활에 바로 적용하는 체크리스트</h2>
    <ul>
      <li>핵심 트렌드와 본인의 현재 목적(업무 효율, 비용 절감 등)을 먼저 연결해 보세요.</li>
      <li>초기에는 무료 체험이나 소규모 테스트로 효과를 검증한 뒤 확장하는 것이 안전합니다.</li>
      <li>관련 제품이나 서비스를 비교할 때는 가격뿐 아니라 유지비와 사후 지원까지 확인하세요.</li>
    </ul>
    <h2>3. 자주 묻는 질문 (FAQ)</h2>
    <p><strong>Q. 초보자도 바로 시작할 수 있나요?</strong><br>네, 기본 설정만 익히면 하루 10~20분 투자로도 충분히 흐름을 따라잡고 활용할 수 있습니다.</p>
    """.strip()

    telegram_summary = (
        f"📌 {item.title}\n"
        f"- {item.summary[:120]}\n"
        f"- 자세한 정리와 추천 가이드는 아래 링크에서 확인하세요."
    )

    return GeneratedPost(
        slug=make_slug(item.title),
        title=f"[트렌드 브리핑] {item.title}",
        meta_description=(item.summary or item.title)[:110],
        tags=["트렌드", "자동화브리핑", "추천정보"],
        body_html=body_html,
        telegram_summary=telegram_summary,
        source_title=item.title,
        source_link=item.link,
        created_at=now_iso,
    )


# =============================================================================
# 5. 수익화 블록 (애드센스 + 쿠팡 실시간 다이나믹 배너 + 제휴 카드) & 정적 블로그 빌더
# =============================================================================
def build_adsense_block(client_id: str, slot_id: str) -> str:
    if not client_id:
        return ""
    slot_attr = f'data-ad-slot="{html.escape(slot_id)}"' if slot_id else ""
    return f"""
    <div class="ad-box">
      <ins class="adsbygoogle"
           style="display:block"
           data-ad-client="{html.escape(client_id)}"
           {slot_attr}
           data-ad-format="auto"
           data-full-width-responsive="true"></ins>
      <script>(adsbygoogle = window.adsbygoogle || []).push({{}});</script>
    </div>
    """.strip()


def build_coupang_dynamic_banner(banner_html: str) -> str:
    if not banner_html:
        return ""
    return f"""
    <section class="dynamic-banner-box">
      <div class="affiliate-badge">실시간 추천 상품</div>
      <div class="dynamic-banner-inner">{banner_html}</div>
      <p class="ftc-note">{html.escape(FTC_DISCLOSURE_KO)}</p>
    </section>
    """.strip()


def build_affiliate_card(link: str, title: str, show_ftc: bool = True) -> str:
    if not link:
        return ""
    safe_link = html.escape(link, quote=True)
    safe_title = html.escape(title or "오늘의 쿠팡 타임특가·골드박스 보러가기")
    ftc_html = (
        f'<p class="ftc-note">{html.escape(FTC_DISCLOSURE_KO)}</p>' if show_ftc else ""
    )
    return f"""
    <aside class="affiliate-card">
      <div class="affiliate-badge">추천 링크</div>
      <h3>{safe_title}</h3>
      <p>오늘의 인기 특가와 실시간 베스트 상품을 한눈에 확인해 보세요.</p>
      <a class="cta-btn" href="{safe_link}" target="_blank" rel="noopener noreferrer nofollow sponsored">
        최저가 및 상세 후기 확인하기 →
      </a>
      {ftc_html}
    </aside>
    """.strip()


BASE_CSS = """
:root { --bg:#f8fafc; --card:#ffffff; --text:#0f172a; --muted:#475569; --accent:#2563eb; --border:#e2e8f0; }
* { box-sizing:border-box; }
body { margin:0; font-family:-apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Noto Sans KR",sans-serif; background:var(--bg); color:var(--text); line-height:1.75; }
header { background:#0f172a; color:#fff; padding:24px 16px; }
.wrap { max-width:780px; margin:0 auto; padding:0 16px; }
header a { color:#fff; text-decoration:none; font-weight:700; font-size:1.2rem; }
main { padding:28px 0 60px; }
article, .post-card { background:var(--card); border:1px solid var(--border); border-radius:14px; padding:26px; margin-bottom:20px; box-shadow:0 2px 8px rgba(15,23,42,.04); }
h1 { margin-top:0; font-size:1.7rem; line-height:1.35; }
h2 { margin-top:1.8em; font-size:1.25rem; border-left:4px solid var(--accent); padding-left:10px; }
.meta { color:var(--muted); font-size:.9rem; margin-bottom:18px; }
.tags { display:flex; gap:8px; flex-wrap:wrap; margin:14px 0; }
.tag { background:#eff6ff; color:#1d4ed8; font-size:.8rem; padding:3px 10px; border-radius:999px; }
.ad-box { margin:22px 0; padding:12px; text-align:center; background:#f8fafc; border-radius:10px; }
.dynamic-banner-box { margin:26px 0; padding:18px; background:#ffffff; border:1px solid #bfdbfe; border-radius:14px; text-align:center; }
.dynamic-banner-inner { display:flex; justify-content:center; align-items:center; overflow-x:auto; margin:10px 0; }
.affiliate-card { margin:24px 0; padding:22px; background:linear-gradient(135deg,#eff6ff,#f8fafc); border:1px solid #bfdbfe; border-radius:14px; }
.affiliate-badge { display:inline-block; background:var(--accent); color:#fff; font-size:.75rem; font-weight:700; padding:2px 8px; border-radius:6px; margin-bottom:8px; }
.cta-btn { display:inline-block; margin-top:8px; background:var(--accent); color:#fff; text-decoration:none; font-weight:700; padding:11px 18px; border-radius:10px; }
.cta-btn:hover { background:#1d4ed8; }
.ftc-note { margin-top:12px; font-size:.78rem; color:var(--muted); }
.source-box { margin-top:26px; padding-top:14px; border-top:1px solid var(--border); font-size:.85rem; color:var(--muted); }
footer { text-align:center; color:var(--muted); font-size:.85rem; padding:28px 16px; border-top:1px solid var(--border); }
""".strip()


def render_post_html(
    post: GeneratedPost,
    site_name: str,
    adsense_client: str,
    adsense_slot: str,
    affiliate_link: str,
    affiliate_title: str,
    coupang_banner_html: str,
) -> str:
    adsense_head = (
        f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js'
        f'?client={html.escape(adsense_client)}" crossorigin="anonymous"></script>'
        if adsense_client
        else ""
    )
    tags_html = "".join(f'<span class="tag">#{html.escape(t)}</span>' for t in post.tags)
    top_ad = build_adsense_block(adsense_client, adsense_slot)
    dynamic_banner = build_coupang_dynamic_banner(coupang_banner_html)
    aff_card = build_affiliate_card(
        affiliate_link,
        affiliate_title,
        show_ftc=not bool(dynamic_banner),
    )

    return f"""<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(post.title)} | {html.escape(site_name)}</title>
  <meta name="description" content="{html.escape(post.meta_description)}">
  <style>{BASE_CSS}</style>
  {adsense_head}
</head>
<body>
  <header><div class="wrap"><a href="../index.html">{html.escape(site_name)}</a></div></header>
  <main class="wrap">
    <article>
      <h1>{html.escape(post.title)}</h1>
      <div class="meta">발행일: {html.escape(post.created_at[:10])}</div>
      <div class="tags">{tags_html}</div>
      {top_ad}
      <div class="content">{post.body_html}</div>
      {dynamic_banner}
      {aff_card}
      <div class="source-box">
        참고 원문: <a href="{html.escape(post.source_link, quote=True)}" target="_blank" rel="noopener noreferrer">{html.escape(post.source_title)}</a>
      </div>
    </article>
  </main>
  <footer>© {dt.datetime.now().year} {html.escape(site_name)} · Automated Revenue Content Hub</footer>
</body>
</html>
"""


def rebuild_site_indexes(
    site_dir: Path,
    posts: list[dict[str, Any]],
    site_name: str,
    site_url: str,
    coupang_banner_html: str = "",
) -> None:
    site_url_clean = site_url.rstrip("/")

    cards = []
    for p in posts:
        tags_html = "".join(f'<span class="tag">#{html.escape(t)}</span>' for t in p["tags"])
        cards.append(
            f"""
            <section class="post-card">
              <h2><a href="posts/{html.escape(p['slug'])}.html" style="text-decoration:none;color:inherit;">{html.escape(p['title'])}</a></h2>
              <div class="meta">{html.escape(p['created_at'][:10])}</div>
              <p>{html.escape(p['meta_description'])}</p>
              <div class="tags">{tags_html}</div>
            </section>
            """.strip()
        )

    home_banner = build_coupang_dynamic_banner(coupang_banner_html)
    index_html = f"""<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(site_name)}</title>
  <meta name="description" content="{html.escape(site_name)} - 매일 업데이트되는 트렌드 브리핑">
  <style>{BASE_CSS}</style>
</head>
<body>
  <header><div class="wrap"><a href="index.html">{html.escape(site_name)}</a></div></header>
  <main class="wrap">
    {home_banner}
    {"".join(cards) if cards else "<p>아직 발행된 글이 없습니다.</p>"}
  </main>
  <footer>© {dt.datetime.now().year} {html.escape(site_name)} · <a href="rss.xml">RSS</a> · <a href="sitemap.xml">Sitemap</a></footer>
</body>
</html>
"""
    (site_dir / "index.html").write_text(index_html, encoding="utf-8")

    url_entries = [f"<url><loc>{html.escape(site_url_clean)}/</loc></url>"]
    for p in posts:
        loc = f"{site_url_clean}/posts/{p['slug']}.html"
        lastmod = p["created_at"][:10]
        url_entries.append(
            f"<url><loc>{html.escape(loc)}</loc><lastmod>{html.escape(lastmod)}</lastmod></url>"
        )
    sitemap_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(url_entries)
        + "\n</urlset>\n"
    )
    (site_dir / "sitemap.xml").write_text(sitemap_xml, encoding="utf-8")

    rss_items = []
    for p in posts[:20]:
        loc = f"{site_url_clean}/posts/{p['slug']}.html"
        rss_items.append(
            f"<item><title>{html.escape(p['title'])}</title>"
            f"<link>{html.escape(loc)}</link>"
            f"<description>{html.escape(p['meta_description'])}</description></item>"
        )
    rss_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0"><channel>'
        f"<title>{html.escape(site_name)}</title>"
        f"<link>{html.escape(site_url_clean)}</link>"
        f"<description>{html.escape(site_name)} 자동화 브리핑</description>"
        + "".join(rss_items)
        + "</channel></rss>\n"
    )
    (site_dir / "rss.xml").write_text(rss_xml, encoding="utf-8")


# =============================================================================
# 6. 선택 연동 채널: 텔레그램 & 워드프레스 자동 발행
# =============================================================================
def publish_to_telegram(
    post: GeneratedPost,
    post_url: str,
    bot_token: str,
    chat_id: str,
    affiliate_link: str,
) -> None:
    if not (bot_token and chat_id):
        return
    lines = [post.telegram_summary, "", f"🔗 전체 글 보기: {post_url}"]
    if affiliate_link:
        lines.append(f"🛒 추천 아이템: {affiliate_link}")
        lines.append(f"※ {FTC_DISCLOSURE_KO}")
    text = "\n".join(lines)

    endpoint = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = json.dumps({"chat_id": chat_id, "text": text}).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        resp.read()
    print(f"[텔레그램] 발행 완료: {post.title}")


def publish_to_wordpress(
    post: GeneratedPost,
    wp_url: str,
    wp_user: str,
    wp_app_password: str,
    affiliate_link: str,
    affiliate_title: str,
    coupang_banner_html: str,
) -> None:
    if not (wp_url and wp_user and wp_app_password):
        return
    endpoint = f"{wp_url.rstrip('/')}/wp-json/wp/v2/posts"
    dynamic_banner = build_coupang_dynamic_banner(coupang_banner_html)
    aff_card = build_affiliate_card(
        affiliate_link,
        affiliate_title,
        show_ftc=not bool(dynamic_banner),
    )
    content = "\n".join(part for part in [post.body_html, dynamic_banner, aff_card] if part)
    auth = base64.b64encode(f"{wp_user}:{wp_app_password}".encode("utf-8")).decode("ascii")
    payload = json.dumps(
        {
            "title": post.title,
            "content": content,
            "status": "publish",
            "excerpt": post.meta_description,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=payload,
        headers={
            "Authorization": f"Basic {auth}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        resp.read()
    print(f"[워드프레스] 발행 완료: {post.title}")


# =============================================================================
# 7. 서버비 0원 GitHub Actions 자동 스케줄러 생성기
# =============================================================================
GITHUB_WORKFLOW_YAML = """name: Daily Auto Revenue Publisher

on:
  schedule:
    # 매일 한국시간 오전 8시 (UTC 23:00) 자동 실행
    - cron: "0 23 * * *"
  workflow_dispatch:

permissions:
  contents: write

jobs:
  publish:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.11"

      - name: Run Auto Revenue Bot
        env:
          GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
          ADSENSE_CLIENT_ID: ${{ secrets.ADSENSE_CLIENT_ID }}
          ADSENSE_SLOT_ID: ${{ secrets.ADSENSE_SLOT_ID }}
          AFFILIATE_LINK: ${{ secrets.AFFILIATE_LINK }}
          AFFILIATE_TITLE: ${{ secrets.AFFILIATE_TITLE }}
          COUPANG_BANNER_HTML: ${{ secrets.COUPANG_BANNER_HTML }}
          TELEGRAM_BOT_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}
          TELEGRAM_CHAT_ID: ${{ secrets.TELEGRAM_CHAT_ID }}
          SITE_NAME: "데일리 트렌드 브리핑"
          SITE_URL: ${{ vars.SITE_URL }}
        run: python3 auto_revenue_bot.py --limit 2

      - name: Commit & Push generated site
        run: |
          git config user.name "auto-revenue-bot"
          git config user.email "bot@users.noreply.github.com"
          git add site data
          git diff --staged --quiet || git commit -m "chore: auto-publish daily trend posts"
          git push
"""


def init_github_actions(base_dir: Path) -> Path:
    wf_path = base_dir / ".github" / "workflows" / "auto_publish.yml"
    wf_path.parent.mkdir(parents=True, exist_ok=True)
    wf_path.write_text(GITHUB_WORKFLOW_YAML, encoding="utf-8")
    return wf_path


# =============================================================================
# 8. 메인 실행 파이프라인
# =============================================================================
def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="트렌드 수집 → AI SEO 글 작성 → 수익화 배너 삽입 → 자동 발행 봇"
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=2,
        help="한 번 실행 시 새로 발행할 최대 글 수 (기본값: 2)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("site"),
        help="정적 블로그 HTML 출력 폴더 (기본값: ./site)",
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        default=Path("data/published_history.db"),
        help="중복 방지 SQLite DB 경로 (기본값: ./data/published_history.db)",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="외부 네트워크/API 키 없이 샘플 데이터로 즉시 전체 파이프라인 테스트",
    )
    parser.add_argument(
        "--init-github-actions",
        action="store_true",
        help="GitHub Actions 매일 자동 실행 워크플로 파일(.github/workflows/auto_publish.yml) 생성",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if args.init_github_actions:
        wf_path = init_github_actions(Path.cwd())
        print(f"[완료] GitHub Actions 자동화 파일 생성: {wf_path}")
        return 0

    site_name = os.getenv("SITE_NAME", "데일리 트렌드 브리핑")
    site_url = os.getenv("SITE_URL", "https://your-username.github.io/your-repo/site")
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODELS[0]).strip()
    adsense_client = os.getenv("ADSENSE_CLIENT_ID", "").strip()
    adsense_slot = os.getenv("ADSENSE_SLOT_ID", "").strip()
    affiliate_link = os.getenv(
        "AFFILIATE_LINK",
        "https://link.coupang.com/a/example" if args.demo else "",
    ).strip()
    affiliate_title = os.getenv(
        "AFFILIATE_TITLE", "오늘의 쿠팡 타임특가·골드박스 보러가기"
    ).strip()
    coupang_banner_html = os.getenv("COUPANG_BANNER_HTML", "").strip()
    tg_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    wp_url = os.getenv("WP_URL", "").strip()
    wp_user = os.getenv("WP_USER", "").strip()
    wp_pass = os.getenv("WP_APP_PASSWORD", "").strip()

    custom_feeds = [
        u.strip() for u in os.getenv("RSS_FEEDS", "").split(",") if u.strip()
    ]
    feed_urls = custom_feeds or DEFAULT_FEEDS

    db = HistoryDB(args.db_path)
    posts_dir = args.output_dir / "posts"
    posts_dir.mkdir(parents=True, exist_ok=True)

    items = get_demo_items() if args.demo else fetch_rss_items(feed_urls)
    if not items:
        print("[안내] 수집된 RSS 항목이 없어 종료합니다.")
        return 0

    published_count = 0
    for item in items:
        if published_count >= args.limit:
            break
        if db.is_published(item.link):
            continue

        if gemini_key and not args.demo:
            try:
                post = generate_with_gemini(item, gemini_key, gemini_model)
            except Exception as exc:
                print(f"[경고] Gemini 생성 실패, 로컬 템플릿으로 대체합니다: {exc}", file=sys.stderr)
                post = generate_fallback_post(item)
        else:
            post = generate_fallback_post(item)

        html_doc = render_post_html(
            post=post,
            site_name=site_name,
            adsense_client=adsense_client,
            adsense_slot=adsense_slot,
            affiliate_link=affiliate_link,
            affiliate_title=affiliate_title,
            coupang_banner_html=coupang_banner_html,
        )
        out_file = posts_dir / f"{post.slug}.html"
        out_file.write_text(html_doc, encoding="utf-8")
        db.save_post(post)
        published_count += 1
        print(f"[생성] {out_file} ({post.title})")

        post_url = f"{site_url.rstrip('/')}/posts/{post.slug}.html"
        try:
            publish_to_telegram(post, post_url, tg_token, tg_chat, affiliate_link)
        except Exception as exc:
            print(f"[경고] 텔레그램 발행 실패: {exc}", file=sys.stderr)

        try:
            publish_to_wordpress(
                post,
                wp_url,
                wp_user,
                wp_pass,
                affiliate_link,
                affiliate_title,
                coupang_banner_html,
            )
        except Exception as exc:
            print(f"[경고] 워드프레스 발행 실패: {exc}", file=sys.stderr)

    all_posts = db.list_recent_posts(limit=100)
    rebuild_site_indexes(
        args.output_dir,
        all_posts,
        site_name,
        site_url,
        coupang_banner_html=coupang_banner_html,
    )
    print(f"[완료] 신규 {published_count}건 발행 / 전체 인덱스 {len(all_posts)}건 업데이트 완료")
    print(f"[미리보기] {(args.output_dir / 'index.html').resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
