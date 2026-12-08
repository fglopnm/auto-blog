#!/usr/bin/env python3
"""
Auto Revenue Bot (자동화 수익형 콘텐츠 발행 파이프라인)
======================================================
외부 라이브러리 설치 없이 Python 표준 라이브러리만으로 동작하는
1인 수익화 자동화 프로그램입니다.

[수익화 및 체류시간 강화 구조]
1. 최신 트렌드/뉴스 RSS 자동 수집 (SQLite 중복 발행 방지)
2. Gemini API로 오리지널 SEO 블로그 글 + 텔레그램 요약 자동 생성
   (신규 AQ. 인증 키용 x-goog-api-key 헤더 및 최신 gemini-3.5-flash-lite 모델 지원)
3. Google AdSense 광고 슬롯 + 쿠팡 파트너스 실시간 다이나믹 배너 + 제휴 카드 + 공정위 문구 자동 삽입
4. 유명 블로그 스타일 자동 카테고리 분류 + 실시간 키워드 검색 + 인기 태그 필터 + 찜하기(북마크)
5. 합법적 RSS 실시간 이슈 큐레이션 위젯 + 게시글 하단 함께 보면 좋은 글 추천
6. `--init-github-actions` 옵션으로 서버비 0원 매일 자동 실행 워크플로 생성
"""

from __future__ import annotations

import argparse
import base64
import collections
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
    "Mozilla/5.0 (compatible; AutoRevenueBot/1.4; +https://github.com/)"
)

FTC_DISCLOSURE_KO = (
    "이 포스팅은 쿠팡 파트너스 등 제휴 마케팅 활동의 일환으로, "
    "이에 따른 일정액의 수수료를 제공받을 수 있습니다."
)

# 유명 블로그 스타일 자동 카테고리 규칙 (키워드 매칭)
CATEGORY_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("다이소·생활", ("다이소", "생활", "자취", "주방", "청소", "수납", "다이클로", "패딩", "와츠", "100엔", "꿀템", "품절")),
    ("편의점·식품", ("편의점", "gs25", "cu", "세븐일레븐", "이마트24", "코스트코", "간식", "케이크", "와인", "위스키", "음료", "먹거리", "신상")),
    ("뷰티·헬스", ("올리브영", "뷰티", "화장품", "스킨케어", "영양제", "건기식", "건강", "운동", "홈트")),
    ("IT·가전", ("ai", "인공지능", "노트북", "스마트폰", "이어폰", "가전", "청소기", "키보드", "배터리", "전기차", "보안", "페이코", "앱")),
    ("경제·이슈", ("비트코인", "코인", "주식", "금융", "경제", "부동산", "환율", "금리", "할인", "특가", "가성비")),
]


def classify_category(title: str, meta_description: str, tags: list[str]) -> str:
    blob = f"{title} {meta_description} {' '.join(tags)}".lower()
    for category_name, keywords in CATEGORY_RULES:
        if any(kw in blob for kw in keywords):
            return category_name
    return "트렌드·기타"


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

    def list_recent_posts(self, limit: int = 500) -> list[dict[str, Any]]:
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
            result = []
            for r in rows:
                tags = json.loads(r["tags_json"])
                result.append(
                    {
                        "slug": r["slug"],
                        "title": r["title"],
                        "meta_description": r["meta_description"],
                        "tags": tags,
                        "category": classify_category(r["title"], r["meta_description"], tags),
                        "created_at": r["created_at"],
                    }
                )
            return result


# =============================================================================
# 3. 트렌드 RSS 수집기
# =============================================================================
def strip_html_tags(raw: str) -> str:
    clean = re.sub(r"<[^>]+>", " ", raw or "")
    clean = html.unescape(clean)
    return re.sub(r"\s+", " ", clean).strip()


