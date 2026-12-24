"""당근 검색 페이지에 포함된 매물 데이터를 읽습니다.

2026-12 기준 검색 페이지는 `window.__remixContext` 안의 `buySellArticles`에 검색 결과
전체(약 280건)의 동네, 거래 상태, 등록 시각을 담는다. 화면 카드는 처음 32건뿐이고
ld+json에는 동네가 없으므로 이 데이터를 먼저 쓴다.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any

from models import Item

from .normalization import normalize_location_value, normalize_whitespace

_CONTEXT_RE = re.compile(r"window\.__remixContext\s*=\s*(?=\{)")
_STATUS_MAP = {
    "ongoing": "for_sale",
    "reserved": "reserved",
    "closed": "sold",
    "completed": "sold",
    "soldout": "sold",
}


@dataclass(frozen=True, slots=True)
class DanggeunEmbeddedArticle:
    href: str
    title: str
    price: str | None
    location: str | None
    sale_status: str | None
    thumbnail: str | None
    created_at: str


@dataclass(frozen=True, slots=True)
class DanggeunEmbeddedSearch:
    """`found`는 목록 데이터가 페이지에 있었는지를 뜻한다. 결과 0건과 구조 변경을 구분한다."""

    found: bool = False
    region_id: int | None = None
    articles: list[DanggeunEmbeddedArticle] = field(default_factory=list)


def _walk_dicts(root: Any) -> Iterator[dict[str, Any]]:
    stack = [root]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            yield node
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)


def _format_price(value: Any) -> str | None:
    if value is None or not str(value).strip():
        return None
    try:
        return f"{int(float(str(value))):,}원"
    except (ValueError, OverflowError):
        return None


def normalize_danggeun_status(value: Any) -> str | None:
    """모르는 값은 None으로 두어 저장된 기존 상태를 유지하게 한다."""
    return _STATUS_MAP.get(re.sub(r"[^a-z]", "", str(value or "").lower()))


def danggeun_availability_status(value: Any) -> str | None:
    """ld+json availability. OutOfStock은 실제 데이터에서 '예약중'과 일치했다."""
    token = str(value or "").rsplit("/", 1)[-1].lower()
    return {"instock": "for_sale", "outofstock": "reserved", "soldout": "sold"}.get(
        token
    )


def _parse_article(raw: Any) -> DanggeunEmbeddedArticle | None:
    if not isinstance(raw, dict):
        return None
    href = str(raw.get("href") or raw.get("id") or "").strip()
    if "/buy-sell/" not in href:
        return None
    region = raw.get("region")
    region_name = region.get("name") if isinstance(region, dict) else None
    return DanggeunEmbeddedArticle(
        href=href,
        title=normalize_whitespace(raw.get("title")),
        price=_format_price(raw.get("price")),
        location=normalize_location_value(region_name),
        sale_status=normalize_danggeun_status(raw.get("status")),
        thumbnail=str(raw.get("thumbnail") or "").strip() or None,
        created_at=str(raw.get("createdAt") or ""),
    )


def parse_danggeun_embedded_search(script_text: str) -> DanggeunEmbeddedSearch:
    match = _CONTEXT_RE.search(str(script_text or ""))
    if not match:
        return DanggeunEmbeddedSearch()
    try:
        context, _ = json.JSONDecoder().raw_decode(script_text, match.end())
    except ValueError:
        return DanggeunEmbeddedSearch()

    for node in _walk_dicts(context):
        raw_articles = node.get("buySellArticles")
        if not isinstance(raw_articles, list):
            continue
        region = node.get("searchRegion")
        region_id: int | None = None
        if isinstance(region, dict):
            try:
                region_id = int(str(region.get("id")))
            except ValueError:
                region_id = None
        articles = [a for a in map(_parse_article, raw_articles) if a is not None]
        # 사이트는 관련도순으로 준다. 새 글을 먼저 처리하도록 등록 시각순으로 바꾼다.
        articles.sort(key=lambda article: article.created_at, reverse=True)
        return DanggeunEmbeddedSearch(
            found=True, region_id=region_id, articles=articles
        )
    return DanggeunEmbeddedSearch()


def build_danggeun_items(
    embedded: DanggeunEmbeddedSearch,
    keyword: str,
    *,
    extract_id: Callable[[str], str | None],
    is_valid_title: Callable[[str], bool],
    max_results: int,
    drop_reasons: Counter[str] | None = None,
) -> list[Item]:
    """포함 데이터로 매물 목록을 만듭니다. Playwright와 Selenium 스크래퍼가 함께 씁니다."""
    drops: Counter[str] = drop_reasons if drop_reasons is not None else Counter()
    items: list[Item] = []
    seen_ids: set[str] = set()
    for article in embedded.articles:
        link = article.href
        if link.startswith("/"):
            link = f"https://www.daangn.com{link}"
        article_id = extract_id(link)
        if not article_id:
            drops["missing_id"] += 1
            continue
        if article_id in seen_ids:
            drops["duplicate_id"] += 1
            continue
        if not is_valid_title(article.title):
            drops["invalid_title"] += 1
            continue
        seen_ids.add(article_id)
        items.append(
            Item(
                platform="danggeun",
                article_id=article_id,
                title=article.title,
                price=article.price or "가격문의",
                link=link,
                keyword=keyword,
                thumbnail=article.thumbnail,
                location=article.location,
                sale_status=article.sale_status,
            )
        )
        if len(items) >= max_results:
            break
    return items
