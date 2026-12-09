#!/usr/bin/env python3
"""
Auto Revenue Bot v3.3 (국내외 유튜버·스트리머·버튜버·게임·커뮤니티 핫이슈 RSS + 안전 브리핑)
==================================================================================================
외부 라이브러리 설치 없이 Python 표준 라이브러리만으로 동작하는
1인 수익화·고체류시간 콘텐츠 포털 자동화 프로그램입니다.

[v2.3 핵심 업그레이드]
1. 6대 핵심 분야 멀티 RSS 수집 (1회 최대 48건 후보 수집, 하루 4회 × 4건 = 하루 16건 발행):
   - 품절·가성비 꿀템 / 직장인·자격증·지원금 / AI·IT 실무 / 주거·청약·교통비 / N잡·소상공인 / 실시간 핫이슈
2. AI 심층 SEO 가이드 (2,400~3,000자 이상) + 검색 최적화:
   - <link rel="canonical"> 표준 주소 및 Google/Naver JSON-LD(Article) 구조화 데이터 자동 삽입
3. 10개 단위 숫자 페이지네이션 (< 이전 [1] [2] [3] 다음 >):
   - 글이 10개 초과 시 자동으로 페이지 번호 생성 (카테고리·태그·검색 필터와 연동)
4. 방문자 가독성 & 체류시간 UX:
   - 게시글 하단 🔗 링크 복사(공유) 버튼 + ⬅️ 이전 글 / 다음 글 ➡️ 이동
   - 본문 글자 크기 조절 (가- / 가+) & 🌙 다크모드/☀️ 라이트모드 & ⬆ 맨 위로 버튼
   - 카드별 예상 읽기 시간(⏱ 약 N분) 표시 + 무료 실용 계산기 + 찜하기 + 최근 본 글
5. 저작권 안전 자동 이미지 수집 (Pexels / Pixabay / Openverse CC0) + 맞춤형 SVG 썸네일 백업
"""

from __future__ import annotations

import argparse
import base64
import collections
import datetime as dt
import html
import json
import math
import os
import re
import sqlite3
import sys
import textwrap
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any


# =============================================================================
# 1. 기본 설정 (6대 고클릭·실용 멀티 RSS & 카테고리 규칙 & 이미지 팔레트)
# =============================================================================
DEFAULT_FEEDS = [
    # 1) 품절대란·신상·가성비 꿀템 (쿠팡 전환율 최상)
    (
        "https://news.google.com/rss/search?q="
        "%28%EB%8B%A4%EC%9D%B4%EC%86%8C%20OR%20%ED%8E%B8%EC%9D%98%EC%A0%90%20OR%20"
        "%EC%98%AC%EB%A6%AC%EB%B8%8C%EC%98%81%20OR%20%EC%BD%94%EC%8A%A4%ED%8A%B8%EC%BD%94%29%20"
        "%28%ED%92%88%EC%A0%88%20OR%20%EC%8B%A0%EC%83%81%20OR%20%EA%BF%80%ED%85%9C%20OR%20"
        "%EA%B0%80%84%EC%84%B1%EB%B9%84%29%20when%3A7d&hl=ko&gl=KR&ceid=KR:ko"
    ),
    # 2) 직장인·비전문직·전문직 필수 (자격증·국비지원·연말정산·실업급여·정부지원금)
    (
        "https://news.google.com/rss/search?q="
        "%28%EC%A7%81%EC%9E%A5%EC%9D%B8%20OR%20%EC%9E%90%EA%B2%A9%EC%A6%9D%20OR%20"
        "%EA%B5%AD%EB%B9%84%EC%A7%80%EC%9B%90%20OR%20%EC%97%B0%EB%A7%90%EC%A0%95%EC%82%B0%20OR%20"
        "%EC%8B%A4%EC%97%85%EA%B8%89%EC%97%AC%20OR%20%EC%A0%95%EB%B6%80%EC%A7%80%EC%9B%90%EA%B8%88%29%20when%3A7d&hl=ko&gl=KR&ceid=KR:ko"
    ),
    # 3) IT·AI 업무 자동화·생산성 무료 툴·생활 꿀팁
    (
        "https://news.google.com/rss/search?q="
        "%28AI%20%EC%97%85%EB%AC%B4%20OR%20%EC%A0%9C%EB%AF%B8%EB%82%98%EC%9D%B4%20OR%20"
        "%EC%83%9D%EC%82%B0%EC%84%B1%20%EC%95%B1%20OR%20%EB%AC%B4%EB%A3%8C%20%ED%88%B4%20OR%20"
        "%EC%83%9D%ED%99%9C%EA%BF%80%ED%8C%81%29%20when%3A7d&hl=ko&gl=KR&ceid=KR:ko"
    ),
    # 4) 주거·청약·월세지원·교통비·K패스·생활비 절약
    (
        "https://news.google.com/rss/search?q="
        "%28%EC%B2%AD%EB%85%84%20%EC%9B%94%EC%84%B8%EC%A7%80%EC%9B%90%20OR%20K%ED%8C%A8%EC%8A%A4%20OR%20"
        "%EC%A3%BC%EA%B1%B0%EA%B8%89%EC%97%AC%20OR%20%EC%B2%AD%EC%95%BD%20OR%20%EA%B3%B5%EA%B3%BC%EA%B8%88%20%EC%A0%88%EC%95%BD%29%20when%3A7d&hl=ko&gl=KR&ceid=KR:ko"
    ),
    # 5) 소상공인·자영업·N잡·부업·창업 지원
    (
        "https://news.google.com/rss/search?q="
        "%28%EC%86%8C%EC%83%81%EA%B3%B5%EC%9D%B8%20%EC%A7%80%EC%9B%90%EA%B8%88%20OR%20"
        "%ED%94%84%EB%A6%AC%EB%9E%9C%EC%84%9C%20%EC%84%B8%EA%B8%88%20OR%20%EB%B6%80%EC%97%85%20OR%20"
        "%EC%B0%BD%EC%97%85%EC%A7%80%EC%9B%90%29%20when%3A7d&hl=ko&gl=KR&ceid=KR:ko"
    ),
    # 6) 대한민국 실시간 주요 핫이슈
    "https://news.google.com/rss?hl=ko&gl=KR&ceid=KR:ko",
    # 7) 국내외 유튜버·스트리머·버튜버·게임·커뮤니티 실시간 핫이슈
    (
        "https://news.google.com/rss/search?q="
        "%28%EC%9C%A0%ED%8A%9C%EB%B2%84%20OR%20%EC%8A%A4%ED%8A%B8%EB%A6%AC%EB%A8%B8%20OR%20%EB%B2%84%ED%8A%9C%EB%B2%84%20OR%20%EB%B2%84%EC%B6%94%EC%96%BC%20OR%20%EC%B9%98%EC%A7%80%EC%A7%81%20OR%20%EC%88%B2%20SOOP%20OR%20%ED%8A%B8%EC%9C%84%EC%B9%98%20OR%20%ED%99%80%EB%A1%9C%EB%9D%BC%EC%9D%B4%EB%B8%8C%20OR%20%EC%9D%B4%EC%84%B8%EB%8F%8C%20OR%20%EC%8A%A4%ED%85%94%EB%9D%BC%EC%9D%B4%EB%B8%8C%20OR%20%EC%8B%A0%EC%9E%91%20%EA%B2%8C%EC%9E%84%20OR%20%EC%97%85%EB%8D%B0%EC%9D%B4%ED%8A%B8%20OR%20%EB%94%94%EC%8B%9C%20OR%20%EC%97%90%ED%8E%A8%EC%BD%94%EB%A6%AC%EC%95%84%29%20when%3A7d&hl=ko&gl=KR&ceid=KR:ko"
    ),
]

DEFAULT_GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.6-flash",
    "gemini-3.8-flash",
    "gemini-2.5-flash-lite",
]

USER_AGENT = (
    "Mozilla/5.0 (compatible; AutoRevenueBot/3.3; +https://github.com/)"
)

FTC_DISCLOSURE_KO = (
    "이 포스팅은 쿠팡 파트너스·텐핑·애드픽 등 제휴 마케팅 활동의 일환으로, "
    "이에 따른 일정액의 수수료를 제공받을 수 있습니다."
)

FTC_DISCLOSURE_GENERAL_KO = (
    "이 포스팅은 제휴 마케팅 활동의 일환으로, "
    "이에 따른 일정액의 수수료를 제공받을 수 있습니다."
)

# 카테고리별 제휴 플랫폼 기본 문구 (텐핑/애드픽/링크프라이스/마이리얼트립 등 환경변수 연동용)
CATEGORY_PLATFORM_PRESETS: dict[str, dict[str, str]] = {
    "취업·자격증·지원금": {
        "badge": "맞춤 제휴 혜택",
        "title": "💼 직장인·청년 지원금 & 국비·자격증 혜택 무료 확인하기",
        "desc": "내 조건에 맞는 정부지원금·환급금·자격증 교육 혜택을 빠르게 조회해 보세요.",
        "cta": "혜택 조건 바로 확인하기 →",
    },
    "경제·핫이슈": {
        "badge": "맞춤 금융·절약 혜택",
        "title": "📈 생활비 절약·금융·카드 실시간 이벤트 모아보기",
        "desc": "지금 많이 신청하는 고효율 재테크·절세·생활비 할인 캠페인을 확인해 보세요.",
        "cta": "이벤트 자세히 보기 →",
    },
    "IT·AI실무": {
        "badge": "추천 앱·서비스",
        "title": "🤖 업무 효율 높이는 인기 앱·AI 서비스 특별 혜택",
        "desc": "실무자와 직장인이 많이 쓰는 필수 앱·디지털 서비스 프로모션을 확인해 보세요.",
        "cta": "서비스 혜택 보기 →",
    },
    "뷰티·헬스": {
        "badge": "추천 뷰티·건강 혜택",
        "title": "✨ 인기 뷰티·영양제·건강관리 제휴 특가 모아보기",
        "desc": "지금 인기 있는 헬스·스킨케어 브랜드 체험 및 할인 혜택을 확인해 보세요.",
        "cta": "할인 혜택 확인하기 →",
    },
}

# 유명 블로그 스타일 자동 카테고리 규칙
CATEGORY_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("뷰티·헬스", ("올리브영", "뷰티", "화장품", "스킨케어", "메이크업", "패션", "코디", "영양제", "건기식", "다이어트", "건강", "운동", "홈트")),
    ("게임·버튜버·스트리머", ("유튜버", "스트리머", "버튜버", "버추얼", "치지직", "soop", "트위치", "홀로라이브", "니지산지", "이세돌", "스텔라이브", "게임", "롤", "발로란트", "스팀", "닌텐도", "플스", "e스포츠", "디시", "에펨코리아")),
    ("다이소·생활꿀템", ("다이소", "생활", "자취", "주방", "청소", "수납", "다이클로", "패딩", "와츠", "100엔", "꿀템", "품절")),
    ("편의점·식품신상", ("편의점", "gs25", "cu", "세븐일레븐", "이마트24", "코스트코", "간식", "케이크", "와인", "위스키", "음료", "먹거리", "신상")),
    ("취업·자격증·지원금", ("직장인", "자격증", "국비", "취업", "이직", "연말정산", "실업급여", "지원금", "소상공인", "환급", "청년", "근로", "연봉", "세금", "절세", "알바", "월세", "k패스", "청약", "부업", "창업")),
    ("IT·AI실무", ("ai", "인공지능", "제미나이", "챗gpt", "노트북", "스마트폰", "이어폰", "가전", "청소기", "키보드", "배터리", "전기차", "보안", "페이코", "생산성", "앱")),
    ("경제·핫이슈", ("비트코인", "코인", "주식", "금융", "경제", "부동산", "환율", "금리", "할인", "특가", "가성비", "공과금")),
]

# 카테고리별 기본 영어 이미지 검색어 & 맞춤형 SVG 그라데이션 팔레트
CATEGORY_VISUALS: dict[str, dict[str, str]] = {
    "다이소·생활꿀템": {
        "query": "minimalist home organization lifestyle",
        "c1": "#0ea5e9",
        "c2": "#2563eb",
        "icon": "🛍️",
    },
    "편의점·식품신상": {
        "query": "coffee dessert snack cafe table",
        "c1": "#f97316",
        "c2": "#e11d48",
        "icon": "🍱",
    },
    "취업·자격증·지원금": {
        "query": "modern office desk laptop finance notebook",
        "c1": "#10b981",
        "c2": "#0f766e",
        "icon": "💼",
    },
    "뷰티·헬스": {
        "query": "skincare cosmetics minimal wellness",
        "c1": "#ec4899",
        "c2": "#8b5cf6",
        "icon": "✨",
    },
    "IT·AI실무": {
        "query": "laptop workspace technology productivity",
        "c1": "#6366f1",
        "c2": "#1d4ed8",
        "icon": "🤖",
    },
    "경제·핫이슈": {
        "query": "finance chart business newspaper desk",
        "c1": "#f59e0b",
        "c2": "#b45309",
        "icon": "📈",
    },
    "게임·버튜버·스트리머": {
        "query": "gaming setup neon streaming desk microphone",
        "c1": "#7c3aed",
        "c2": "#db2777",
        "icon": "🎮",
    },
    "실시간·이슈": {
        "query": "breaking news modern city lifestyle",
        "c1": "#334155",
        "c2": "#0f172a",
        "icon": "🔥",
    },
}


CATEGORY_AFFILIATE_COPY: dict[str, tuple[str, str]] = {
    "다이소·생활꿀템": (
        "🛍️ 자취·생활 가성비 꿀템 & 인기 생활용품 특가 모음",
        "생활용품 대란템과 함께 많이 찾는 인기 가성비 제품을 한눈에 확인해 보세요.",
    ),
    "편의점·식품신상": (
        "🍱 인기 간식·음료 & 로켓프레시 먹거리 특가",
        "품절 대란 간식과 가성비 먹거리 오늘의 할인 가격을 바로 확인해 보세요.",
    ),
    "취업·자격증·지원금": (
        "📚 자격증·업무 효율 높이는 베스트 도서 & 데스크템 특가",
        "수험서·노트북 거치대·사무용품 등 직장인·수험생 필수 인기템을 모아봤습니다.",
    ),
    "뷰티·헬스": (
        "✨ 인기 스킨케어·영양제 오늘의 최저가 특가",
        "요즘 가장 잘 나가는 뷰티·건강관리 베스트셀러 할인 혜택을 확인해 보세요.",
    ),
    "IT·AI실무": (
        "💻 업무 속도 올리는 가성비 IT 기기·주변기기 특가",
        "노트북·키보드·보조배터리·가전 인기 랭킹과 오늘의 타임특가를 확인하세요.",
    ),
    "경제·핫이슈": (
        "🔥 오늘의 쿠팡 실시간 베스트 & 골드박스 타임특가",
        "지금 가장 많은 사람들이 찾는 인기 할인 상품과 실시간 특가를 한눈에 보세요.",
    ),
    "게임·버튜버·스트리머": (
        "🎮 게이밍 기어·방송 장비 & 인기 굿즈 특가 모음",
        "게이밍 키보드·마우스·헤드셋·마이크 등 인기 장비와 굿즈 할인 혜택을 확인해 보세요.",
    ),
    "실시간·이슈": (
        "⚡ 오늘 놓치면 아쉬운 쿠팡 실시간 인기 특가 모음",
        "오늘의 베스트셀러와 반짝 타임세일 품목을 빠르게 확인해 보세요.",
    ),
}


def classify_category(title: str, meta_description: str, tags: list[str]) -> str:
    blob = f"{title} {meta_description} {' '.join(tags)}".lower()
    for category_name, keywords in CATEGORY_RULES:
        if any(kw in blob for kw in keywords):
            return category_name
    return "실시간·이슈"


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
    tldr: list[str]
    body_html: str
    checklist: list[str]
    telegram_summary: str
    source_title: str
    source_link: str
    created_at: str
    image_query: str = ""
    image_url: str = ""
    image_alt: str = ""
    image_credit: str = ""
    self_check: list[str] | None = None