def fetch_rss_items(feed_urls: list[str], max_per_feed: int = 8) -> list[NewsItem]:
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
            title=f"다이소 5천원 패딩 조끼 품절 대란! 실속 구매 팁 ({today})",
            link=f"https://example.com/demo/daiso-vest-{today}",
            published=today,
            summary=(
                "초저가 가성비 생활템과 겨울 방한 아이템이 인기를 끌면서 "
                "매장 재고 조회 및 온라인 재입고 알림 활용법이 주목받고 있습니다."
            ),
        ),
        NewsItem(
            title=f"편의점 신상 간식·가성비 디저트 인기 비교 ({today})",
            link=f"https://example.com/demo/cvs-snack-{today}",
            published=today,
            summary=(
                "주요 편의점 브랜드가 출시한 신상 디저트와 할인 행사 상품을 "
                "가격·칼로리·구매 팁 기준으로 정리했습니다."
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
원문을 그대로 베끼지 말고, 핵심 배경·장단점 비교·구매/실천 체크리스트·자주 묻는 질문(FAQ) 중심으로 재구성하세요.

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
        tags=parsed.get("tags", ["트렌드", "꿀템"])[:5],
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
    <p>최근 <strong>{safe_title}</strong> 이슈가 빠르게 확산되면서 관련 상품과 소비자의 관심도 함께 높아지고 있습니다. 핵심 포인트만 미리 파악하면 불필요한 시행착오를 줄이고 더 실속 있는 선택을 할 수 있습니다.</p>
    <h2>2. 구매·활용 전 체크리스트</h2>
    <ul>
      <li>실제 후기와 가격 대비 만족도를 먼저 비교해 보세요.</li>
      <li>품절이 잦은 인기 상품은 온라인 재입고 알림이나 유사 대체템을 함께 확인하는 것이 좋습니다.</li>
      <li>행사·카드 할인 적용 여부와 배송비까지 포함한 최종 가격을 확인하세요.</li>
    </ul>
    <h2>3. 자주 묻는 질문 (FAQ)</h2>
    <p><strong>Q. 오프라인 매장에 재고가 없으면 어떻게 하나요?</strong><br>온라인 몰이나 쿠팡 등 대체 판매처에서 유사 스펙의 가성비 제품을 비교해 보시는 것이 빠릅니다.</p>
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
        tags=["트렌드", "가성비", "꿀템"],
        body_html=body_html,
        telegram_summary=telegram_summary,
        source_title=item.title,
        source_link=item.link,
        created_at=now_iso,
    )


# =============================================================================
# 5. 수익화 블록 & 정적 블로그 빌더 (카테고리 + 실시간 검색 + 북마크 + 이슈 큐레이션)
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


def build_live_curation_widget(curated_items: list[NewsItem]) -> str:
    """타 사이트 무단 미러링 대신 합법적인 RSS 헤드라인·출처 큐레이션 위젯"""
    if not curated_items:
        return ""
    rows = []
    for it in curated_items[:5]:
        rows.append(
            f'<li><a href="{html.escape(it.link, quote=True)}" target="_blank" rel="noopener noreferrer">'
            f'{html.escape(it.title)}</a></li>'
        )
    return f"""
    <section class="curation-box" aria-label="실시간 인기 이슈 모아보기">
      <div class="curation-head">
        <span class="live-dot"></span>
        <strong>지금 뜨는 관련 이슈 속보</strong>
        <span class="curation-sub">원문 출처 바로가기</span>
      </div>
      <ul class="curation-list">{"".join(rows)}</ul>
    </section>
    """.strip()


BASE_CSS = """
:root { --bg:#f8fafc; --card:#ffffff; --text:#0f172a; --muted:#475569; --accent:#2563eb; --border:#e2e8f0; }
* { box-sizing:border-box; }
body { margin:0; font-family:-apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Noto Sans KR",sans-serif; background:var(--bg); color:var(--text); line-height:1.75; }
header { background:#0f172a; color:#fff; padding:20px 16px 0; }
.wrap { max-width:820px; margin:0 auto; padding:0 16px; }
header .header-row { display:flex; align-items:center; justify-content:space-between; gap:12px; flex-wrap:wrap; padding-bottom:16px; }
header a { color:#fff; text-decoration:none; font-weight:700; font-size:1.22rem; }
header .home-pill { font-size:.85rem; font-weight:500; background:rgba(255,255,255,.15); padding:6px 12px; border-radius:999px; }
.cat-nav { display:flex; gap:6px; overflow-x:auto; padding-bottom:12px; scrollbar-width:none; }
.cat-nav::-webkit-scrollbar { display:none; }
.cat-tab { border:none; background:rgba(255,255,255,.1); color:#e2e8f0; padding:7px 14px; border-radius:999px; font-size:.86rem; cursor:pointer; white-space:nowrap; transition:.15s; }
.cat-tab:hover { background:rgba(255,255,255,.2); color:#fff; }
.cat-tab.active { background:var(--accent); color:#fff; font-weight:700; }
.cat-count { opacity:.82; font-size:.78rem; margin-left:4px; }
main { padding:24px 0 60px; }
article, .post-card, .search-panel, .related-box, .curation-box { background:var(--card); border:1px solid var(--border); border-radius:14px; padding:22px; margin-bottom:18px; box-shadow:0 2px 8px rgba(15,23,42,.04); }
.search-panel { padding:16px 20px; }
.search-row { display:flex; gap:8px; align-items:center; }
.search-input { flex:1; padding:11px 14px; font-size:.98rem; border:1.5px solid #cbd5e1; border-radius:10px; outline:none; background:#fff; color:var(--text); }
.search-input:focus { border-color:var(--accent); box-shadow:0 0 0 3px rgba(37,99,235,.12); }
.clear-btn { padding:10px 14px; border:1px solid #cbd5e1; background:#f1f5f9; color:#334155; border-radius:10px; font-size:.88rem; cursor:pointer; display:none; }
.clear-btn.show { display:inline-block; }
.filter-chips { display:flex; gap:8px; flex-wrap:wrap; margin-top:12px; }
.chip { border:1px solid #cbd5e1; background:#f8fafc; color:#334155; font-size:.8rem; padding:4px 11px; border-radius:999px; cursor:pointer; transition:.15s; }
.chip:hover { border-color:var(--accent); color:var(--accent); }
.chip.active { background:var(--accent); border-color:var(--accent); color:#fff; font-weight:600; }
.search-status { margin-top:10px; font-size:.85rem; color:var(--muted); }
.empty-state { text-align:center; padding:36px 20px; color:var(--muted); background:var(--card); border:1px dashed #cbd5e1; border-radius:14px; display:none; }
.curation-box { padding:16px 20px; background:linear-gradient(180deg,#ffffff,#f8fafc); }
.curation-head { display:flex; align-items:center; gap:8px; margin-bottom:10px; font-size:.95rem; }
.live-dot { width:8px; height:8px; border-radius:50%; background:#ef4444; display:inline-block; }
.curation-sub { margin-left:auto; font-size:.78rem; color:var(--muted); }
.curation-list { list-style:none; margin:0; padding:0; display:grid; gap:7px; }
.curation-list a { color:#334155; text-decoration:none; font-size:.9rem; display:block; padding:4px 0; border-bottom:1px dashed #e2e8f0; }
.curation-list li:last-child a { border-bottom:none; }
.curation-list a:hover { color:var(--accent); }
.card-top { display:flex; align-items:center; justify-content:space-between; gap:8px; margin-bottom:8px; }
.cat-badge { display:inline-block; background:#e0e7ff; color:#3730a3; font-size:.76rem; font-weight:700; padding:3px 9px; border-radius:6px; }
.bookmark-btn { border:1px solid #cbd5e1; background:#fff; color:#475569; border-radius:8px; padding:4px 10px; font-size:.8rem; cursor:pointer; }
.bookmark-btn.saved { background:#fef3c7; border-color:#f59e0b; color:#b45309; font-weight:700; }
h1 { margin-top:6px; font-size:1.68rem; line-height:1.35; }
h2 { margin-top:1.8em; font-size:1.24rem; border-left:4px solid var(--accent); padding-left:10px; }
.post-card h2 { margin:4px 0 8px; border-left:none; padding-left:0; font-size:1.2rem; }
.meta { color:var(--muted); font-size:.88rem; margin-bottom:10px; }
.tags { display:flex; gap:8px; flex-wrap:wrap; margin:12px 0 0; }
.tag { background:#eff6ff; color:#1d4ed8; font-size:.78rem; padding:3px 10px; border-radius:999px; }
.ad-box { margin:22px 0; padding:12px; text-align:center; background:#f8fafc; border-radius:10px; }
.dynamic-banner-box { margin:20px 0; padding:18px; background:#ffffff; border:1px solid #bfdbfe; border-radius:14px; text-align:center; }
.dynamic-banner-inner { display:flex; justify-content:center; align-items:center; overflow-x:auto; margin:10px 0; }
.affiliate-card { margin:22px 0; padding:22px; background:linear-gradient(135deg,#eff6ff,#f8fafc); border:1px solid #bfdbfe; border-radius:14px; }
.affiliate-badge { display:inline-block; background:var(--accent); color:#fff; font-size:.75rem; font-weight:700; padding:2px 8px; border-radius:6px; margin-bottom:8px; }
.cta-btn { display:inline-block; margin-top:8px; background:var(--accent); color:#fff; text-decoration:none; font-weight:700; padding:11px 18px; border-radius:10px; }
.cta-btn:hover { background:#1d4ed8; }
.ftc-note { margin-top:12px; font-size:.78rem; color:var(--muted); }
.source-box { margin-top:26px; padding-top:14px; border-top:1px solid var(--border); font-size:.85rem; color:var(--muted); }
.related-box h3 { margin:0 0 12px; font-size:1.05rem; }
.related-list { list-style:none; margin:0; padding:0; display:grid; gap:10px; }
.related-list a { display:block; padding:10px 12px; border:1px solid var(--border); border-radius:10px; text-decoration:none; color:var(--text); font-weight:500; }
.related-list a:hover { border-color:var(--accent); color:var(--accent); background:#f8fafc; }
footer { text-align:center; color:var(--muted); font-size:.85rem; padding:28px 16px; border-top:1px solid var(--border); }
""".strip()


def build_related_posts_html(recent_posts: list[dict[str, Any]], current_slug: str) -> str:
    others = [p for p in recent_posts if p["slug"] != current_slug][:4]
    if not others:
        return ""
    items_html = "".join(
        f'<li><a href="{html.escape(p["slug"])}.html">'
        f'<span class="cat-badge" style="margin-right:8px;">{html.escape(p["category"])}</span>'
        f'{html.escape(p["title"])}</a></li>'
        for p in others
    )
    return f"""
    <section class="related-box">
      <h3>함께 보면 좋은 최신 글</h3>
      <ul class="related-list">{items_html}</ul>
    </section>
    """.strip()


def render_post_html(
    post: GeneratedPost,
    site_name: str,
    adsense_client: str,
    adsense_slot: str,
    affiliate_link: str,
    affiliate_title: str,
    coupang_banner_html: str,
    recent_posts: list[dict[str, Any]] | None = None,
) -> str:
    adsense_head = (
        f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js'
        f'?client={html.escape(adsense_client)}" crossorigin="anonymous"></script>'
        if adsense_client
        else ""
    )
    category = classify_category(post.title, post.meta_description, post.tags)
    tags_html = "".join(f'<span class="tag">#{html.escape(t)}</span>' for t in post.tags)
    top_ad = build_adsense_block(adsense_client, adsense_slot)
    dynamic_banner = build_coupang_dynamic_banner(coupang_banner_html)
    aff_card = build_affiliate_card(
        affiliate_link,
        affiliate_title,
        show_ftc=not bool(dynamic_banner),
    )
    related_html = build_related_posts_html(recent_posts or [], post.slug)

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
  <header>
    <div class="wrap header-row">
      <a href="../index.html">{html.escape(site_name)}</a>
      <a class="home-pill" href="../index.html">🔍 카테고리 · 전체 검색</a>
    </div>
  </header>
  <main class="wrap">
    <article>
      <div class="card-top">
        <span class="cat-badge">{html.escape(category)}</span>
      </div>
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
    {related_html}
  </main>
  <footer>© {dt.datetime.now().year} {html.escape(site_name)} · Automated Revenue Content Hub</footer>
</body>
</html>
"""


INDEX_SEARCH_JS = """
(function() {
  const STORAGE_KEY = 'auto_blog_bookmarks_v1';
  const input = document.getElementById('searchInput');
  const clearBtn = document.getElementById('clearBtn');
  const statusEl = document.getElementById('searchStatus');
  const emptyEl = document.getElementById('emptyState');
  const cards = Array.from(document.querySelectorAll('.post-card'));
  const chips = Array.from(document.querySelectorAll('.chip'));
  const catTabs = Array.from(document.querySelectorAll('.cat-tab'));
  const savedCountEl = document.getElementById('savedCount');

  let activeCat = '';
  let activeTag = '';

  function loadSaved() {
    try { return new Set(JSON.parse(localStorage.getItem(STORAGE_KEY) || '[]')); }
    catch { return new Set(); }
  }
  function saveSet(set) {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(Array.from(set))); } catch {}
  }

  let savedSet = loadSaved();

  function syncBookmarkUI() {
    if (savedCountEl) savedCountEl.textContent = '(' + savedSet.size + ')';
    cards.forEach(card => {
      const slug = card.dataset.slug || '';
      const btn = card.querySelector('.bookmark-btn');
      if (!btn) return;
      const isSaved = savedSet.has(slug);
      btn.classList.toggle('saved', isSaved);
      btn.textContent = isSaved ? '★ 찜됨' : '☆ 찜하기';
    });
  }

  function applyFilter() {
    const q = (input.value || '').trim().toLowerCase();
    clearBtn.classList.toggle('show', q.length > 0 || activeTag !== '' || activeCat !== '');
    let visible = 0;

    cards.forEach(card => {
      const text = card.dataset.search || '';
      const tags = (card.dataset.tags || '').split('|').filter(Boolean);
      const cat = card.dataset.category || '';
      const slug = card.dataset.slug || '';
      const matchQuery = !q || text.includes(q);
      const matchTag = !activeTag || tags.includes(activeTag);
      const matchCat = !activeCat || (activeCat === '__SAVED__' ? savedSet.has(slug) : cat === activeCat);
      const show = matchQuery && matchTag && matchCat;
      card.style.display = show ? '' : 'none';
      if (show) visible++;
    });

    if (q || activeTag || activeCat) {
      const catLabel = activeCat === '__SAVED__' ? '★ 찜한 글' : activeCat;
      const label = [catLabel, activeTag ? '#' + activeTag : '', q ? '"' + input.value.trim() + '"' : ''].filter(Boolean).join(' · ');
      statusEl.textContent = label + ' 결과: ' + visible + '건 (전체 ' + cards.length + '건)';
    } else {
      statusEl.textContent = '전체 ' + cards.length + '개의 글이 카테고리별로 정리되어 있습니다.';
    }
    emptyEl.style.display = (cards.length > 0 && visible === 0) ? 'block' : 'none';
  }

  cards.forEach(card => {
    const btn = card.querySelector('.bookmark-btn');
    if (!btn) return;
    btn.addEventListener('click', () => {
      const slug = card.dataset.slug || '';
      if (savedSet.has(slug)) savedSet.delete(slug);
      else savedSet.add(slug);
      saveSet(savedSet);
      syncBookmarkUI();
      applyFilter();
    });
  });

  catTabs.forEach(tab => {
    tab.addEventListener('click', () => {
      activeCat = tab.dataset.cat || '';
      catTabs.forEach(t => t.classList.toggle('active', t === tab));
      applyFilter();
    });
  });

  chips.forEach(chip => {
    chip.addEventListener('click', () => {
      activeTag = chip.dataset.tag || '';
      chips.forEach(c => c.classList.toggle('active', c === chip));
      applyFilter();
    });
  });

  input.addEventListener('input', applyFilter);
  clearBtn.addEventListener('click', () => {
    input.value = '';
    activeTag = '';
    activeCat = '';
    chips.forEach(c => c.classList.toggle('active', c.dataset.tag === ''));
    catTabs.forEach(t => t.classList.toggle('active', t.dataset.cat === ''));
    applyFilter();
    input.focus();
  });

  syncBookmarkUI();
  applyFilter();
})();
""".strip()


def rebuild_site_indexes(
    site_dir: Path,
    posts: list[dict[str, Any]],
    site_name: str,
    site_url: str,
    coupang_banner_html: str = "",
    curated_items: list[NewsItem] | None = None,
) -> None:
    site_url_clean = site_url.rstrip("/")

    # 1) 카테고리 탭 + 글 개수 자동 집계
    cat_counter: collections.Counter[str] = collections.Counter(p["category"] for p in posts)
    ordered_cats = [name for name, _ in CATEGORY_RULES if cat_counter.get(name, 0) > 0]
    if cat_counter.get("트렌드·기타", 0) > 0:
        ordered_cats.append("트렌드·기타")

    cat_tabs_html = [
        f'<button type="button" class="cat-tab active" data-cat="">전체<span class="cat-count">({len(posts)})</span></button>'
    ]
    for cname in ordered_cats:
        cat_tabs_html.append(
            f'<button type="button" class="cat-tab" data-cat="{html.escape(cname, quote=True)}">'
            f'{html.escape(cname)}<span class="cat-count">({cat_counter[cname]})</span></button>'
        )
    cat_tabs_html.append(
        '<button type="button" class="cat-tab" data-cat="__SAVED__">★ 찜한 글<span id="savedCount" class="cat-count">(0)</span></button>'
    )

    # 2) 인기 태그 상위 10개
    tag_counter: collections.Counter[str] = collections.Counter()
    for p in posts:
        for t in p["tags"]:
            if t.strip():
                tag_counter[t.strip()] += 1
    top_tags = [tag for tag, _ in tag_counter.most_common(10)]

    chips_html = ['<button type="button" class="chip active" data-tag="">전체 태그</button>']
    for tag in top_tags:
        chips_html.append(
            f'<button type="button" class="chip" data-tag="{html.escape(tag, quote=True)}">#{html.escape(tag)}</button>'
        )

    # 3) 게시글 카드 목록
    cards = []
    for p in posts:
        tags_html = "".join(f'<span class="tag">#{html.escape(t)}</span>' for t in p["tags"])
        search_blob = f"{p['category']} {p['title']} {p['meta_description']} {' '.join(p['tags'])}".lower()
        tags_attr = "|".join(t.strip() for t in p["tags"] if t.strip())
        cards.append(
            f"""
            <section class="post-card" data-slug="{html.escape(p['slug'], quote=True)}" data-category="{html.escape(p['category'], quote=True)}" data-search="{html.escape(search_blob, quote=True)}" data-tags="{html.escape(tags_attr, quote=True)}">
              <div class="card-top">
                <span class="cat-badge">{html.escape(p['category'])}</span>
                <button type="button" class="bookmark-btn">☆ 찜하기</button>
              </div>
              <h2><a href="posts/{html.escape(p['slug'])}.html" style="text-decoration:none;color:inherit;">{html.escape(p['title'])}</a></h2>
              <div class="meta">{html.escape(p['created_at'][:10])}</div>
              <p>{html.escape(p['meta_description'])}</p>
              <div class="tags">{tags_html}</div>
            </section>
            """.strip()
        )

    home_banner = build_coupang_dynamic_banner(coupang_banner_html)
    curation_widget = build_live_curation_widget(curated_items or [])

    index_html = f"""<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(site_name)}</title>
  <meta name="description" content="{html.escape(site_name)} - 매일 업데이트되는 카테고리별 꿀템 브리핑">
  <style>{BASE_CSS}</style>