# =============================================================================
# 2. SQLite 중복 발행 방지 저장소 (기존 DB 자동 마이그레이션 지원)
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
                    created_at TEXT NOT NULL,
                    image_url TEXT NOT NULL DEFAULT '',
                    image_alt TEXT NOT NULL DEFAULT '',
                    image_credit TEXT NOT NULL DEFAULT '',
                    read_minutes INTEGER NOT NULL DEFAULT 3
                )
                """
            )
            existing_cols = {
                row[1] for row in conn.execute("PRAGMA table_info(published_posts)").fetchall()
            }
            for col_name, col_def in [
                ("image_url", "TEXT NOT NULL DEFAULT ''"),
                ("image_alt", "TEXT NOT NULL DEFAULT ''"),
                ("image_credit", "TEXT NOT NULL DEFAULT ''"),
                ("read_minutes", "INTEGER NOT NULL DEFAULT 3"),
            ]:
                if col_name not in existing_cols:
                    conn.execute(f"ALTER TABLE published_posts ADD COLUMN {col_name} {col_def}")
            conn.commit()

    def is_published(self, source_link: str) -> bool:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT 1 FROM published_posts WHERE source_link = ?",
                (source_link,),
            ).fetchone()
            return row is not None

    def save_post(self, post: GeneratedPost, read_minutes: int = 3) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO published_posts
                (source_link, slug, title, meta_description, tags_json, created_at,
                 image_url, image_alt, image_credit, read_minutes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    post.source_link,
                    post.slug,
                    post.title,
                    post.meta_description,
                    json.dumps(post.tags, ensure_ascii=False),
                    post.created_at,
                    post.image_url,
                    post.image_alt,
                    post.image_credit,
                    read_minutes,
                ),
            )
            conn.commit()

    def list_recent_posts(self, limit: int = 1000) -> list[dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT slug, title, meta_description, tags_json, created_at,
                       image_url, image_alt, image_credit, read_minutes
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
                        "image_url": r["image_url"] or "",
                        "image_alt": r["image_alt"] or r["title"],
                        "image_credit": r["image_credit"] or "",
                        "read_minutes": r["read_minutes"] or 3,
                    }
                )
            return result


# =============================================================================
# 3. 멀티 RSS 라운드 로빈 수집기 (429 방지 1.5초 딜레이 + 피드당 8건 수집)
# =============================================================================
def strip_html_tags(raw: str) -> str:
    clean = re.sub(r"<[^>]+>", " ", raw or "")
    clean = html.unescape(clean)
    return re.sub(r"\s+", " ", clean).strip()


def fetch_rss_items(feed_urls: list[str], max_per_feed: int = 8) -> list[NewsItem]:
    per_feed_lists: list[list[NewsItem]] = []
    for idx, url in enumerate(feed_urls):
        if idx > 0:
            time.sleep(1.5)
        feed_items: list[NewsItem] = []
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
                    feed_items.append(
                        NewsItem(
                            title=title,
                            link=link,
                            published=pub_date,
                            summary=desc[:500],
                        )
                    )
        except Exception as exc:
            print(f"[경고] RSS 수집 실패 ({url[:60]}...): {exc}", file=sys.stderr)
        if feed_items:
            per_feed_lists.append(feed_items)

    interleaved: list[NewsItem] = []
    seen_links: set[str] = set()
    max_len = max((len(lst) for lst in per_feed_lists), default=0)
    for i in range(max_len):
        for lst in per_feed_lists:
            if i < len(lst) and lst[i].link not in seen_links:
                seen_links.add(lst[i].link)
                interleaved.append(lst[i])
    return interleaved


def get_demo_items() -> list[NewsItem]:
    today = dt.datetime.now().strftime("%Y-%m-%d")
    return [
        NewsItem(
            title=f"직장인·프리랜서 연말정산 환급액 늘리는 필수 공제 체크리스트 ({today})",
            link=f"https://example.com/demo/tax-guide-{today}",
            published=today,
            summary=(
                "비전문직·전문직·프리랜서 모두 놓치기 쉬운 월세 세액공제, "
                "중소기업 취업자 소득세 감면, 신용카드·체크카드 황금 비율 정리."
            ),
        ),
        NewsItem(
            title=f"다이소 5천원 패딩 조끼 품절 대란! 재고 조회와 대체 가성비템 ({today})",
            link=f"https://example.com/demo/daiso-vest-{today}",
            published=today,
            summary=(
                "초저가 겨울 방한템 품절 대란 속 매장별 재고 확인 방법과 "
                "비슷한 가격대의 실속 대체 제품을 비교 정리했습니다."
            ),
        ),
        NewsItem(
            title=f"국비지원 무료 자격증 추천 TOP 5: 비전공자도 바로 취업·부업 활용 ({today})",
            link=f"https://example.com/demo/cert-guide-{today}",
            published=today,
            summary=(
                "국민내일배움카드를 활용해 수강료 부담 없이 딸 수 있는 "
                "실무형 자격증과 신청 절차를 한눈에 정리했습니다."
            ),
        ),
    ]


# =============================================================================
# 4. 저작권 안전 자동 이미지 수집기 + 맞춤형 매거진 SVG 썸네일 생성기
# =============================================================================
def generate_svg_thumbnail(
    images_dir: Path,
    slug: str,
    title: str,
    category: str,
    tags: list[str],
    site_name: str,
) -> str:
    """외부 이미지 로딩 실패 시에도 100% 선명하게 보이는 맞춤형 SVG 대표 이미지 생성"""
    images_dir.mkdir(parents=True, exist_ok=True)
    visual = CATEGORY_VISUALS.get(category, CATEGORY_VISUALS["실시간·이슈"])
    c1 = visual["c1"]
    c2 = visual["c2"]
    icon = visual["icon"]

    wrapped_lines = textwrap.wrap(title.strip(), width=21)[:3]
    if not wrapped_lines:
        wrapped_lines = [site_name]
    if len(title.strip()) > 63 and wrapped_lines:
        wrapped_lines[-1] = wrapped_lines[-1][:19] + "…"

    title_tspans = []
    start_y = 245 if len(wrapped_lines) <= 2 else 218
    for idx, line in enumerate(wrapped_lines):
        y = start_y + idx * 62
        title_tspans.append(
            f'<text x="72" y="{y}" fill="#ffffff" font-size="44" font-weight="800" '
            f'font-family="Apple SD Gothic Neo, Noto Sans KR, sans-serif">{html.escape(line)}</text>'
        )

    tag_text = "  ".join(f"#{t}" for t in tags[:3] if t.strip())
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{c1}"/>
      <stop offset="100%" stop-color="{c2}"/>
    </linearGradient>
  </defs>
  <rect width="1200" height="630" rx="28" fill="url(#bg)"/>
  <circle cx="1070" cy="110" r="210" fill="#ffffff" fill-opacity="0.08"/>
  <circle cx="980" cy="540" r="160" fill="#ffffff" fill-opacity="0.06"/>
  <rect x="72" y="76" width="280" height="52" rx="26" fill="#ffffff" fill-opacity="0.18"/>
  <text x="100" y="111" fill="#ffffff" font-size="24" font-weight="700"
        font-family="Apple SD Gothic Neo, Noto Sans KR, sans-serif">{html.escape(icon + " " + category)}</text>
  {"".join(title_tspans)}
  <text x="72" y="485" fill="#e2e8f0" font-size="24" font-weight="500"
        font-family="Apple SD Gothic Neo, Noto Sans KR, sans-serif">{html.escape(tag_text)}</text>
  <line x1="72" y1="528" x2="1128" y2="528" stroke="#ffffff" stroke-opacity="0.22" stroke-width="2"/>
  <text x="72" y="572" fill="#f8fafc" font-size="22" font-weight="600"
        font-family="Apple SD Gothic Neo, Noto Sans KR, sans-serif">{html.escape(site_name)}</text>
</svg>
"""
    svg_path = images_dir / f"{slug}.svg"
    svg_path.write_text(svg, encoding="utf-8")
    return f"images/{slug}.svg"