</head>
<body>
  <header>
    <div class="wrap">
      <div class="header-row">
        <a href="index.html">{html.escape(site_name)}</a>
      </div>
      <nav class="cat-nav" aria-label="카테고리 메뉴">
        {"".join(cat_tabs_html)}
      </nav>
    </div>
  </header>
  <main class="wrap">
    <section class="search-panel" aria-label="게시글 검색">
      <div class="search-row">
        <input id="searchInput" class="search-input" type="search" placeholder="키워드로 검색하세요 (예: 다이소, 편의점, 가성비, 패딩...)" autocomplete="off">
        <button id="clearBtn" class="clear-btn" type="button">초기화</button>
      </div>
      <div class="filter-chips">{"".join(chips_html)}</div>
      <div id="searchStatus" class="search-status"></div>
    </section>
    {home_banner}
    {curation_widget}
    <div id="postList">
      {"".join(cards) if cards else "<p>아직 발행된 글이 없습니다.</p>"}
    </div>
    <div id="emptyState" class="empty-state">
      조건에 맞는 글이 없습니다. 다른 카테고리나 키워드를 선택해 보세요.
    </div>
  </main>
  <footer>© {dt.datetime.now().year} {html.escape(site_name)} · <a href="rss.xml">RSS</a> · <a href="sitemap.xml">Sitemap</a></footer>
  <script>{INDEX_SEARCH_JS}</script>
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
          SITE_NAME: "오늘의 품절·가성비 꿀템 브리핑"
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

    site_name = os.getenv("SITE_NAME", "오늘의 품절·가성비 꿀템 브리핑")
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

        recent_before = db.list_recent_posts(limit=10)
        html_doc = render_post_html(
            post=post,
            site_name=site_name,
            adsense_client=adsense_client,
            adsense_slot=adsense_slot,
            affiliate_link=affiliate_link,
            affiliate_title=affiliate_title,
            coupang_banner_html=coupang_banner_html,
            recent_posts=recent_before,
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

    all_posts = db.list_recent_posts(limit=500)
    rebuild_site_indexes(
        args.output_dir,
        all_posts,
        site_name,
        site_url,
        coupang_banner_html=coupang_banner_html,
        curated_items=items,
    )
    print(f"[완료] 신규 {published_count}건 발행 / 전체 인덱스 {len(all_posts)}건 업데이트 완료")
    print(f"[미리보기] {(args.output_dir / 'index.html').resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