def _fetch_pexels_image(query: str, api_key: str) -> tuple[str, str]:
    endpoint = (
        "https://api.pexels.com/v1/search?"
        + urllib.parse.urlencode({"query": query, "per_page": 5, "orientation": "landscape"})
    )
    req = urllib.request.Request(
        endpoint,
        headers={"Authorization": api_key, "User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(req, timeout=12) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    photos = data.get("photos") or []
    for photo in photos:
        src = (photo.get("src") or {}).get("large") or (photo.get("src") or {}).get("medium")
        if src:
            photographer = photo.get("photographer") or "Pexels"
            return src, f"Photo by {photographer} on Pexels (무료 라이선스)"
    return "", ""


def _fetch_pixabay_image(query: str, api_key: str) -> tuple[str, str]:
    endpoint = (
        "https://pixabay.com/api/?"
        + urllib.parse.urlencode(
            {
                "key": api_key,
                "q": query,
                "image_type": "photo",
                "orientation": "horizontal",
                "safesearch": "true",
                "per_page": 5,
            }
        )
    )
    req = urllib.request.Request(endpoint, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=12) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    hits = data.get("hits") or []
    for hit in hits:
        src = hit.get("webformatURL") or hit.get("largeImageURL")
        if src:
            user = hit.get("user") or "Pixabay"
            return src, f"Image by {user} via Pixabay (무료 라이선스)"
    return "", ""


def _fetch_openverse_cc0_image(query: str) -> tuple[str, str]:
    """API 키 없이 CC0 / Public Domain 무료 실사 사진 검색"""
    endpoint = (
        "https://api.openverse.org/v1/images/?"
        + urllib.parse.urlencode(
            {
                "q": query,
                "license": "cc0,pdm",
                "aspect_ratio": "wide",
                "page_size": 5,
            }
        )
    )
    req = urllib.request.Request(endpoint, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=12) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    results = data.get("results") or []
    for item in results:
        img_url = item.get("url") or item.get("thumbnail") or ""
        if img_url.startswith("https://") and not img_url.lower().endswith(".svg"):
            creator = item.get("creator") or "Openverse"
            lic = (item.get("license") or "CC0").upper()
            return img_url, f"Photo by {creator} ({lic} / Openverse)"
    return "", ""


def collect_post_image(
    post: GeneratedPost,
    images_dir: Path,
    site_name: str,
    pexels_key: str = "",
    pixabay_key: str = "",
    allow_remote: bool = True,
) -> tuple[str, str, str]:
    category = classify_category(post.title, post.meta_description, post.tags)
    local_svg_rel = generate_svg_thumbnail(
        images_dir=images_dir,
        slug=post.slug,
        title=post.title,
        category=category,
        tags=post.tags,
        site_name=site_name,
    )

    visual = CATEGORY_VISUALS.get(category, CATEGORY_VISUALS["실시간·이슈"])
    raw_query = (post.image_query or "").strip()
    ascii_query = re.sub(r"[^a-zA-Z0-9\s]+", " ", raw_query).strip()
    search_query = ascii_query if len(ascii_query) >= 3 else visual["query"]

    if allow_remote:
        if pexels_key:
            try:
                url, credit = _fetch_pexels_image(search_query, pexels_key)
                if url:
                    print(f"[이미지 수집] Pexels 실사 적용 ({search_query})")
                    return url, post.title, credit
            except Exception as exc:
                print(f"[안내] Pexels 이미지 조회 건너뜀: {exc}", file=sys.stderr)

        if pixabay_key:
            try:
                url, credit = _fetch_pixabay_image(search_query, pixabay_key)
                if url:
                    print(f"[이미지 수집] Pixabay 실사 적용 ({search_query})")
                    return url, post.title, credit
            except Exception as exc:
                print(f"[안내] Pixabay 이미지 조회 건너뜀: {exc}", file=sys.stderr)

        try:
            url, credit = _fetch_openverse_cc0_image(search_query)
            if url:
                print(f"[이미지 수집] Openverse CC0 실사 적용 ({search_query})")
                return url, post.title, credit
        except Exception as exc:
            print(f"[안내] Openverse 이미지 조회 건너뜀 (자체 SVG 사용): {exc}", file=sys.stderr)

    return local_svg_rel, post.title, f"{site_name} 자체 제작 요약 카드"


# =============================================================================
# 5. AI 심층 SEO 콘텐츠 생성기 (2,400~3,000자 이상 심층 가이드)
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
        with urllib.request.urlopen(req, timeout=60) as resp:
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
당신은 대한민국 주요 경제지·IT 매체의 수석 기자이자 해당 분야 10년 차 실무 컨설턴트입니다.
아래 최신 이슈를 바탕으로, 독자가 클릭하지 않고는 못 배기는 **기자 스타일의 강렬한 제목**과
비전문가가 읽어도 단번에 핵심 원리·수치·판단 기준을 이해할 수 있는 **전문가 수준의 심층 분석 리포트**를 작성하세요.

[제목 작성 원칙 — 기자급 고클릭 스타일]
- 단순 요약형 제목 금지! 호기심·긴급성·구체적 손익(숫자/금액/비율)·의외성을 적극 활용하세요.
- 예시 톤: "안 챙기면 수십만 원 날린다? 2026년 바뀐 ○○ 조건 충격 정리", "직원들도 몰래 쟁여둔다는 그 제품…직접 따져보니 '경악'", "지금 신청 안 하면 끝? ○○ 지원금 숨은 함정 3가지"
- 단, 본문 주제와 무관한 허위 낚시는 피하고 본문에서 반드시 그 이유를 전문적으로 풀어내세요.
- 유튜버·스트리머·버튜버·게임·커뮤니티 이슈를 다룰 때는 비속어·악성 루머·확인되지 않은 비방을 배제하고, 확인된 사실과 팬·유저 관점의 핵심 정리 위주로 작성하세요.

[본문 작성 원칙 — 전문가 심층 분석]
- 원문을 그대로 베끼지 말고, '왜 이런 현상/제도가 나왔는지(구조·배경)'부터 짚어주세요.
- 모호한 미사여구("좋습니다", "유용합니다") 대신 구체적 조건, 자격 기준, 비용·절감액, 장단점 트레이드오프를 명확히 제시하세요.
- <table> 비교표(유형별/조건별/대안별), 1~3단계 실전 적용 절차, 전문가가 경고하는 예외·함정, 고난도 FAQ 4~5개를 포함하세요.

[참고 이슈]
- 제목: {item.title}
- 요약: {item.summary}

반드시 아래 JSON 형식으로만 응답하세요 (코드블록 없이 순수 JSON):
{{
  "title": "기자처럼 시선을 확 끄는 자극적·고클릭 한국어 헤드라인 (45자 이내)",
  "meta_description": "핵심 손익과 긴급성이 드러나는 검색 결과 요약문 (120자 이내)",
  "image_query": "이 글의 주제에 잘 어울리는 무료 스톡 사진 검색용 영어 키워드 2~3단어 (예: minimalist desk laptop, shopping basket store, finance calculator notebook)",
  "tags": ["핵심태그1", "핵심태그2", "핵심태그3", "핵심태그4", "핵심태그5"],
  "tldr": ["핵심 요약 1줄 (구체적 포인트)", "핵심 요약 2줄 (손익·조건)", "핵심 요약 3줄 (행동 지침)"],
  "body_html": "<h2>소제목</h2><p>...</p><table><thead><tr><th>구분</th><th>핵심 기준 및 수치</th><th>유불리·추천 대상</th></tr></thead><tbody>...</tbody></table> 형식의 전문가급 심층 HTML (h2 소제목 5개, 비교표 1개 이상, 단계별 번호 목록, 예외·함정 분석, FAQ 4~5개 포함, 총 2600~3200자 분량)",
  "self_check": ["독자가 예/아니오로 10초 만에 진단할 수 있는 질문 1 (예: 최근 6개월 내 해당 조건에 해당한 적이 있다)", "자가진단 질문 2", "자가진단 질문 3"],
  "checklist": ["독자가 바로 실행할 수 있는 실무 체크 항목 1", "체크 항목 2", "체크 항목 3", "체크 항목 4", "체크 항목 5"],
  "telegram_summary": "텔레그램 채널용 3줄 핵심 브리핑 (기자 스타일 헤드라인 + 핵심 요약)"
}}
""".strip()

    models_to_try = [preferred_model] + [
        m for m in DEFAULT_GEMINI_MODELS if m != preferred_model
    ]

    last_error: Exception | None = None
    raw_text = ""
    used_model = preferred_model
    for model_name in models_to_try:
        for attempt in range(3):
            try:
                raw_text = _call_gemini_model(prompt, api_key, model_name)
                used_model = model_name
                break
            except Exception as exc:
                last_error = exc
                err_str = str(exc)
                if "HTTP 404" in err_str:
                    break
                if ("HTTP 503" in err_str or "HTTP 429" in err_str) and attempt < 2:
                    wait_sec = 3 * (attempt + 1)
                    print(f"[안내] {model_name} 일시 혼잡({attempt + 1}/3), {wait_sec}초 후 재시도...", file=sys.stderr)
                    time.sleep(wait_sec)
                    continue
                break
        if raw_text:
            break

    if not raw_text:
        raise RuntimeError(str(last_error or "Gemini 응답을 받지 못했습니다."))

    raw_text = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text, flags=re.DOTALL)
    parsed = json.loads(raw_text)
    print(f"[AI 심층 작성 성공] 모델: {used_model}")

    now_iso = dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds")
    return GeneratedPost(
        slug=make_slug(parsed.get("title", item.title)),
        title=parsed["title"],
        meta_description=parsed.get("meta_description", item.summary[:120]),
        tags=parsed.get("tags", ["트렌드", "생활꿀팁"])[:5],
        tldr=parsed.get("tldr", [])[:3],
        body_html=parsed["body_html"],
        checklist=parsed.get("checklist", [])[:5],
        telegram_summary=parsed.get("telegram_summary", parsed["title"]),
        source_title=item.title,
        source_link=item.link,
        created_at=now_iso,
        image_query=parsed.get("image_query", ""),
        self_check=parsed.get("self_check", [])[:3],
    )


def generate_fallback_post(item: NewsItem) -> GeneratedPost:
    now_iso = dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds")
    safe_title = html.escape(item.title)
    safe_summary = html.escape(item.summary or "최신 트렌드 핵심 내용을 정리했습니다.")

    body_html = f"""
    <h2>1. 왜 지금 주목해야 할까?</h2>
    <p>최근 <strong>{safe_title}</strong> 이슈가 빠르게 확산되면서 실생활과 업무에 바로 적용할 수 있는 실속 정보를 찾는 분이 늘고 있습니다. {safe_summary}</p>
    <h2>2. 한눈에 보는 핵심 비교표</h2>
    <table>
      <thead><tr><th>구분</th><th>핵심 포인트</th><th>추천 대상</th></tr></thead>
      <tbody>
        <tr><td>초보자·입문</td><td>비용 부담 없는 무료·저가 옵션부터 시작</td><td>처음 접하는 일반인·비전문직</td></tr>
        <tr><td>실속형·효율</td><td>할인·지원 혜택과 대체 옵션을 함께 비교</td><td>직장인·자영업자·알뜰 소비자</td></tr>
      </tbody>
    </table>
    <h2>3. 단계별 바로 따라 하기</h2>
    <ol>
      <li>공식 안내 페이지나 최신 공고를 기준으로 마감 기한과 신청 조건을 먼저 확인하세요.</li>
      <li>비슷한 대안 상품·제도가 있다면 가격과 유지 조건을 최소 2곳 이상 비교하는 것이 안전합니다.</li>
      <li>자주 확인해야 하는 정보는 상단 찜하기 버튼으로 저장해 두면 다음 방문 때 바로 열어볼 수 있습니다.</li>
    </ol>
    <h2>4. 놓치기 쉬운 주의사항</h2>
    <p>신청 기간이 임박하면 접속 지연이나 조기 품절이 발생하는 경우가 많으므로, 여유 있게 사전 확인을 마치는 편이 좋습니다.</p>
    <h2>5. 자주 묻는 질문 (FAQ)</h2>
    <p><strong>Q. 비전문가도 바로 따라 할 수 있나요?</strong><br>네, 아래 체크리스트 순서대로 하나씩 확인하시면 복잡한 절차 없이 쉽게 적용할 수 있습니다.</p>
    """.strip()

    return GeneratedPost(
        slug=make_slug(item.title),
        title=f"[실전 정리] {item.title}",
        meta_description=(item.summary or item.title)[:120],
        tags=["생활꿀팁", "가성비", "실전정리"],
        tldr=[
            safe_summary[:90],
            "초보자·직장인 모두 바로 적용할 수 있는 핵심 비교표와 단계별 가이드 정리",
            "구매·신청 전 꼭 확인해야 할 주의사항과 FAQ 포함",
        ],
        body_html=body_html,
        checklist=[
            "본인에게 해당하는 조건·기한 먼저 확인하기",
            "공식 채널 또는 최저가 판매처 2곳 이상 비교하기",
            "추가 할인·지원 혜택 중복 적용 여부 체크하기",
        ],
        telegram_summary=f"📌 {item.title}\n- {item.summary[:120]}",
        source_title=item.title,
        source_link=item.link,
        created_at=now_iso,
        image_query="",
        self_check=[
            "현재 생활비·업무 비용을 조금이라도 더 줄이고 싶다",
            "공식 조건이나 마감 기한을 아직 정확히 확인하지 못했다",
            "비슷한 대안·혜택을 비교해 가장 유리한 선택을 하고 싶다",
        ],
    )


# =============================================================================
# 6. 수익화 블록 + SEO JSON-LD + 10개 단위 페이지네이션 + 편의 UX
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


def build_coupang_dynamic_banner(
    banner_html: str,
    fallback_link: str = "",
) -> str:
    if not banner_html:
        return ""
    fallback_js = json.dumps(fallback_link.strip(), ensure_ascii=False)
    return f"""
    <section class="dynamic-banner-box" id="coupangDynamicBox">
      <div class="affiliate-badge">실시간 추천 상품</div>
      <div class="dynamic-banner-stage" id="coupangBannerStage">
        <div class="dynamic-banner-inner" id="coupangBannerInner">{banner_html}</div>
      </div>
      <p class="ftc-note">{html.escape(FTC_DISCLOSURE_KO)}</p>
    </section>
    <script>
    (function(){{
      var box = document.getElementById('coupangDynamicBox');
      var stage = document.getElementById('coupangBannerStage');
      var inner = document.getElementById('coupangBannerInner');
      var fallbackUrl = {fallback_js};
      if (!box || !stage || !inner) return;
      function showFallback(){{
        if (fallbackUrl) {{
          stage.style.height = 'auto';
          stage.style.background = 'transparent';
          stage.innerHTML = '<div class="dynamic-banner-fallback">'
            + '<p style="margin:0 0 10px;font-size:.92rem;font-weight:700;color:var(--text);">🔥 지금 쿠팡에서 인기 많은 실시간 특가 · 로켓배송 상품 모아보기</p>'
            + '<a class="affiliate-btn" href="' + fallbackUrl.replace(/"/g, '&quot;') + '" target="_blank" rel="noopener noreferrer sponsored">쿠팡 실시간 특가 확인하기 →</a>'
            + '</div>';
        }} else {{
          box.style.display = 'none';
        }}
      }}
      function fitBanner(){{
        var ifr = inner.querySelector('iframe');
        if (!ifr) return false;
        var sw = stage.clientWidth || box.clientWidth || 320;
        var rawW = String(ifr.getAttribute('width') || ifr.style.width || '').trim();
        var rawH = String(ifr.getAttribute('height') || ifr.style.height || '').trim();
        if (rawW.indexOf('%') !== -1) {{
          inner.style.width = '100%';
          inner.style.margin = '0 auto';
          inner.style.transform = 'none';
          stage.style.height = 'auto';
          return true;
        }}
        var iw = /^\d+(px)?$/i.test(rawW) ? parseInt(rawW, 10) : (ifr.offsetWidth > 150 ? ifr.offsetWidth : 680);
        var ih = /^\d+(px)?$/i.test(rawH) ? parseInt(rawH, 10) : (ifr.offsetHeight > 40 ? ifr.offsetHeight : 140);
        if (sw < iw) {{
          var scale = sw / iw;
          inner.style.width = iw + 'px';
          inner.style.margin = '0';
          inner.style.transform = 'scale(' + scale.toFixed(4) + ')';
          inner.style.transformOrigin = 'top left';
          stage.style.height = Math.ceil(ih * scale) + 'px';
        }} else {{
          inner.style.width = iw + 'px';
          inner.style.margin = '0 auto';
          inner.style.transform = 'none';
          stage.style.height = 'auto';
        }}
        return true;
      }}
      if (typeof MutationObserver !== 'undefined') {{
        var obs = new MutationObserver(function(){{ fitBanner(); }});
        obs.observe(inner, {{ childList: true, subtree: true }});
      }}
      var tries = 0;
      var timer = setInterval(function(){{
        tries++;
        if (fitBanner()) {{
          clearInterval(timer);
        }} else if (tries > 30) {{
          clearInterval(timer);
          showFallback();
        }}
      }}, 250);
      window.addEventListener('resize', fitBanner);
    }})();
    </script>
    """.strip()


def parse_category_affiliates_json(raw_json: str) -> dict[str, dict[str, str]]:
    if not raw_json:
        return {}
    try:
        parsed = json.loads(raw_json)
    except Exception as exc:
        print(f"[경고] CATEGORY_AFFILIATES_JSON 파싱 실패: {exc}", file=sys.stderr)
        return {}
    if not isinstance(parsed, dict):
        return {}
    result: dict[str, dict[str, str]] = {}
    for k, v in parsed.items():
        if isinstance(k, str) and isinstance(v, dict) and str(v.get("link", "")).strip():
            result[k.strip()] = {str(sk): str(sv).strip() for sk, sv in v.items() if sv is not None}
    return result


def get_category_affiliate_copy(category: str, custom_title: str) -> tuple[str, str]:
    default_title, default_desc = CATEGORY_AFFILIATE_COPY.get(
        category, CATEGORY_AFFILIATE_COPY["실시간·이슈"]
    )
    if custom_title and custom_title != "오늘의 쿠팡 타임특가·골드박스 보러가기":
        return custom_title, default_desc
    return default_title, default_desc


def resolve_affiliate_for_category(
    category: str,
    default_link: str,
    default_title: str,
    category_affiliates: dict[str, dict[str, str]] | None = None,
    tenping_link: str = "",
    adpick_link: str = "",
    linkprice_link: str = "",
    images_dir: Path | None = None,
) -> dict[str, str]:
    """카테고리별로 쿠팡/텐핑/애드픽/링크프라이스 등 최적의 제휴 링크와 문구를 선택합니다."""
    default_copy_title, default_copy_desc = get_category_affiliate_copy(category, default_title)

    # 1순위: CATEGORY_AFFILIATES_JSON에 해당 카테고리가 직접 지정된 경우
    if category_affiliates and category in category_affiliates:
        cfg = category_affiliates[category]
        platform = cfg.get("platform", "제휴 파트너").strip() or "제휴 파트너"
        preset = CATEGORY_PLATFORM_PRESETS.get(category, {})
        is_coupang = "쿠팡" in platform or "coupang.com" in cfg.get("link", "")
        return {
            "platform": platform,
            "link": cfg["link"],
            "title": cfg.get("title") or preset.get("title") or default_copy_title,
            "desc": cfg.get("desc") or preset.get("desc") or default_copy_desc,
            "cta": cfg.get("cta") or preset.get("cta") or ("최저가 및 상세 후기 확인하기 →" if is_coupang else "혜택 자세히 확인하기 →"),
            "badge": cfg.get("badge") or (f"{platform} 추천" if not is_coupang else "맞춤 추천 특가"),
            "image": cfg.get("image", "") or resolve_local_partner_image(platform, images_dir),
            "disclosure": FTC_DISCLOSURE_KO if is_coupang else FTC_DISCLOSURE_GENERAL_KO,
        }

    # 2순위: 환경변수 TENPING_LINK / ADPICK_LINK 카테고리 자동 매칭
    if tenping_link and category in ("취업·자격증·지원금", "경제·핫이슈"):
        preset = CATEGORY_PLATFORM_PRESETS.get(category, {})
        return {
            "platform": "텐핑",
            "link": tenping_link,
            "title": preset.get("title") or default_copy_title,
            "desc": preset.get("desc") or default_copy_desc,
            "cta": preset.get("cta") or "혜택 조건 바로 확인하기 →",
            "badge": preset.get("badge") or "맞춤 제휴 혜택",
            "disclosure": FTC_DISCLOSURE_GENERAL_KO,
        }

    if adpick_link and category in ("IT·AI실무", "뷰티·헬스"):
        preset = CATEGORY_PLATFORM_PRESETS.get(category, {})
        return {
            "platform": "애드픽",
            "link": adpick_link,
            "title": preset.get("title") or default_copy_title,
            "desc": preset.get("desc") or default_copy_desc,
            "cta": preset.get("cta") or "프로모션 확인하기 →",
            "badge": preset.get("badge") or "파트너 추천 혜택",
            "disclosure": FTC_DISCLOSURE_GENERAL_KO,
        }

    # 3순위: 기본 AFFILIATE_LINK (쿠팡 등) → 없으면 LINKPRICE_LINK 폴백
    chosen_link = default_link or linkprice_link
    if not chosen_link:
        return {
            "platform": "",
            "link": "",
            "title": "",
            "desc": "",
            "cta": "",
            "badge": "",
            "disclosure": FTC_DISCLOSURE_KO,
        }

    is_coupang = bool(default_link) and ("coupang.com" in chosen_link or not linkprice_link)
    platform_name = "쿠팡" if is_coupang else "링크프라이스"
    return {
        "platform": platform_name,
        "link": chosen_link,
        "title": default_copy_title,
        "desc": default_copy_desc,
        "cta": "최저가 및 상세 후기 확인하기 →" if is_coupang else "제휴몰 특가 보러가기 →",
        "badge": "맞춤 추천 특가" if is_coupang else "제휴몰 추천 특가",
        "disclosure": FTC_DISCLOSURE_KO if is_coupang else FTC_DISCLOSURE_GENERAL_KO,
    }


def resolve_local_partner_image(platform: str, images_dir: Path | None) -> str:
    if not images_dir:
        return ""
    if "텐핑" in platform:
        for name in ("ad_tenping.jpg", "ad_tenping.png", "ad_tenping.webp"):
            if (images_dir / name).exists():
                return f"../images/{name}"
    if "애드픽" in platform:
        for name in ("ad_adpick.jpg", "ad_adpick.png", "ad_adpick.webp"):
            if (images_dir / name).exists():
                return f"../images/{name}"
    return ""


def build_partner_visual_banner(
    platform: str,
    title: str = "",
    image_url: str = "",
    compact: bool = False,
) -> str:
    """텐핑·애드픽·쿠팡 광고 카드 상단에 들어가는 반응형 광고 배너 이미지를 생성합니다."""
    if image_url:
        cls = "partner-banner-img compact" if compact else "partner-banner-img"
        return (
            f'<img class="{cls}" src="{html.escape(image_url, quote=True)}" '
            f'alt="{html.escape(platform)} 광고 배너" loading="lazy">'
        )

    if "텐핑" in platform:
        c1, c2 = "#2563eb", "#4f46e5"
        icon, tag, sub = "📱", "TENPING PARTNER", "스마트 디바이스 · 실속 제휴 혜택"
    elif "애드픽" in platform:
        c1, c2 = "#ec4899", "#8b5cf6"
        icon, tag, sub = "🛍️", "ADPICK SPECIAL", "인기 브랜드 · 트렌드 특가 모음"
    elif "링크프라이스" in platform:
        c1, c2 = "#059669", "#0d9488"
        icon, tag, sub = "🏷️", "LINKPRICE MALL", "공식 제휴몰 · 할인 프로모션"
    else:
        c1, c2 = "#f97316", "#e11d48"
        icon, tag, sub = "⚡", "COUPANG PARTNERS", "오늘의 실시간 타임특가 · 골드박스"

    if compact and title:
        short_sub = re.sub(r"[\U00010000-\U0010ffff]", "", title).strip()[:24]
        if short_sub:
            sub = short_sub

    cls = "partner-visual-banner compact" if compact else "partner-visual-banner"
    return (
        f'<div class="{cls}" style="background:linear-gradient(135deg,{c1},{c2});" aria-hidden="true">'
        f'  <div class="pv-left">'
        f'    <span class="pv-tag">{html.escape(tag)}</span>'
        f'    <strong class="pv-sub">{html.escape(sub)}</strong>'
        f'  </div>'
        f'  <span class="pv-icon">{icon}</span>'
        f'</div>'
    )


def build_top_affiliate_strip(
    link: str,
    category: str,
    custom_title: str = "",
    resolved_aff: dict[str, str] | None = None,
) -> str:
    aff = resolved_aff or {
        "link": link,
        "title": get_category_affiliate_copy(category, custom_title)[0],
        "disclosure": FTC_DISCLOSURE_KO,
        "platform": "쿠팡",
    }
    target_link = aff.get("link", "")
    if not target_link:
        return ""
    safe_link = html.escape(target_link, quote=True)
    headline = aff.get("title") or get_category_affiliate_copy(category, custom_title)[0]
    disclosure = aff.get("disclosure") or FTC_DISCLOSURE_KO
    btn_label = "특가 보기 →" if "쿠팡" in aff.get("platform", "쿠팡") else "혜택 보기 →"
    return f"""
    <aside class="top-aff-strip" aria-label="추천 혜택 바로가기">
      <div class="top-aff-row">
        <span class="top-aff-text">{html.escape(headline)}</span>
        <a class="top-aff-btn" href="{safe_link}" target="_blank" rel="noopener noreferrer nofollow sponsored">{btn_label}</a>
      </div>
      <div class="top-aff-ftc">※ {html.escape(disclosure)}</div>
    </aside>
    """.strip()


def build_affiliate_card(
    link: str,
    title: str,
    show_ftc: bool = True,
    category: str = "실시간·이슈",
    resolved_aff: dict[str, str] | None = None,
) -> str:
    aff = resolved_aff or {
        "link": link,
        "title": get_category_affiliate_copy(category, title)[0],
        "desc": get_category_affiliate_copy(category, title)[1],
        "cta": "최저가 및 상세 후기 확인하기 →",
        "badge": "맞춤 추천 특가",
        "disclosure": FTC_DISCLOSURE_KO,
    }
    target_link = aff.get("link", "")
    if not target_link:
        return ""
    safe_link = html.escape(target_link, quote=True)
    resolved_title = aff.get("title") or get_category_affiliate_copy(category, title)[0]
    resolved_desc = aff.get("desc") or get_category_affiliate_copy(category, title)[1]
    cta_text = aff.get("cta") or "최저가 및 상세 후기 확인하기 →"
    badge_text = aff.get("badge") or "맞춤 추천 특가"
    disclosure = aff.get("disclosure") or FTC_DISCLOSURE_KO
    ftc_html = f'<p class="ftc-note">{html.escape(disclosure)}</p>' if show_ftc else ""
    banner_visual = build_partner_visual_banner(
        platform=aff.get("platform", "쿠팡"),
        title=resolved_title,
        image_url=aff.get("image", ""),
        compact=False,
    )
    clickable_banner = (
        f'<a class="partner-banner-link" href="{safe_link}" target="_blank" '
        f'rel="noopener noreferrer nofollow sponsored">{banner_visual}</a>'
        if banner_visual
        else ""
    )
    return f"""
    <aside class="affiliate-card">
      {clickable_banner}
      <div class="affiliate-badge">{html.escape(badge_text)}</div>
      <h3>{html.escape(resolved_title)}</h3>
      <p>{html.escape(resolved_desc)}</p>
      <a class="cta-btn" href="{safe_link}" target="_blank" rel="noopener noreferrer nofollow sponsored">
        {html.escape(cta_text)}
      </a>
      {ftc_html}
    </aside>
    """.strip()


def build_extra_partners_box(
    primary_platform: str,
    category: str,
    default_link: str,
    default_title: str,
    category_affiliates: dict[str, dict[str, str]] | None = None,
    tenping_link: str = "",
    adpick_link: str = "",
    images_dir: Path | None = None,
) -> str:
    """현재 글의 메인 제휴 카드 외에 등록된 타 제휴 파트너(쿠팡·텐핑·애드픽)도 모든 카테고리에 함께 노출합니다."""
    candidates: list[dict[str, str]] = []
    seen_links: set[str] = set()

    def _add_candidate(platform: str, link: str, title: str, cta: str, image: str = "") -> None:
        if not link or link in seen_links:
            return
        if platform == primary_platform:
            return
        seen_links.add(link)
        candidates.append({"platform": platform, "link": link, "title": title, "cta": cta, "image": image})

    if category_affiliates:
        for cat_key, cfg in category_affiliates.items():
            plat = cfg.get("platform", "제휴 파트너").strip() or "제휴 파트너"
            preset = CATEGORY_PLATFORM_PRESETS.get(cat_key, {})
            _add_candidate(
                plat,
                cfg.get("link", ""),
                cfg.get("title") or preset.get("title") or f"{plat} 추천 혜택",
                cfg.get("cta") or preset.get("cta") or "혜택 보기 →",
                cfg.get("image", "") or resolve_local_partner_image(plat, images_dir),
            )

    if tenping_link:
        _add_candidate(
            "텐핑",
            tenping_link,
            "💼 놓치면 아쉬운 추천 제휴 혜택 바로 보기",
            "혜택 확인하기 →",
            resolve_local_partner_image("텐핑", images_dir),
        )
    if adpick_link:
        _add_candidate(
            "애드픽",
            adpick_link,
            "✨ 인기 앱·쇼핑 제휴 특가 모아보기",
            "특가 보러가기 →",
            resolve_local_partner_image("애드픽", images_dir),
        )
    if default_link:
        coupang_title, _ = get_category_affiliate_copy(category, default_title)
        _add_candidate("쿠팡", default_link, coupang_title, "최저가 확인 →")

    if not candidates:
        return ""

    cards_html = []
    for c in candidates[:3]:
        mini_visual = build_partner_visual_banner(
            platform=c["platform"],
            title=c["title"],
            image_url=c.get("image", ""),
            compact=True,
        )
        cards_html.append(
            f'<a class="partner-mini-card" href="{html.escape(c["link"], quote=True)}" '
            f'target="_blank" rel="noopener noreferrer nofollow sponsored">'
            f"{mini_visual}"
            f'<span class="partner-mini-badge">{html.escape(c["platform"])}</span>'
            f'<span class="partner-mini-title">{html.escape(c["title"])}</span>'
            f'<span class="partner-mini-cta">{html.escape(c["cta"])}</span>'
            f"</a>"
        )

    return f"""
    <aside class="extra-partners-box" aria-label="함께 확인하는 파트너 혜택">
      <div class="extra-partners-head">📌 함께 챙기면 좋은 파트너 혜택</div>
      <div class="extra-partners-grid">{"".join(cards_html)}</div>
      <p class="ftc-note">{html.escape(FTC_DISCLOSURE_KO)}</p>
    </aside>
    """.strip()


def build_live_curation_widget(curated_items: list[NewsItem]) -> str:
    if not curated_items:
        return ""
    rows = []
    for it in curated_items[:6]:
        rows.append(
            f'<li><a href="{html.escape(it.link, quote=True)}" target="_blank" rel="noopener noreferrer">'
            f'{html.escape(it.title)}</a></li>'
        )
    return f"""
    <section class="curation-box" aria-label="실시간 인기 이슈 모아보기">
      <div class="curation-head">
        <span class="live-dot"></span>
        <strong>지금 뜨는 실시간 속보 · 핫이슈</strong>
        <span class="curation-sub">원문 출처 바로가기</span>
      </div>
      <ul class="curation-list">{"".join(rows)}</ul>
    </section>
    """.strip()


def inject_toc_and_ids(body_html: str) -> tuple[str, str]:
    toc_items: list[tuple[str, str]] = []
    counter = 0

    def repl(match: re.Match[str]) -> str:
        nonlocal counter
        counter += 1
        inner = match.group(1)
        plain = strip_html_tags(inner)
        sec_id = f"sec-{counter}"
        toc_items.append((sec_id, plain))
        return f'<h2 id="{sec_id}">{inner}</h2>'

    updated = re.sub(r"<h2[^>]*>(.*?)</h2>", repl, body_html, flags=re.IGNORECASE | re.DOTALL)
    if len(toc_items) < 2:
        return updated, ""

    links = "".join(
        f'<li><a href="#{sid}">{html.escape(label)}</a></li>'
        for sid, label in toc_items
    )
    toc_html = f"""
    <nav class="toc-box" aria-label="글 목차">
      <div class="toc-title">📑 이 글의 목차 (클릭 시 바로 이동)</div>
      <ol>{links}</ol>
    </nav>
    """.strip()
    return updated, toc_html


def estimate_reading_minutes(body_html: str) -> int:
    text_len = len(strip_html_tags(body_html))
    return max(1, math.ceil(text_len / 450))


THEME_INIT_JS = """
(function() {
  try {
    var saved = localStorage.getItem('auto_blog_theme_v1');
    var preferDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
    if (saved === 'dark' || (!saved && preferDark)) {
      document.documentElement.setAttribute('data-theme', 'dark');
    }
  } catch (e) {}
})();
""".strip()

THEME_TOGGLE_JS = """
(function() {
  var btn = document.getElementById('themeToggle');
  if (btn) {
    function sync() {
      var isDark = document.documentElement.getAttribute('data-theme') === 'dark';
      btn.textContent = isDark ? '☀️ 라이트' : '🌙 다크';
      btn.setAttribute('aria-label', isDark ? '라이트 모드로 전환' : '다크 모드로 전환');
    }
    btn.addEventListener('click', function() {
      var isDark = document.documentElement.getAttribute('data-theme') === 'dark';
      if (isDark) {
        document.documentElement.removeAttribute('data-theme');
        try { localStorage.setItem('auto_blog_theme_v1', 'light'); } catch (e) {}
      } else {
        document.documentElement.setAttribute('data-theme', 'dark');
        try { localStorage.setItem('auto_blog_theme_v1', 'dark'); } catch (e) {}
      }
      sync();
    });
    sync();
  }

  var topBtn = document.getElementById('scrollTopBtn');
  if (topBtn) {
    window.addEventListener('scroll', function() {
      topBtn.classList.toggle('show', window.scrollY > 360);
    });
    topBtn.addEventListener('click', function() {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    });
  }
})();
""".strip()


BASE_CSS = """
:root {
  --bg:#f8fafc; --card:#ffffff; --card-alt:#f8fafc; --text:#0f172a; --muted:#475569;
  --accent:#2563eb; --accent-hover:#1d4ed8; --border:#e2e8f0; --input-bg:#ffffff;
  --input-border:#cbd5e1; --chip-bg:#f8fafc; --chip-text:#334155;
  --tag-bg:#eff6ff; --tag-text:#1d4ed8; --cat-bg:#e0e7ff; --cat-text:#3730a3;
  --tldr-bg:#f0f9ff; --tldr-border:#bae6fd; --tldr-title:#0369a1;
  --chk-bg:#f0fdf4; --chk-border:#bbf7d0; --chk-title:#166534;
  --tool-bg:linear-gradient(135deg,#f8fafc,#eff6ff); --tool-border:#bfdbfe;
  --aff-bg:linear-gradient(135deg,#eff6ff,#f8fafc); --aff-border:#bfdbfe;
  --header-bg:#0f172a; --table-th:#f1f5f9;
}
html[data-theme="dark"] {
  --bg:#0b1120; --card:#111827; --card-alt:#1e293b; --text:#f1f5f9; --muted:#94a3b8;
  --accent:#3b82f6; --accent-hover:#60a5fa; --border:#1f2937; --input-bg:#0f172a;
  --input-border:#334155; --chip-bg:#1e293b; --chip-text:#cbd5e1;
  --tag-bg:#1e3a8a; --tag-text:#bfdbfe; --cat-bg:#312e81; --cat-text:#c7d2fe;
  --tldr-bg:#0c2239; --tldr-border:#1d4ed8; --tldr-title:#7dd3fc;
  --chk-bg:#052e16; --chk-border:#166534; --chk-title:#86efac;
  --tool-bg:linear-gradient(135deg,#111827,#172554); --tool-border:#1e40af;
  --aff-bg:linear-gradient(135deg,#172554,#111827); --aff-border:#1d4ed8;
  --header-bg:#020617; --table-th:#1e293b;
}
* { box-sizing:border-box; }
html { scroll-behavior:smooth; }
body { margin:0; font-family:-apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Noto Sans KR",sans-serif; background:var(--bg); color:var(--text); line-height:1.8; transition:background .2s,color .2s; }
.progress-bar { position:fixed; top:0; left:0; width:0%; height:4px; background:linear-gradient(90deg,#2563eb,#06b6d4); z-index:999; transition:width .1s linear; }
header { background:var(--header-bg); color:#fff; padding:20px 16px 0; border-bottom:1px solid rgba(255,255,255,.08); }
.wrap { max-width:860px; margin:0 auto; padding:0 16px; }
header .header-row { display:flex; align-items:center; justify-content:space-between; gap:10px; flex-wrap:wrap; padding-bottom:16px; }
header .header-actions { display:flex; align-items:center; gap:8px; }
header a { color:#fff; text-decoration:none; font-weight:700; font-size:1.22rem; }
header .home-pill, .theme-btn { font-size:.84rem; font-weight:600; background:rgba(255,255,255,.14); color:#fff; border:1px solid rgba(255,255,255,.18); padding:6px 12px; border-radius:999px; cursor:pointer; transition:.15s; }
header .home-pill:hover, .theme-btn:hover { background:rgba(255,255,255,.24); }
.cat-nav { display:flex; gap:6px; overflow-x:auto; padding-bottom:12px; scrollbar-width:none; }
.cat-nav::-webkit-scrollbar { display:none; }
.cat-tab { border:none; background:rgba(255,255,255,.1); color:#e2e8f0; padding:7px 14px; border-radius:999px; font-size:.86rem; cursor:pointer; white-space:nowrap; transition:.15s; }
.cat-tab:hover { background:rgba(255,255,255,.2); color:#fff; }
.cat-tab.active { background:var(--accent); color:#fff; font-weight:700; }
.cat-count { opacity:.82; font-size:.78rem; margin-left:4px; }
main { padding:24px 0 64px; }
article, .post-card, .search-panel, .related-box, .curation-box, .tools-box, .recent-box, .featured-box { background:var(--card); border:1px solid var(--border); border-radius:14px; padding:22px; margin-bottom:18px; box-shadow:0 2px 8px rgba(15,23,42,.05); }
.post-card { transition:transform .16s ease, box-shadow .16s ease, border-color .16s ease; }
.post-card:hover { transform:translateY(-2px); box-shadow:0 8px 20px rgba(15,23,42,.08); border-color:var(--accent); }
.post-card-grid { display:grid; grid-template-columns:215px 1fr; gap:18px; align-items:start; }
.card-thumb-link { display:block; border-radius:10px; overflow:hidden; border:1px solid var(--border); background:var(--card-alt); aspect-ratio:16/10; }
.card-thumb { width:100%; height:100%; object-fit:cover; display:block; transition:transform .25s ease; }
.card-thumb-link:hover .card-thumb { transform:scale(1.03); }
@media (max-width: 640px) { .post-card-grid { grid-template-columns:1fr; gap:12px; } }
.post-hero { margin:16px 0 18px; border-radius:12px; overflow:hidden; border:1px solid var(--border); background:var(--card-alt); }
.post-hero img { width:100%; max-height:420px; object-fit:cover; display:block; }
.post-hero figcaption { padding:8px 12px; font-size:.78rem; color:var(--muted); background:var(--card-alt); border-top:1px solid var(--border); }
.featured-box { padding:16px 20px; background:var(--tool-bg); border-color:var(--tool-border); }
.featured-title { font-size:.92rem; font-weight:700; margin-bottom:10px; display:flex; align-items:center; gap:6px; }
.featured-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); gap:10px; }
.featured-item { display:block; background:var(--card); border:1px solid var(--border); border-radius:10px; padding:11px 13px; text-decoration:none; color:var(--text); transition:.15s; }
.featured-item:hover { border-color:var(--accent); color:var(--accent); }
.featured-item small { display:block; font-size:.74rem; color:var(--accent); font-weight:700; margin-bottom:4px; }
.featured-item span { font-size:.88rem; font-weight:600; line-height:1.4; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }
.search-panel { padding:16px 20px; }
.search-row { display:flex; gap:8px; align-items:center; }
.search-input { flex:1; padding:11px 14px; font-size:.98rem; border:1.5px solid var(--input-border); border-radius:10px; outline:none; background:var(--input-bg); color:var(--text); }
.search-input:focus { border-color:var(--accent); box-shadow:0 0 0 3px rgba(59,130,246,.2); }
.clear-btn { padding:10px 14px; border:1px solid var(--input-border); background:var(--chip-bg); color:var(--chip-text); border-radius:10px; font-size:.88rem; cursor:pointer; display:none; }
.clear-btn.show { display:inline-block; }
.filter-chips { display:flex; gap:8px; flex-wrap:wrap; margin-top:12px; }
.chip { border:1px solid var(--input-border); background:var(--chip-bg); color:var(--chip-text); font-size:.8rem; padding:4px 11px; border-radius:999px; cursor:pointer; transition:.15s; }
.chip:hover { border-color:var(--accent); color:var(--accent); }
.chip.active { background:var(--accent); border-color:var(--accent); color:#fff; font-weight:600; }
.search-status { margin-top:10px; font-size:.85rem; color:var(--muted); }
.empty-state { text-align:center; padding:36px 20px; color:var(--muted); background:var(--card); border:1px dashed var(--input-border); border-radius:14px; display:none; }
.tools-box { padding:16px 20px; background:var(--tool-bg); border-color:var(--tool-border); }
.tools-box summary { cursor:pointer; font-weight:700; font-size:.96rem; color:var(--text); list-style:none; display:flex; align-items:center; justify-content:space-between; }
.tools-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(260px,1fr)); gap:14px; margin-top:14px; }
.tool-card { background:var(--card); border:1px solid var(--border); border-radius:12px; padding:14px; }
.tool-card h4 { margin:0 0 10px; font-size:.95rem; color:var(--text); }
.tool-card label { display:block; font-size:.8rem; color:var(--muted); margin-top:6px; }
.tool-card input { width:100%; padding:8px 10px; border:1px solid var(--input-border); border-radius:8px; margin-top:3px; font-size:.92rem; background:var(--input-bg); color:var(--text); }
.tool-result { margin-top:10px; padding:10px; background:var(--tag-bg); border-radius:8px; font-size:.86rem; color:var(--tag-text); font-weight:600; line-height:1.5; }
.recent-box { padding:14px 18px; display:none; }
.recent-box.show { display:block; }
.recent-title { font-size:.88rem; font-weight:700; color:var(--muted); margin-bottom:8px; }
.recent-links { display:flex; gap:8px; flex-wrap:wrap; }
.recent-links a { font-size:.82rem; background:var(--chip-bg); color:var(--chip-text); text-decoration:none; padding:5px 10px; border-radius:8px; max-width:260px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; border:1px solid var(--border); }
.recent-links a:hover { border-color:var(--accent); color:var(--accent); }
.curation-box { padding:16px 20px; }
.curation-head { display:flex; align-items:center; gap:8px; margin-bottom:10px; font-size:.95rem; }
.live-dot { width:8px; height:8px; border-radius:50%; background:#ef4444; display:inline-block; }
.curation-sub { margin-left:auto; font-size:.78rem; color:var(--muted); }
.curation-list { list-style:none; margin:0; padding:0; display:grid; gap:7px; }
.curation-list a { color:var(--text); text-decoration:none; font-size:.9rem; display:block; padding:4px 0; border-bottom:1px dashed var(--border); opacity:.9; }
.curation-list li:last-child a { border-bottom:none; }
.curation-list a:hover { color:var(--accent); opacity:1; }
.card-top { display:flex; align-items:center; justify-content:space-between; gap:8px; margin-bottom:8px; flex-wrap:wrap; }
.cat-badge { display:inline-block; background:var(--cat-bg); color:var(--cat-text); font-size:.76rem; font-weight:700; padding:3px 9px; border-radius:6px; }
.bookmark-btn { border:1px solid var(--input-border); background:var(--card); color:var(--muted); border-radius:8px; padding:4px 10px; font-size:.8rem; cursor:pointer; }
.bookmark-btn.saved { background:#fef3c7; border-color:#f59e0b; color:#b45309; font-weight:700; }
.font-controls { display:inline-flex; gap:6px; align-items:center; }
.font-btn { border:1px solid var(--input-border); background:var(--chip-bg); color:var(--chip-text); border-radius:8px; padding:4px 10px; font-size:.8rem; font-weight:600; cursor:pointer; }
.font-btn:hover { border-color:var(--accent); color:var(--accent); }
.tldr-box { background:var(--tldr-bg); border:1px solid var(--tldr-border); border-radius:12px; padding:16px 18px; margin:18px 0; }
.tldr-title { font-weight:700; color:var(--tldr-title); font-size:.94rem; margin-bottom:6px; }
.tldr-box ul { margin:0; padding-left:18px; }
.toc-box { background:var(--card-alt); border:1px solid var(--border); border-radius:12px; padding:14px 18px; margin:16px 0 22px; }
.toc-title { font-weight:700; font-size:.92rem; margin-bottom:8px; }
.toc-box ol { margin:0; padding-left:20px; }
.toc-box a { color:var(--text); text-decoration:none; font-size:.9rem; opacity:.9; }
.toc-box a:hover { color:var(--accent); text-decoration:underline; opacity:1; }
.content { font-size:var(--post-font-size, 1rem); }
.content table { width:100%; border-collapse:collapse; margin:18px 0; font-size:.92rem; overflow:hidden; border-radius:10px; border:1px solid var(--border); display:block; overflow-x:auto; }
.content th { background:var(--table-th); text-align:left; padding:10px 12px; font-weight:700; border-bottom:1px solid var(--border); white-space:nowrap; }
.content td { padding:10px 12px; border-bottom:1px solid var(--border); }
.check-box { background:var(--chk-bg); border:1px solid var(--chk-border); border-radius:12px; padding:16px 18px; margin:24px 0; }
.check-title { font-weight:700; color:var(--chk-title); font-size:.96rem; margin-bottom:10px; }
.check-list { list-style:none; margin:0; padding:0; display:grid; gap:8px; }
.check-list label { display:flex; align-items:flex-start; gap:9px; cursor:pointer; font-size:.92rem; }
.check-list input[type="checkbox"] { margin-top:4px; transform:scale(1.15); accent-color:#16a34a; }
.check-list label.done span { text-decoration:line-through; color:var(--muted); }
.mid-related-box { margin:22px 0; padding:15px 18px; background:var(--tldr-bg); border-left:4px solid var(--accent); border-radius:10px; }
.mid-related-title { font-size:.86rem; font-weight:800; color:var(--tldr-title); margin-bottom:8px; }
.mid-related-list { list-style:none; margin:0; padding:0; display:grid; gap:6px; }
.mid-related-list a { color:var(--text); text-decoration:none; font-size:.9rem; font-weight:600; display:block; }
.mid-related-list a:hover { color:var(--accent); text-decoration:underline; }
.quiz-box { background:var(--card-alt); border:1px solid var(--tool-border); border-radius:12px; padding:18px; margin:22px 0; }
.quiz-title { font-weight:800; font-size:.96rem; margin-bottom:10px; color:var(--text); }
.quiz-items { display:grid; gap:8px; }
.quiz-item { display:flex; align-items:center; gap:10px; padding:10px 12px; background:var(--card); border:1px solid var(--border); border-radius:10px; cursor:pointer; font-size:.9rem; text-align:left; color:var(--text); transition:.15s; }
.quiz-item:hover { border-color:var(--accent); }
.quiz-item.active { background:var(--tag-bg); border-color:var(--accent); color:var(--tag-text); font-weight:700; }
.quiz-result { margin-top:12px; padding:11px 14px; border-radius:10px; background:var(--tag-bg); color:var(--tag-text); font-size:.88rem; font-weight:700; line-height:1.5; }
.reaction-box { margin:20px 0 0; padding:16px; background:var(--card-alt); border:1px solid var(--border); border-radius:12px; text-align:center; }
.reaction-title { font-size:.9rem; font-weight:700; margin-bottom:10px; color:var(--text); }
.reaction-btns { display:flex; justify-content:center; gap:8px; flex-wrap:wrap; }
.react-btn { border:1px solid var(--input-border); background:var(--card); color:var(--text); padding:8px 14px; border-radius:999px; font-size:.86rem; font-weight:600; cursor:pointer; transition:.15s; }
.react-btn:hover { border-color:var(--accent); transform:translateY(-1px); }
.react-btn.active { background:var(--accent); border-color:var(--accent); color:#fff; }
.reaction-msg { margin-top:8px; font-size:.82rem; color:var(--muted); min-height:1.2em; }
.floating-next { position:fixed; left:20px; bottom:24px; max-width:300px; background:var(--card); border:1.5px solid var(--accent); border-radius:12px; padding:12px 14px; box-shadow:0 10px 26px rgba(15,23,42,.22); z-index:985; opacity:0; transform:translateY(16px); pointer-events:none; transition:opacity .25s, transform .25s; }
.floating-next.show { opacity:1; transform:translateY(0); pointer-events:auto; }
.floating-next-head { display:flex; align-items:center; justify-content:space-between; font-size:.76rem; font-weight:800; color:var(--accent); margin-bottom:4px; }
.floating-close { background:none; border:none; color:var(--muted); cursor:pointer; font-size:1rem; line-height:1; padding:0 2px; }
.floating-next a { color:var(--text); text-decoration:none; font-size:.88rem; font-weight:700; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }
.floating-next a:hover { color:var(--accent); }
.share-bar { display:flex; align-items:center; justify-content:space-between; gap:10px; flex-wrap:wrap; margin:20px 0 0; padding:14px 16px; background:var(--card-alt); border:1px solid var(--border); border-radius:12px; }
.share-btn { background:var(--accent); color:#fff; border:none; padding:8px 16px; border-radius:8px; font-size:.88rem; font-weight:700; cursor:pointer; transition:.15s; }
.share-btn:hover { background:var(--accent-hover); }
.post-nav { display:grid; grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); gap:12px; margin-bottom:18px; }
.post-nav a { display:block; background:var(--card); border:1px solid var(--border); border-radius:12px; padding:14px 16px; text-decoration:none; color:var(--text); transition:.15s; }
.post-nav a:hover { border-color:var(--accent); color:var(--accent); }
.post-nav small { display:block; font-size:.76rem; color:var(--muted); margin-bottom:4px; }
.post-nav strong { font-size:.92rem; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }
.pagination-bar { display:none; justify-content:center; align-items:center; gap:6px; flex-wrap:wrap; margin:20px 0 26px; }
.pagination-bar.show { display:flex; }
.page-btn { min-width:38px; height:38px; padding:0 12px; border:1px solid var(--input-border); background:var(--card); color:var(--text); border-radius:9px; font-size:.9rem; font-weight:600; cursor:pointer; transition:.15s; }
.page-btn:hover:not(:disabled) { border-color:var(--accent); color:var(--accent); }
.page-btn.active { background:var(--accent); border-color:var(--accent); color:#fff; font-weight:700; }
.page-btn:disabled { opacity:.42; cursor:not-allowed; }
.page-ellipsis { color:var(--muted); padding:0 4px; font-size:.9rem; }
.scroll-top-btn { position:fixed; right:20px; bottom:24px; width:44px; height:44px; border-radius:999px; background:var(--accent); color:#fff; border:none; font-size:1.1rem; font-weight:700; cursor:pointer; box-shadow:0 4px 14px rgba(37,99,235,.35); opacity:0; pointer-events:none; transition:opacity .2s, transform .2s; z-index:990; }
.scroll-top-btn.show { opacity:1; pointer-events:auto; }
.scroll-top-btn:hover { transform:translateY(-2px); background:var(--accent-hover); }
h1 { margin-top:6px; font-size:1.68rem; line-height:1.35; }
h2 { margin-top:1.8em; font-size:1.24rem; border-left:4px solid var(--accent); padding-left:10px; }
.post-card h2 { margin:4px 0 8px; border-left:none; padding-left:0; font-size:1.16rem; line-height:1.4; }
.meta { color:var(--muted); font-size:.84rem; margin-bottom:8px; }
.tags { display:flex; gap:8px; flex-wrap:wrap; margin:10px 0 0; }
.tag { background:var(--tag-bg); color:var(--tag-text); font-size:.78rem; padding:3px 10px; border-radius:999px; }
.ad-box { margin:22px 0; padding:12px; text-align:center; background:var(--card-alt); border-radius:10px; }
.dynamic-banner-box { margin:20px 0; padding:18px; background:var(--card); border:1px solid var(--aff-border); border-radius:14px; text-align:center; }
.dynamic-banner-stage { position:relative; width:100%; overflow:hidden; margin:10px 0; background:#ffffff; border-radius:8px; text-align:center; }
.dynamic-banner-inner { display:block; margin:0 auto; transform-origin:top left; }
.dynamic-banner-fallback { padding:16px 12px; background:var(--aff-bg); border-radius:10px; text-align:center; }
.dynamic-banner-inner iframe { display:block; border:0; }
.top-aff-strip { margin:14px 0 18px; padding:12px 15px; background:var(--aff-bg); border:1px solid var(--aff-border); border-radius:11px; }
.top-aff-row { display:flex; align-items:center; justify-content:space-between; gap:10px; flex-wrap:wrap; }
.top-aff-text { font-size:.9rem; font-weight:700; color:var(--text); }
.top-aff-btn { display:inline-block; background:var(--accent); color:#fff; text-decoration:none; font-size:.82rem; font-weight:700; padding:6px 13px; border-radius:8px; white-space:nowrap; }
.top-aff-btn:hover { background:var(--accent-hover); }
.top-aff-ftc { margin-top:6px; font-size:.72rem; color:var(--muted); }
.affiliate-card { margin:22px 0; padding:22px; background:var(--aff-bg); border:1px solid var(--aff-border); border-radius:14px; }
.extra-partners-box { margin:18px 0; padding:16px; background:var(--card-alt); border:1px solid var(--border); border-radius:14px; }
.extra-partners-head { font-size:.92rem; font-weight:700; color:var(--text); margin-bottom:10px; }
.extra-partners-grid { display:grid; grid-template-columns:repeat(auto-fit, minmax(210px, 1fr)); gap:10px; }
.partner-mini-card { display:flex; flex-direction:column; gap:6px; padding:12px 14px; background:var(--card); border:1px solid var(--border); border-radius:10px; text-decoration:none; color:var(--text); transition:border-color .15s; }
.partner-mini-card:hover { border-color:var(--accent); }
.partner-mini-badge { align-self:flex-start; font-size:.72rem; font-weight:700; padding:2px 7px; border-radius:5px; background:var(--cat-bg); color:var(--cat-text); }
.partner-mini-title { font-size:.88rem; font-weight:600; line-height:1.4; color:var(--text); }
.partner-mini-cta { font-size:.8rem; font-weight:700; color:var(--accent); margin-top:auto; }
.partner-banner-link { display:block; text-decoration:none; }
.partner-banner-img { width:100%; height:auto; max-height:260px; object-fit:contain; border-radius:10px; margin-bottom:12px; display:block; background:#fff; }
.partner-banner-img.compact { width:100%; height:130px; object-fit:contain; border-radius:8px; margin-bottom:6px; background:#fff; }
.partner-visual-banner { display:flex; align-items:center; justify-content:space-between; gap:12px; padding:14px 18px; border-radius:10px; color:#fff; margin-bottom:12px; text-align:left; }
.partner-visual-banner.compact { padding:11px 13px; border-radius:8px; margin-bottom:6px; }
.pv-left { display:flex; flex-direction:column; gap:3px; min-width:0; }
.pv-tag { font-size:.68rem; font-weight:800; letter-spacing:.05em; opacity:.88; text-transform:uppercase; }
.pv-sub { font-size:.94rem; font-weight:700; line-height:1.3; color:#fff; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.partner-visual-banner.compact .pv-sub { font-size:.82rem; }
.pv-icon { font-size:1.75rem; flex-shrink:0; }
.partner-visual-banner.compact .pv-icon { font-size:1.35rem; }
.affiliate-badge { display:inline-block; background:var(--accent); color:#fff; font-size:.75rem; font-weight:700; padding:2px 8px; border-radius:6px; margin-bottom:8px; }
.cta-btn { display:inline-block; margin-top:8px; background:var(--accent); color:#fff; text-decoration:none; font-weight:700; padding:11px 18px; border-radius:10px; }
.cta-btn:hover { background:var(--accent-hover); }
.ftc-note { margin-top:12px; font-size:.78rem; color:var(--muted); }
.source-box { margin-top:24px; padding-top:14px; border-top:1px solid var(--border); font-size:.85rem; color:var(--muted); }
.source-box a { color:var(--accent); }
.related-box h3 { margin:0 0 12px; font-size:1.05rem; }
.related-list { list-style:none; margin:0; padding:0; display:grid; gap:10px; }
.related-list a { display:block; padding:10px 12px; border:1px solid var(--border); border-radius:10px; text-decoration:none; color:var(--text); font-weight:500; }
.related-list a:hover { border-color:var(--accent); color:var(--accent); background:var(--card-alt); }
footer { text-align:center; color:var(--muted); font-size:.85rem; padding:28px 16px; border-top:1px solid var(--border); }
footer a { color:var(--muted); }
""".strip()


POST_INTERACTIVE_JS = """
(function() {
  const bar = document.getElementById('progressBar');
  window.addEventListener('scroll', () => {
    const h = document.documentElement;
    const pct = (h.scrollTop / Math.max(1, h.scrollHeight - h.clientHeight)) * 100;
    if (bar) bar.style.width = Math.min(100, Math.max(0, pct)) + '%';
  });

  try {
    const meta = document.getElementById('postMeta');
    if (meta) {
      const slug = meta.dataset.slug;
      const title = meta.dataset.title;
      const key = 'auto_blog_recent_v1';
      let list = JSON.parse(localStorage.getItem(key) || '[]').filter(x => x.slug !== slug);
      list.unshift({ slug, title });
      localStorage.setItem(key, JSON.stringify(list.slice(0, 6)));
    }
  } catch {}

  const boxes = Array.from(document.querySelectorAll('.check-list input[type="checkbox"]'));
  boxes.forEach(cb => {
    const key = 'chk_' + cb.dataset.key;
    try {
      if (localStorage.getItem(key) === '1') {
        cb.checked = true;
        cb.closest('label').classList.add('done');
      }
    } catch {}
    cb.addEventListener('change', () => {
      cb.closest('label').classList.toggle('done', cb.checked);
      try { localStorage.setItem(key, cb.checked ? '1' : '0'); } catch {}
    });
  });

  let fontScale = 1.0;
  try {
    const savedScale = parseFloat(localStorage.getItem('auto_blog_font_scale_v1') || '1');
    if (savedScale >= 0.85 && savedScale <= 1.35) fontScale = savedScale;
  } catch {}
  function applyFontScale() {
    document.documentElement.style.setProperty('--post-font-size', fontScale.toFixed(2) + 'rem');
    try { localStorage.setItem('auto_blog_font_scale_v1', fontScale.toFixed(2)); } catch {}
  }
  applyFontScale();
  document.getElementById('fontDownBtn')?.addEventListener('click', () => {
    fontScale = Math.max(0.85, fontScale - 0.08);
    applyFontScale();
  });
  document.getElementById('fontUpBtn')?.addEventListener('click', () => {
    fontScale = Math.min(1.32, fontScale + 0.08);
    applyFontScale();
  });

  const quizBtns = Array.from(document.querySelectorAll('.quiz-item'));
  const quizOut = document.getElementById('quizResult');
  if (quizBtns.length && quizOut) {
    const slug = document.getElementById('postMeta')?.dataset.slug || 'post';
    const qKey = 'quiz_' + slug;
    let selected = [];
    try { selected = JSON.parse(localStorage.getItem(qKey) || '[]'); } catch {}
    function updateQuizUI() {
      let count = 0;
      quizBtns.forEach((b, idx) => {
        const on = selected.includes(idx);
        b.classList.toggle('active', on);
        b.querySelector('.q-mark').textContent = on ? '☑' : '☐';
        if (on) count++;
      });
      if (count === 0) quizOut.textContent = '해당되는 항목을 눌러보시면 바로 맞춤 결과를 알려드립니다.';
      else if (count === 1) quizOut.textContent = '💡 관심 대상입니다! 아래 핵심 비교표와 주의사항을 꼭 확인해 보세요.';
      else quizOut.textContent = '🔥 적극 추천 대상입니다! 지금 바로 아래 체크리스트대로 실행하시면 큰 도움이 됩니다.';
    }
    quizBtns.forEach((b, idx) => {
      b.addEventListener('click', () => {
        if (selected.includes(idx)) selected = selected.filter(x => x !== idx);
        else selected.push(idx);
        try { localStorage.setItem(qKey, JSON.stringify(selected)); } catch {}
        updateQuizUI();
      });
    });
    updateQuizUI();
  }

  const reactBtns = Array.from(document.querySelectorAll('.react-btn'));
  const reactMsg = document.getElementById('reactionMsg');
  if (reactBtns.length && reactMsg) {
    const slug = document.getElementById('postMeta')?.dataset.slug || 'post';
    const rKey = 'react_' + slug;
    function syncReact(val) {
      reactBtns.forEach(b => b.classList.toggle('active', b.dataset.react === val));
      if (val) reactMsg.textContent = '소중한 반응 감사합니다! 아래 관련 글도 함께 확인해 보세요.';
    }
    try { syncReact(localStorage.getItem(rKey) || ''); } catch {}
    reactBtns.forEach(b => {
      b.addEventListener('click', () => {
        const val = b.dataset.react || '';
        try { localStorage.setItem(rKey, val); } catch {}
        syncReact(val);
      });
    });
  }

  const floatBox = document.getElementById('floatingNextBox');
  const floatClose = document.getElementById('floatingCloseBtn');
  if (floatBox) {
    let dismissed = false;
    floatClose?.addEventListener('click', () => {
      dismissed = true;
      floatBox.classList.remove('show');
    });
    window.addEventListener('scroll', () => {
      if (dismissed) return;
      const h = document.documentElement;
      const ratio = h.scrollTop / Math.max(1, h.scrollHeight - h.clientHeight);
      floatBox.classList.toggle('show', ratio >= 0.72);
    });
  }

  const shareBtn = document.getElementById('shareCopyBtn');
  if (shareBtn) {
    shareBtn.addEventListener('click', async () => {
      const url = window.location.href;
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(url);
        } else {
          const tmp = document.createElement('input');
          tmp.value = url;
          document.body.appendChild(tmp);
          tmp.select();
          document.execCommand('copy');
          document.body.removeChild(tmp);
        }
        shareBtn.textContent = '✅ 주소 복사 완료!';
        setTimeout(() => { shareBtn.textContent = '🔗 이 글 주소 복사하기'; }, 2000);
      } catch {
        shareBtn.textContent = '주소창 링크를 복사해 주세요';
      }
    });
  }
})();
""".strip()


def inject_mid_article_related(
    body_html: str,
    recent_posts: list[dict[str, Any]],
    current_slug: str,
) -> str:
    others = [p for p in recent_posts if p["slug"] != current_slug][:2]
    if not others:
        return body_html
    links = "".join(
        f'<li><a href="{html.escape(p["slug"])}.html">👉 {html.escape(p["title"])}</a></li>'
        for p in others
    )
    mid_box = (
        '<aside class="mid-related-box" aria-label="중간 추천 글">'
        '<div class="mid-related-title">📌 같이 읽으면 돈·시간 아끼는 핵심 글</div>'
        f'<ul class="mid-related-list">{links}</ul></aside>'
    )
    matches = list(re.finditer(r"<h2\b[^>]*>", body_html, flags=re.IGNORECASE))
    if len(matches) >= 3:
        pos = matches[2].start()
        return body_html[:pos] + mid_box + body_html[pos:]
    return body_html


def build_related_posts_html(recent_posts: list[dict[str, Any]], current_slug: str) -> str:
    others = [p for p in recent_posts if p["slug"] != current_slug][:5]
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
      <h3>함께 보면 좋은 최신 실전 글</h3>
      <ul class="related-list">{items_html}</ul>
    </section>
    """.strip()


def build_prev_next_html(recent_posts: list[dict[str, Any]], current_slug: str) -> str:
    others = [p for p in recent_posts if p["slug"] != current_slug]
    if not others:
        return ""
    prev_post = others[0]
    next_post = others[1] if len(others) > 1 else None
    blocks = [
        f'<a href="{html.escape(prev_post["slug"])}.html">'
        f'<small>⬅️ 바로 이전 실전 글</small>'
        f'<strong>{html.escape(prev_post["title"])}</strong></a>'
    ]
    if next_post:
        blocks.append(
            f'<a href="{html.escape(next_post["slug"])}.html">'
            f'<small>➡️ 추천 이어보기</small>'
            f'<strong>{html.escape(next_post["title"])}</strong></a>'
        )
    return f'<nav class="post-nav" aria-label="이전 글 및 추천 글">{"".join(blocks)}</nav>'


def resolve_img_src(image_url: str, slug: str, from_posts_dir: bool) -> tuple[str, str]:
    fallback_rel = f"../images/{slug}.svg" if from_posts_dir else f"images/{slug}.svg"
    if not image_url:
        return fallback_rel, fallback_rel
    if image_url.startswith(("http://", "https://")):
        return image_url, fallback_rel
    rel = f"../{image_url}" if from_posts_dir else image_url
    return rel, fallback_rel


def render_post_html(
    post: GeneratedPost,
    site_name: str,
    site_url: str,
    adsense_client: str,
    adsense_slot: str,
    affiliate_link: str,
    affiliate_title: str,
    coupang_banner_html: str,
    recent_posts: list[dict[str, Any]] | None = None,
    resolved_aff: dict[str, str] | None = None,
    extra_partners_html: str = "",
) -> str:
    adsense_head = (
        f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js'
        f'?client={html.escape(adsense_client)}" crossorigin="anonymous"></script>'
        if adsense_client
        else ""
    )
    category = classify_category(post.title, post.meta_description, post.tags)
    tags_html = "".join(f'<span class="tag">#{html.escape(t)}</span>' for t in post.tags)
    read_min = estimate_reading_minutes(post.body_html)

    img_src, fallback_src = resolve_img_src(post.image_url, post.slug, from_posts_dir=True)
    site_url_clean = site_url.rstrip("/")
    canonical_url = f"{site_url_clean}/posts/{post.slug}.html"
    og_image_url = (
        post.image_url
        if post.image_url.startswith(("http://", "https://"))
        else f"{site_url_clean}/images/{post.slug}.svg"
    )

    json_ld = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": post.title,
            "description": post.meta_description,
            "image": [og_image_url],
            "datePublished": post.created_at,
            "dateModified": post.created_at,
            "author": {"@type": "Organization", "name": site_name},
            "publisher": {"@type": "Organization", "name": site_name},
            "mainEntityOfPage": {"@type": "WebPage", "@id": canonical_url},
        },
        ensure_ascii=False,
    )

    credit_html = (
        f"<figcaption>{html.escape(post.image_credit)}</figcaption>"
        if post.image_credit
        else ""
    )
    hero_html = f"""
    <figure class="post-hero">
      <img src="{html.escape(img_src, quote=True)}"
           alt="{html.escape(post.image_alt or post.title, quote=True)}"
           loading="eager"
           onerror="this.onerror=null;this.src='{html.escape(fallback_src, quote=True)}';">
      {credit_html}
    </figure>
    """.strip()

    tldr_html = ""
    if post.tldr:
        tldr_lis = "".join(f"<li>{html.escape(line)}</li>" for line in post.tldr if line.strip())
        tldr_html = f'<div class="tldr-box"><div class="tldr-title">⚡ 바쁜 분들을 위한 3줄 핵심 요약</div><ul>{tldr_lis}</ul></div>'

    body_with_ids, toc_html = inject_toc_and_ids(post.body_html)
    body_with_ids = inject_mid_article_related(body_with_ids, recent_posts or [], post.slug)

    quiz_questions = post.self_check or [
        "최근 이 주제와 관련된 비용·혜택을 꼼꼼히 따져본 적이 없다",
        "공식 조건과 예외 사항을 한눈에 정리해 두고 싶다",
        "손해 보지 않도록 지금 바로 실행 가능한 대안을 찾고 있다",
    ]
    quiz_items_html = "".join(
        f'<button type="button" class="quiz-item"><span class="q-mark">☐</span><span>{html.escape(q)}</span></button>'
        for q in quiz_questions[:3]
        if q.strip()
    )
    quiz_html = (
        '<section class="quiz-box" aria-label="10초 자가진단">'
        '<div class="quiz-title">🎯 내 상황 10초 자가진단 (해당 항목을 눌러보세요)</div>'
        f'<div class="quiz-items">{quiz_items_html}</div>'
        '<div id="quizResult" class="quiz-result"></div></section>'
    ) if quiz_items_html else ""

    reaction_html = '''
    <section class="reaction-box" aria-label="독자 반응">
      <div class="reaction-title">이 글이 도움이 되셨나요?</div>
      <div class="reaction-btns">
        <button type="button" class="react-btn" data-react="helpful">👍 도움됐어요</button>
        <button type="button" class="react-btn" data-react="wow">🤯 놀라워요</button>
        <button type="button" class="react-btn" data-react="saved">💸 아꼈어요</button>
      </div>
      <div id="reactionMsg" class="reaction-msg"></div>
    </section>
    '''.strip()

    others_for_float = [p for p in (recent_posts or []) if p["slug"] != post.slug]
    floating_next_html = ""
    if others_for_float:
        nxt = others_for_float[0]
        floating_next_html = f'''
        <aside id="floatingNextBox" class="floating-next" aria-label="다음 추천 글">
          <div class="floating-next-head">
            <span>🔥 이어서 볼 추천 글</span>
            <button id="floatingCloseBtn" class="floating-close" type="button" aria-label="닫기">×</button>
          </div>
          <a href="{html.escape(nxt['slug'])}.html">{html.escape(nxt['title'])} →</a>
        </aside>
        '''.strip()

    checklist_html = ""
    if post.checklist:
        chk_rows = "".join(
            f'<li><label><input type="checkbox" data-key="{html.escape(post.slug)}_{i}"><span>{html.escape(item)}</span></label></li>'
            for i, item in enumerate(post.checklist)
            if item.strip()
        )
        checklist_html = (
            '<section class="check-box">'
            '<div class="check-title">✅ 바로 실행하는 실전 체크리스트 (체크 시 자동 저장)</div>'
            f'<ul class="check-list">{chk_rows}</ul></section>'
        )

    top_ad = build_adsense_block(adsense_client, adsense_slot)
    dynamic_banner = build_coupang_dynamic_banner(coupang_banner_html, fallback_link=affiliate_link)
    eff_aff = resolved_aff or resolve_affiliate_for_category(
        category, affiliate_link, affiliate_title
    )
    top_aff_strip = build_top_affiliate_strip(
        affiliate_link, category, affiliate_title, resolved_aff=eff_aff
    )
    aff_card = build_affiliate_card(
        affiliate_link,
        affiliate_title,
        show_ftc=not bool(dynamic_banner) or ("쿠팡" not in eff_aff.get("platform", "쿠팡")),
        category=category,
        resolved_aff=eff_aff,
    )
    prev_next_html = build_prev_next_html(recent_posts or [], post.slug)
    related_html = build_related_posts_html(recent_posts or [], post.slug)

    return f"""<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(post.title)} | {html.escape(site_name)}</title>
  <meta name="description" content="{html.escape(post.meta_description)}">
  <link rel="canonical" href="{html.escape(canonical_url, quote=True)}">
  <meta property="og:type" content="article">
  <meta property="og:title" content="{html.escape(post.title)}">
  <meta property="og:description" content="{html.escape(post.meta_description)}">
  <meta property="og:url" content="{html.escape(canonical_url, quote=True)}">
  <meta property="og:image" content="{html.escape(og_image_url, quote=True)}">
  <meta name="twitter:card" content="summary_large_image">
  <script type="application/ld+json">{json_ld}</script>
  <script>{THEME_INIT_JS}</script>
  <style>{BASE_CSS}</style>
  {adsense_head}
</head>
<body>
  <div id="progressBar" class="progress-bar"></div>
  <header>
    <div class="wrap header-row">
      <a href="../index.html">{html.escape(site_name)}</a>
      <div class="header-actions">
        <a class="home-pill" href="../index.html">🔍 전체 목록</a>
        <button id="themeToggle" class="theme-btn" type="button">🌙 다크</button>
      </div>
    </div>
  </header>
  <main class="wrap">
    <article id="postMeta" data-slug="{html.escape(post.slug, quote=True)}" data-title="{html.escape(post.title, quote=True)}">
      <div class="card-top">
        <span class="cat-badge">{html.escape(category)}</span>
        <div class="font-controls" aria-label="글자 크기 조절">
          <button id="fontDownBtn" class="font-btn" type="button">가-</button>
          <button id="fontUpBtn" class="font-btn" type="button">가+</button>
        </div>
      </div>
      <h1>{html.escape(post.title)}</h1>
      <div class="meta">발행일: {html.escape(post.created_at[:10])} · ⏱ 약 {read_min}분 소요</div>
      <div class="tags">{tags_html}</div>
      {hero_html}
      {tldr_html}
      {top_aff_strip}
      {toc_html}
      {top_ad}
      <div class="content">{body_with_ids}</div>
      {quiz_html}
      {checklist_html}
      {reaction_html}
      <div class="share-bar">
        <span style="font-size:.88rem;color:var(--muted);">도움이 되셨다면 지인에게 공유해 보세요!</span>
        <button id="shareCopyBtn" class="share-btn" type="button">🔗 이 글 주소 복사하기</button>
      </div>
      {dynamic_banner}
      {aff_card}
      {extra_partners_html}
      <div class="source-box">
        참고 원문: <a href="{html.escape(post.source_link, quote=True)}" target="_blank" rel="noopener noreferrer">{html.escape(post.source_title)}</a>
      </div>
    </article>
    {prev_next_html}
    {related_html}
  </main>
  {floating_next_html}
  <button id="scrollTopBtn" class="scroll-top-btn" type="button" aria-label="맨 위로 이동">⬆</button>
  <footer>© {dt.datetime.now().year} {html.escape(site_name)} · <a href="../about.html">소개</a> · <a href="../privacy.html">개인정보처리방침</a> · <a href="../contact.html">문의</a></footer>
  <script>{THEME_TOGGLE_JS}</script>
  <script>{POST_INTERACTIVE_JS}</script>
</body>
</html>
"""


INDEX_SEARCH_JS = """
(function() {
  const STORAGE_KEY = 'auto_blog_bookmarks_v1';
  const RECENT_KEY = 'auto_blog_recent_v1';
  const PAGE_SIZE = 10;

  const input = document.getElementById('searchInput');
  const clearBtn = document.getElementById('clearBtn');
  const statusEl = document.getElementById('searchStatus');
  const emptyEl = document.getElementById('emptyState');
  const paginationEl = document.getElementById('paginationBar');
  const postListEl = document.getElementById('postList');
  const cards = Array.from(document.querySelectorAll('.post-card'));
  const chips = Array.from(document.querySelectorAll('.chip'));
  const catTabs = Array.from(document.querySelectorAll('.cat-tab'));
  const savedCountEl = document.getElementById('savedCount');

  let activeCat = '';
  let activeTag = '';
  let currentPage = 1;

  function loadSaved() {
    try { return new Set(JSON.parse(localStorage.getItem(STORAGE_KEY) || '[]')); }
    catch { return new Set(); }
  }
  function saveSet(set) {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(Array.from(set))); } catch {}
  }

  let savedSet = loadSaved();

  try {
    const recents = JSON.parse(localStorage.getItem(RECENT_KEY) || '[]');
    const rBox = document.getElementById('recentHistory');
    const rLinks = document.getElementById('recentLinks');
    if (recents.length > 0 && rBox && rLinks) {
      rLinks.innerHTML = recents.map(x =>
        '<a href="posts/' + encodeURIComponent(x.slug) + '.html">' + x.title.replace(/</g, '&lt;') + '</a>'
      ).join('');
      rBox.classList.add('show');
    }
  } catch {}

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

  function renderPagination(totalItems, totalPages) {
    if (!paginationEl) return;
    paginationEl.innerHTML = '';
    if (totalItems <= PAGE_SIZE || totalPages <= 1) {
      paginationEl.classList.remove('show');
      return;
    }
    paginationEl.classList.add('show');

    function addBtn(label, page, disabled, isActive) {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'page-btn' + (isActive ? ' active' : '');
      b.textContent = label;
      b.disabled = disabled;
      if (!disabled && !isActive) {
        b.addEventListener('click', () => {
          currentPage = page;
          applyFilter(false);
          postListEl?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        });
      }
      paginationEl.appendChild(b);
    }

    addBtn('◀ 이전', Math.max(1, currentPage - 1), currentPage <= 1, false);

    const pagesToShow = [];
    for (let p = 1; p <= totalPages; p++) {
      if (p === 1 || p === totalPages || Math.abs(p - currentPage) <= 2) {
        pagesToShow.push(p);
      }
    }
    let lastP = 0;
    pagesToShow.forEach(p => {
      if (lastP && p - lastP > 1) {
        const sp = document.createElement('span');
        sp.className = 'page-ellipsis';
        sp.textContent = '···';
        paginationEl.appendChild(sp);
      }
      addBtn(String(p), p, false, p === currentPage);
      lastP = p;
    });

    addBtn('다음 ▶', Math.min(totalPages, currentPage + 1), currentPage >= totalPages, false);
  }

  function applyFilter(resetPage) {
    if (resetPage) currentPage = 1;
    const q = (input.value || '').trim().toLowerCase();
    clearBtn.classList.toggle('show', q.length > 0 || activeTag !== '' || activeCat !== '');

    const matched = [];
    cards.forEach(card => {
      const text = card.dataset.search || '';
      const tags = (card.dataset.tags || '').split('|').filter(Boolean);
      const cat = card.dataset.category || '';
      const slug = card.dataset.slug || '';
      const matchQuery = !q || text.includes(q);
      const matchTag = !activeTag || tags.includes(activeTag);
      const matchCat = !activeCat || (activeCat === '__SAVED__' ? savedSet.has(slug) : cat === activeCat);
      if (matchQuery && matchTag && matchCat) matched.push(card);
      card.style.display = 'none';
    });

    const totalPages = Math.max(1, Math.ceil(matched.length / PAGE_SIZE));
    if (currentPage > totalPages) currentPage = totalPages;
    const startIdx = (currentPage - 1) * PAGE_SIZE;
    matched.slice(startIdx, startIdx + PAGE_SIZE).forEach(c => c.style.display = '');
    renderPagination(matched.length, totalPages);

    if (q || activeTag || activeCat) {
      const catLabel = activeCat === '__SAVED__' ? '★ 찜한 글' : activeCat;
      const label = [catLabel, activeTag ? '#' + activeTag : '', q ? '"' + input.value.trim() + '"' : ''].filter(Boolean).join(' · ');
      statusEl.textContent = label + ' 결과: ' + matched.length + '건 (전체 ' + cards.length + '건 · ' + currentPage + '/' + totalPages + ' 페이지)';
    } else {
      statusEl.textContent = '전체 ' + cards.length + '개의 실전 정보·꿀템 가이드 (' + currentPage + ' / ' + totalPages + ' 페이지)';
    }
    emptyEl.style.display = (cards.length > 0 && matched.length === 0) ? 'block' : 'none';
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
      applyFilter(false);
    });
  });

  catTabs.forEach(tab => {
    tab.addEventListener('click', () => {
      activeCat = tab.dataset.cat || '';
      catTabs.forEach(t => t.classList.toggle('active', t === tab));
      applyFilter(true);
    });
  });

  chips.forEach(chip => {
    chip.addEventListener('click', () => {
      activeTag = chip.dataset.tag || '';
      chips.forEach(c => c.classList.toggle('active', c === chip));
      applyFilter(true);
    });
  });

  input.addEventListener('input', () => applyFilter(true));
  clearBtn.addEventListener('click', () => {
    input.value = '';
    activeTag = '';
    activeCat = '';
    chips.forEach(c => c.classList.toggle('active', c.dataset.tag === ''));
    catTabs.forEach(t => t.classList.toggle('active', t.dataset.cat === ''));
    applyFilter(true);
    input.focus();
  });

  function updateDiscountCalc() {
    const price = parseFloat(document.getElementById('calcPrice')?.value || '0') || 0;
    const rate = parseFloat(document.getElementById('calcRate')?.value || '0') || 0;
    const qty = Math.max(1, parseFloat(document.getElementById('calcQty')?.value || '1') || 1);
    const finalPrice = Math.max(0, Math.round(price * (1 - rate / 100)));
    const saved = Math.max(0, Math.round(price - finalPrice));
    const unit = Math.round(finalPrice / qty);
    const out = document.getElementById('discountResult');
    if (out) {
      out.textContent = '최종가: ' + finalPrice.toLocaleString() + '원 (절약 ' + saved.toLocaleString() + '원 · 1개당 ' + unit.toLocaleString() + '원)';
    }
  }
  ['calcPrice', 'calcRate', 'calcQty'].forEach(id => {
    document.getElementById(id)?.addEventListener('input', updateDiscountCalc);
  });

  function updateWageCalc() {
    const hourly = parseFloat(document.getElementById('calcHourly')?.value || '0') || 0;
    const monthly = Math.round(hourly * 209);
    const yearly = monthly * 12;
    const out = document.getElementById('wageResult');
    if (out) {
      out.textContent = '예상 월급(주휴포함): 약 ' + monthly.toLocaleString() + '원 / 연봉 환산: 약 ' + yearly.toLocaleString() + '원';
    }
  }
  document.getElementById('calcHourly')?.addEventListener('input', updateWageCalc);

  updateDiscountCalc();
  updateWageCalc();
  syncBookmarkUI();
  applyFilter(true);
})();
""".strip()


UTILITY_TOOLS_HTML = """
<details id="calc-panel" class="tools-box">
  <summary>
    <span>🧰 무료 실용 계산기 (할인·단가 계산 / 시급·월급·연봉 환산기)</span>
    <span style="font-size:.82rem;font-weight:500;">클릭해서 열기 ▼</span>
  </summary>
  <div class="tools-grid">
    <div class="tool-card">
      <h4>🛒 할인·1개당 가성비 계산기</h4>
      <label>정가 (원)<input id="calcPrice" type="number" value="29900" min="0" step="100"></label>
      <label>할인율 (%)<input id="calcRate" type="number" value="20" min="0" max="100"></label>
      <label>묶음 수량 (개)<input id="calcQty" type="number" value="3" min="1"></label>
      <div id="discountResult" class="tool-result"></div>
    </div>
    <div class="tool-card">
      <h4>💼 시급 → 월급·연봉 즉시 환산기</h4>
      <label>시급 (원, 주 40시간·월 209시간 기준)<input id="calcHourly" type="number" value="10300" min="0" step="100"></label>
      <div id="wageResult" class="tool-result"></div>
    </div>
  </div>
</details>
""".strip()


def build_featured_box(posts: list[dict[str, Any]]) -> str:
    if len(posts) < 3:
        return ""
    picks = posts[:3]
    cards = "".join(
        f'<a class="featured-item" href="posts/{html.escape(p["slug"])}.html">'
        f'<small>{html.escape(p["category"])}</small>'
        f'<span>{html.escape(p["title"])}</span></a>'
        for p in picks
    )
    return f"""
    <section class="featured-box" aria-label="오늘의 추천 가이드">
      <div class="featured-title">🔥 지금 가장 많이 찾는 최신 가이드</div>
      <div class="featured-grid">{cards}</div>
    </section>
    """.strip()


def render_trust_page_shell(
    page_title: str,
    meta_desc: str,
    canonical_url: str,
    site_name: str,
    body_html: str,
) -> str:
    return f"""<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(page_title)} | {html.escape(site_name)}</title>
  <meta name="description" content="{html.escape(meta_desc)}">
  <link rel="canonical" href="{html.escape(canonical_url, quote=True)}">
  <script>{THEME_INIT_JS}</script>
  <style>{BASE_CSS}</style>
</head>
<body>
  <header>
    <div class="wrap header-row">
      <a href="index.html">{html.escape(site_name)}</a>
      <div class="header-actions">
        <a class="home-pill" href="index.html">🔍 전체 목록</a>
        <button id="themeToggle" class="theme-btn" type="button">🌙 다크</button>
      </div>
    </div>
  </header>
  <main class="wrap">
    <article>
      <h1>{html.escape(page_title)}</h1>
      <div class="content">{body_html}</div>
    </article>
  </main>
  <footer>© {dt.datetime.now().year} {html.escape(site_name)} · <a href="about.html">소개</a> · <a href="privacy.html">개인정보처리방침</a> · <a href="contact.html">문의</a> · <a href="rss.xml">RSS</a> · <a href="sitemap.xml">Sitemap</a></footer>
  <script>{THEME_TOGGLE_JS}</script>
</body>
</html>
"""


def build_static_trust_pages(
    site_dir: Path,
    site_name: str,
    site_url_clean: str,
    contact_email: str = "",
) -> None:
    """애드센스 및 제휴 마케팅 심사에 필요한 about.html, privacy.html, contact.html, robots.txt를 생성합니다."""
    today_str = dt.datetime.now().strftime("%Y년 %m월 %d일")
    contact_line = (
        f'<a href="mailto:{html.escape(contact_email, quote=True)}">{html.escape(contact_email)}</a>'
        if contact_email
        else '<a href="contact.html">문의하기 페이지</a>'
    )

    about_body = f"""
    <p><strong>{html.escape(site_name)}</strong>은 일상생활에 바로 도움이 되는 <strong>생활 가성비 꿀템, 정부지원금·자격증·연말정산, IT·AI 실무 활용법, 생활비 절약 정보</strong>를 한눈에 정리해 제공하는 실용 정보 포털입니다.</p>
    <h2>운영 원칙</h2>
    <ul>
      <li><strong>핵심 요약 우선:</strong> 바쁜 독자가 1분 안에 핵심을 파악할 수 있도록 상단 요약과 체크리스트를 제공합니다.</li>
      <li><strong>원문 출처 명시:</strong> 모든 정보성 콘텐츠는 참고한 공식 발표·보도자료 원문 링크를 하단에 함께 표기합니다.</li>
      <li><strong>투명한 제휴 고지:</strong> 일부 게시글에는 쿠팡 파트너스, 텐핑, 애드픽 등 제휴 마케팅 링크 및 광고 배너가 포함될 수 있으며, 이에 따른 일정액의 수수료를 제공받을 수 있음을 명확히 고지합니다.</li>
    </ul>
    <h2>문의 및 제보</h2>
    <p>콘텐츠 정정 요청, 저작권·삭제 요청 또는 제휴 문의는 {contact_line}를 통해 언제든 전달해 주시기 바랍니다.</p>
    """

    privacy_body = f"""
    <p><strong>{html.escape(site_name)}</strong>({html.escape(site_url_clean)})은 방문자의 개인정보를 중요하게 생각하며 관련 법령을 준수합니다.</p>
    <h2>1. 수집하는 정보 및 브라우저 저장소(localStorage)</h2>
    <p>본 사이트는 별도의 회원가입이나 로그인 기능을 운영하지 않으며, 이름·주민등록번호 등 민감한 개인정보를 서버에 직접 저장하지 않습니다. 다만 다크모드 설정, 글자 크기, 찜한 글 목록, 최근 본 글, 자가진단 체크리스트 상태는 방문자 본인의 브라우저 <code>localStorage</code>에만 저장되며 외부 서버로 전송되지 않습니다.</p>
    <h2>2. 제3자 광고 및 쿠키(Cookie) 사용 안내</h2>
    <ul>
      <li>본 사이트는 <strong>Google AdSense</strong>, <strong>카카오 애드핏</strong>, <strong>쿠팡 파트너스</strong> 및 기타 제휴 마케팅 프로그램을 통해 맞춤형 광고를 게재할 수 있습니다.</li>
      <li>Google을 포함한 제3자 광고 사업자는 방문자의 이전 웹사이트 방문 기록을 바탕으로 맞춤형 광고를 제공하기 위해 쿠키(Cookie)를 사용할 수 있습니다.</li>
      <li>방문자는 <a href="https://adssettings.google.com/" target="_blank" rel="noopener noreferrer">Google 광고 설정</a>에서 언제든 맞춤형 광고를 거부하거나 브라우저 설정을 통해 쿠키 저장을 차단할 수 있습니다.</li>
    </ul>
    <h2>3. 외부 링크 및 면책</h2>
    <p>본 사이트에 포함된 외부 출처 및 제휴 링크를 통해 이동한 타 사이트의 개인정보 처리방침과 서비스 운영에 대해서는 해당 사이트의 정책이 적용됩니다.</p>
    <h2>4. 개인정보 관련 문의</h2>
    <p>개인정보 보호 및 게시글 관련 문의는 {contact_line}로 연락해 주세요.</p>
    <p style="color:var(--muted);font-size:.9rem;">시행일자: {today_str}</p>
    """

    email_block = (
        f'<p><strong>이메일 문의:</strong> <a href="mailto:{html.escape(contact_email, quote=True)}">{html.escape(contact_email)}</a></p>'
        if contact_email
        else '<p><strong>안내:</strong> 운영자 이메일을 GitHub Secrets의 <code>CONTACT_EMAIL</code>에 등록하시면 이 영역에 바로가기 이메일 주소가 자동으로 표시됩니다.</p>'
    )
    contact_body = f"""
    <p><strong>{html.escape(site_name)}</strong>을 이용해 주셔서 감사합니다. 아래 내용에 해당하는 경우 언제든 편하게 연락해 주세요.</p>
    <h2>문의 가능한 내용</h2>
    <ul>
      <li>게시글 내용 오류 제보 및 정보 업데이트 요청</li>
      <li>저작권 관련 문의 및 게시 중단 요청</li>
      <li>광고·제휴 및 콘텐츠 협업 문의</li>
    </ul>
    <h2>연락처</h2>
    {email_block}
    <p>접수된 문의는 확인 후 영업일 기준 순차적으로 답변드리며, 수정이 필요한 콘텐츠는 즉시 반영하겠습니다.</p>
    """

    (site_dir / "about.html").write_text(
        render_trust_page_shell(
            "블로그 소개",
            f"{site_name} 소개 및 운영 원칙 안내",
            f"{site_url_clean}/about.html",
            site_name,
            about_body,
        ),
        encoding="utf-8",
    )
    (site_dir / "privacy.html").write_text(
        render_trust_page_shell(
            "개인정보처리방침",
            f"{site_name} 개인정보처리방침 및 쿠키·광고 안내",
            f"{site_url_clean}/privacy.html",
            site_name,
            privacy_body,
        ),
        encoding="utf-8",
    )
    (site_dir / "contact.html").write_text(
        render_trust_page_shell(
            "문의하기",
            f"{site_name} 문의 및 제휴·정정 요청 안내",
            f"{site_url_clean}/contact.html",
            site_name,
            contact_body,
        ),
        encoding="utf-8",
    )

    robots_txt = (
        "User-agent: *\n"
        "Allow: /\n\n"
        "User-agent: Mediapartners-Google\n"
        "Allow: /\n\n"
        f"Sitemap: {site_url_clean}/sitemap.xml\n"
    )
    (site_dir / "robots.txt").write_text(robots_txt, encoding="utf-8")


def rebuild_site_indexes(
    site_dir: Path,
    posts: list[dict[str, Any]],
    site_name: str,
    site_url: str,
    coupang_banner_html: str = "",
    curated_items: list[NewsItem] | None = None,
    contact_email: str = "",
    affiliate_link: str = "",
) -> None:
    site_url_clean = site_url.rstrip("/")
    images_dir = site_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)

    cat_counter: collections.Counter[str] = collections.Counter(p["category"] for p in posts)
    ordered_cats = [name for name, _ in CATEGORY_RULES if cat_counter.get(name, 0) > 0]
    if cat_counter.get("실시간·이슈", 0) > 0:
        ordered_cats.append("실시간·이슈")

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

    tag_counter: collections.Counter[str] = collections.Counter()
    for p in posts:
        for t in p["tags"]:
            if t.strip():
                tag_counter[t.strip()] += 1
    top_tags = [tag for tag, _ in tag_counter.most_common(12)]

    chips_html = ['<button type="button" class="chip active" data-tag="">전체 태그</button>']
    for tag in top_tags:
        chips_html.append(
            f'<button type="button" class="chip" data-tag="{html.escape(tag, quote=True)}">#{html.escape(tag)}</button>'
        )

    cards = []
    for p in posts:
        svg_path = images_dir / f"{p['slug']}.svg"
        if not svg_path.exists():
            generate_svg_thumbnail(
                images_dir=images_dir,
                slug=p["slug"],
                title=p["title"],
                category=p["category"],
                tags=p["tags"],
                site_name=site_name,
            )

        thumb_src, thumb_fallback = resolve_img_src(p.get("image_url", ""), p["slug"], from_posts_dir=False)
        tags_html = "".join(f'<span class="tag">#{html.escape(t)}</span>' for t in p["tags"])
        search_blob = f"{p['category']} {p['title']} {p['meta_description']} {' '.join(p['tags'])}".lower()
        tags_attr = "|".join(t.strip() for t in p["tags"] if t.strip())
        read_min = p.get("read_minutes") or 3
        cards.append(
            f"""
            <section class="post-card" data-slug="{html.escape(p['slug'], quote=True)}" data-category="{html.escape(p['category'], quote=True)}" data-search="{html.escape(search_blob, quote=True)}" data-tags="{html.escape(tags_attr, quote=True)}">
              <div class="post-card-grid">
                <a class="card-thumb-link" href="posts/{html.escape(p['slug'])}.html">
                  <img class="card-thumb" src="{html.escape(thumb_src, quote=True)}" alt="{html.escape(p.get('image_alt') or p['title'], quote=True)}" loading="lazy" onerror="this.onerror=null;this.src='{html.escape(thumb_fallback, quote=True)}';">
                </a>
                <div>
                  <div class="card-top">
                    <span class="cat-badge">{html.escape(p['category'])}</span>
                    <button type="button" class="bookmark-btn">☆ 찜하기</button>
                  </div>
                  <h2><a href="posts/{html.escape(p['slug'])}.html" style="text-decoration:none;color:inherit;">{html.escape(p['title'])}</a></h2>
                  <div class="meta">{html.escape(p['created_at'][:10])} · ⏱ 약 {read_min}분 읽기</div>
                  <p style="margin:0;">{html.escape(p['meta_description'])}</p>
                  <div class="tags">{tags_html}</div>
                </div>
              </div>
            </section>
            """.strip()
        )

    featured_html = build_featured_box(posts)
    home_banner = build_coupang_dynamic_banner(coupang_banner_html, fallback_link=affiliate_link)
    curation_widget = build_live_curation_widget(curated_items or [])
    website_json_ld = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "WebSite",
            "name": site_name,
            "url": f"{site_url_clean}/",
        },
        ensure_ascii=False,
    )

    index_html = f"""<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(site_name)}</title>
  <meta name="description" content="{html.escape(site_name)} - 실시간 핫이슈, 가성비 꿀템, 직장인·자격증·지원금 실전 가이드">
  <link rel="canonical" href="{html.escape(site_url_clean + '/', quote=True)}">
  <script type="application/ld+json">{website_json_ld}</script>
  <script>{THEME_INIT_JS}</script>
  <style>{BASE_CSS}</style>
</head>
<body>
  <header>
    <div class="wrap">
      <div class="header-row">
        <a href="index.html">{html.escape(site_name)}</a>
        <div class="header-actions">
          <button id="themeToggle" class="theme-btn" type="button">🌙 다크</button>
        </div>
      </div>
      <nav class="cat-nav" aria-label="카테고리 메뉴">
        {"".join(cat_tabs_html)}
      </nav>
    </div>
  </header>
  <main class="wrap">
    {featured_html}
    <section class="search-panel" aria-label="게시글 검색">
      <div class="search-row">
        <input id="searchInput" class="search-input" type="search" placeholder="키워드 검색 (예: 다이소, 지원금, 자격증, 연말정산, 편의점...)" autocomplete="off">
        <button id="clearBtn" class="clear-btn" type="button">초기화</button>
      </div>
      <div class="filter-chips">{"".join(chips_html)}</div>
      <div id="searchStatus" class="search-status"></div>
    </section>
    {UTILITY_TOOLS_HTML}
    <section id="recentHistory" class="recent-box">
      <div class="recent-title">👀 최근 본 글</div>
      <div id="recentLinks" class="recent-links"></div>
    </section>
    {home_banner}
    {curation_widget}
    <div id="postList">
      {"".join(cards) if cards else "<p>아직 발행된 글이 없습니다.</p>"}
    </div>
    <nav id="paginationBar" class="pagination-bar" aria-label="페이지 이동"></nav>
    <div id="emptyState" class="empty-state">
      조건에 맞는 글이 없습니다. 다른 카테고리나 키워드를 선택해 보세요.
    </div>
  </main>
  <button id="scrollTopBtn" class="scroll-top-btn" type="button" aria-label="맨 위로 이동">⬆</button>
  <footer>© {dt.datetime.now().year} {html.escape(site_name)} · <a href="about.html">소개</a> · <a href="privacy.html">개인정보처리방침</a> · <a href="contact.html">문의</a> · <a href="rss.xml">RSS</a> · <a href="sitemap.xml">Sitemap</a></footer>
  <script>{THEME_TOGGLE_JS}</script>
  <script>{INDEX_SEARCH_JS}</script>
</body>
</html>
"""
    (site_dir / "index.html").write_text(index_html, encoding="utf-8")

    build_static_trust_pages(
        site_dir=site_dir,
        site_name=site_name,
        site_url_clean=site_url_clean,
        contact_email=contact_email,
    )

    url_entries = [
        f"<url><loc>{html.escape(site_url_clean)}/</loc></url>",
        f"<url><loc>{html.escape(site_url_clean)}/about.html</loc></url>",
        f"<url><loc>{html.escape(site_url_clean)}/privacy.html</loc></url>",
        f"<url><loc>{html.escape(site_url_clean)}/contact.html</loc></url>",
    ]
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
    for p in posts[:30]:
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
# 7. 선택 연동 채널: 텔레그램 & 워드프레스 자동 발행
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
    dynamic_banner = build_coupang_dynamic_banner(coupang_banner_html, fallback_link=affiliate_link)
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
# 8. 서버비 0원 GitHub Actions 자동 스케줄러 (하루 4회 × 4건 = 하루 16건)
# =============================================================================
GITHUB_WORKFLOW_YAML = """name: Daily Auto Revenue Publisher

on:
  schedule:
    # 매일 한국시간 오전 7시, 낮 12시, 오후 6시, 밤 10시 (UTC 22, 3, 9, 13시) 자동 실행
    - cron: "0 22,3,9,13 * * *"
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
          PEXELS_API_KEY: ${{ secrets.PEXELS_API_KEY }}
          PIXABAY_API_KEY: ${{ secrets.PIXABAY_API_KEY }}
          ADSENSE_CLIENT_ID: ${{ secrets.ADSENSE_CLIENT_ID }}
          ADSENSE_SLOT_ID: ${{ secrets.ADSENSE_SLOT_ID }}
          AFFILIATE_LINK: ${{ secrets.AFFILIATE_LINK }}
          AFFILIATE_TITLE: ${{ secrets.AFFILIATE_TITLE }}
          COUPANG_BANNER_HTML: ${{ secrets.COUPANG_BANNER_HTML }}
          CATEGORY_AFFILIATES_JSON: ${{ secrets.CATEGORY_AFFILIATES_JSON }}
          TENPING_LINK: ${{ secrets.TENPING_LINK }}
          ADPICK_LINK: ${{ secrets.ADPICK_LINK }}
          LINKPRICE_LINK: ${{ secrets.LINKPRICE_LINK }}
          TELEGRAM_BOT_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}
          TELEGRAM_CHAT_ID: ${{ secrets.TELEGRAM_CHAT_ID }}
          CONTACT_EMAIL: ${{ secrets.CONTACT_EMAIL }}
          SITE_NAME: "오늘의 품절·실전꿀팁 포털"
          SITE_URL: ${{ vars.SITE_URL }}
        run: python3 auto_revenue_bot.py --limit 4 --output-dir .

      - name: Commit & Push generated site
        run: |
          git config user.name "auto-revenue-bot"
          git config user.email "bot@users.noreply.github.com"
          git add index.html about.html privacy.html contact.html robots.txt posts images sitemap.xml rss.xml data google*.html naver*.html 2>/dev/null || git add -A
          git diff --staged --quiet || git commit -m "chore: auto-publish enriched SEO posts"
          git push
"""


def init_github_actions(base_dir: Path) -> Path:
    wf_path = base_dir / ".github" / "workflows" / "auto_publish.yml"
    wf_path.parent.mkdir(parents=True, exist_ok=True)
    wf_path.write_text(GITHUB_WORKFLOW_YAML, encoding="utf-8")
    return wf_path


# =============================================================================
# 9. 메인 실행 파이프라인
# =============================================================================
def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="6대 분야 트렌드 수집 → 이미지 자동 매칭 → 심층 AI SEO 가이드 작성 → 수익화 자동 발행 봇"
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=4,
        help="한 번 실행 시 새로 발행할 최대 글 수 (기본값: 4)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("site"),
        help="정적 블로그 HTML 출력 폴더 (기본값: ./site, 루트 배포 시 .)",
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
        help="GitHub Actions 하루 4회 자동 실행 워크플로 파일(.github/workflows/auto_publish.yml) 생성",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if args.init_github_actions:
        wf_path = init_github_actions(Path.cwd())
        print(f"[완료] GitHub Actions 자동화 파일 생성: {wf_path}")
        return 0

    site_name = os.getenv("SITE_NAME", "오늘의 품절·실전꿀팁 포털")
    site_url = os.getenv("SITE_URL", "https://dailykkultip.com")
    contact_email = os.getenv("CONTACT_EMAIL", "").strip()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODELS[0]).strip()
    pexels_key = os.getenv("PEXELS_API_KEY", "").strip()
    pixabay_key = os.getenv("PIXABAY_API_KEY", "").strip()
    auto_stock_images = os.getenv("AUTO_STOCK_IMAGES", "1").strip() != "0"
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
    category_affiliates = parse_category_affiliates_json(
        os.getenv("CATEGORY_AFFILIATES_JSON", "").strip()
    )
    tenping_link = os.getenv(
        "TENPING_LINK",
        "https://tenping.kr/example-demo" if args.demo else "",
    ).strip()
    adpick_link = os.getenv(
        "ADPICK_LINK",
        "https://adpick.co.kr/example-demo" if args.demo else "",
    ).strip()
    linkprice_link = os.getenv("LINKPRICE_LINK", "").strip()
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
    images_dir = args.output_dir / "images"
    posts_dir.mkdir(parents=True, exist_ok=True)
    images_dir.mkdir(parents=True, exist_ok=True)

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

        img_url, img_alt, img_credit = collect_post_image(
            post=post,
            images_dir=images_dir,
            site_name=site_name,
            pexels_key=pexels_key,
            pixabay_key=pixabay_key,
            allow_remote=(auto_stock_images and not args.demo),
        )
        post.image_url = img_url
        post.image_alt = img_alt
        post.image_credit = img_credit

        post_category = classify_category(post.title, post.meta_description, post.tags)
        resolved_aff = resolve_affiliate_for_category(
            category=post_category,
            default_link=affiliate_link,
            default_title=affiliate_title,
            category_affiliates=category_affiliates,
            tenping_link=tenping_link,
            adpick_link=adpick_link,
            linkprice_link=linkprice_link,
            images_dir=images_dir,
        )
        read_minutes = estimate_reading_minutes(post.body_html)
        recent_before = db.list_recent_posts(limit=10)
        extra_partners_html = build_extra_partners_box(
            primary_platform=resolved_aff.get("platform", ""),
            category=post_category,
            default_link=affiliate_link,
            default_title=affiliate_title,
            category_affiliates=category_affiliates,
            tenping_link=tenping_link,
            adpick_link=adpick_link,
            images_dir=images_dir,
        )
        html_doc = render_post_html(
            post=post,
            site_name=site_name,
            site_url=site_url,
            adsense_client=adsense_client,
            adsense_slot=adsense_slot,
            affiliate_link=affiliate_link,
            affiliate_title=affiliate_title,
            coupang_banner_html=coupang_banner_html,
            recent_posts=recent_before,
            resolved_aff=resolved_aff,
            extra_partners_html=extra_partners_html,
        )
        out_file = posts_dir / f"{post.slug}.html"
        out_file.write_text(html_doc, encoding="utf-8")
        db.save_post(post, read_minutes=read_minutes)
        published_count += 1
        print(f"[생성] {out_file} ({post.title})")

        post_url = f"{site_url.rstrip('/')}/posts/{post.slug}.html"
        eff_aff_link = resolved_aff.get("link", "") or affiliate_link
        try:
            publish_to_telegram(post, post_url, tg_token, tg_chat, eff_aff_link)
        except Exception as exc:
            print(f"[경고] 텔레그램 발행 실패: {exc}", file=sys.stderr)

        try:
            publish_to_wordpress(
                post,
                wp_url,
                wp_user,
                wp_pass,
                eff_aff_link,
                resolved_aff.get("title", "") or affiliate_title,
                coupang_banner_html,
            )
        except Exception as exc:
            print(f"[경고] 워드프레스 발행 실패: {exc}", file=sys.stderr)

    all_posts = db.list_recent_posts(limit=1000)
    rebuild_site_indexes(
        args.output_dir,
        all_posts,
        site_name,
        site_url,
        coupang_banner_html=coupang_banner_html,
        curated_items=items,
        contact_email=contact_email,
        affiliate_link=affiliate_link,
    )
    print(f"[완료] 신규 {published_count}건 발행 / 전체 인덱스 {len(all_posts)}건 업데이트 완료")
    print(f"[미리보기] {(args.output_dir / 'index.html').resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
