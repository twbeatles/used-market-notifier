"""2026-12 사이트 현황 반영 회귀 테스트. 마크업은 실제 페이지 구조를 줄인 것이다."""

import asyncio
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from db import DatabaseManager
from models import Item, SearchKeyword
from monitor_engine import MonitorEngine
from scrapers.danggeun import DanggeunScraper
from scrapers.marketplace_parsers import (
    DanggeunRegion,
    build_joonggonara_search_url,
    parse_bunjang_search_items,
    parse_danggeun_embedded_search,
    parse_html_snapshot,
    parse_joonggonara_detail_text,
    parse_joonggonara_search_items,
)
from scrapers.playwright_danggeun import PlaywrightDanggeunScraper

YEOKSAM = DanggeunRegion(6035, "역삼동", "서울특별시", "강남구", "역삼동", depth=3)


def _article(index: int, **overrides) -> dict:
    return {
        "href": f"/kr/buy-sell/아이폰-15-abcdefgh{index:04d}/",
        "title": f"아이폰 15 {index}",
        "price": "475000",
        "thumbnail": "https://img.kr.gcp-karroter.net/a.webp",
        "status": "Ongoing",
        "createdAt": f"2026-12-{1 + index % 24:02d}T00:00:00.000Z",
        "region": {"name": "역삼동"},
        **overrides,
    }


def _page(articles: list[dict], region_id: str = "6035") -> str:
    context = {
        "state": {
            "loaderData": {
                "routes/x": {
                    "searchRegion": {"id": region_id, "name": "역삼동"},
                    "buySellArticles": articles,
                }
            }
        }
    }
    data = json.dumps(context, ensure_ascii=False)
    return f"<html><script>window.__remixContext = {data};</script></html>"


class DanggeunEmbeddedTest(unittest.TestCase):
    def _parse(self, html: str):
        scraper = object.__new__(PlaywrightDanggeunScraper)
        return scraper._parse_snapshot_items(parse_html_snapshot(html), "아이폰 15")

    def test_keeps_more_than_120_items_with_region_status_and_newest_first(self):
        articles = [_article(i) for i in range(280)]
        articles[200].update(
            status="Reserved", createdAt="2026-12-31T00:00:00.000Z", price="0"
        )
        items, metrics = self._parse(_page(articles))
        self.assertEqual(len(items), 280)
        self.assertEqual(metrics["embedded_item_count"], 280)
        self.assertTrue(all(item.location == "역삼동" for item in items))
        self.assertEqual(items[0].article_id, "abcdefgh0200")
        self.assertEqual(items[0].sale_status, "reserved")
        self.assertEqual(items[0].price, "0원")
        self.assertEqual(items[1].sale_status, "for_sale")

    def test_unknown_status_is_left_unset(self):
        items, _ = self._parse(_page([_article(1, status="Mystery", region=None)]))
        self.assertIsNone(items[0].sale_status)
        self.assertIsNone(items[0].location)

    def test_empty_result_differs_from_missing_data(self):
        def read(html):
            return parse_danggeun_embedded_search(
                parse_html_snapshot(html).state_script
            )

        self.assertTrue(read(_page([])).found)
        self.assertFalse(read("<html></html>").found)
        self.assertFalse(read("<script>window.__remixContext = {broken</script>").found)

    def test_json_ld_fallback_prefers_card_location_and_reads_status(self):
        product = {
            "@type": "Product",
            "name": "아이폰 15",
            "description": "서울 강남구 직거래도 가능",
            "url": "https://www.daangn.com/kr/buy-sell/a-abcdefgh0001/",
            "offers": {
                "price": "500000",
                "availability": "https://schema.org/OutOfStock",
            },
        }
        ld = json.dumps({"@type": "ItemList", "itemListElement": [{"item": product}]})
        items, _ = self._parse(
            f'<script type="application/ld+json">{ld}</script>'
            '<a href="/kr/buy-sell/a-abcdefgh0001/"><span class="seed-text x">아이폰 15</span>'
            '<span class="seed-text x">500,000원</span><div>복현동</div></a>'
        )
        self.assertEqual(items[0].location, "복현동")
        self.assertEqual(items[0].sale_status, "reserved")

    def test_card_title_and_price_spans_are_separated(self):
        items, _ = self._parse(
            '<a href="/kr/buy-sell/a-abcdefgh0001/"><span class="seed-text a">아이폰 15</span>'
            '<span class="seed-text b">500,000원</span><div>회현동</div></a>'
        )
        self.assertEqual(
            (items[0].title, items[0].price, items[0].location),
            ("아이폰 15", "500,000원", "회현동"),
        )

    def _search(self, html: str, opened: list[str], picked: list[str]):
        class Page:
            async def content(self):
                return html

            async def wait_for_selector(self, *_a, **_k):
                return None

            async def wait_for_timeout(self, _ms):
                return None

        class Scraper(PlaywrightDanggeunScraper):
            async def get_page(self):  # type: ignore[override]
                return Page()

            async def navigate_with_retry(self, url, **_k):  # type: ignore[override]
                opened.append(url)
                return True

            async def _resolve_search_region(self, location):
                return YEOKSAM

            async def _apply_search_region(self, page, region):
                picked.append(region.slug)

            async def dump_debug_artifacts(self, *_a, **_k):  # type: ignore[override]
                return None

        return asyncio.run(Scraper().search("아이폰 15", "역삼동"))

    def test_region_url_is_used_without_picker(self):
        opened: list[str] = []
        picked: list[str] = []
        items = self._search(_page([_article(1)]), opened, picked)
        self.assertIn("&in=%EC%97%AD%EC%82%BC%EB%8F%99-6035", opened[0])
        self.assertEqual((len(items), picked), (1, []))

    def test_region_mismatch_uses_picker_and_ignores_stale_data(self):
        opened: list[str] = []
        picked: list[str] = []
        items = self._search(_page([_article(1)], region_id="28"), opened, picked)
        self.assertEqual(picked, ["역삼동-6035"])
        self.assertEqual(items, [])

    def test_selenium_scraper_reads_the_same_data(self):
        class Driver:
            page_source = _page([_article(1), _article(2, status="Reserved")])

            def get(self, url):
                self.url = url

        scraper = DanggeunScraper(driver=Driver())
        with patch.object(scraper, "_resolve_search_region", return_value=YEOKSAM):
            items = scraper.search("아이폰 15", "역삼동")
        self.assertEqual([item.sale_status for item in items], ["reserved", "for_sale"])


class DanggeunLocationFilterTest(unittest.TestCase):
    def test_full_name_slug_and_administrative_dong(self):
        def match(wanted: str, actual: str) -> bool:
            item = Item("danggeun", "1", "t", "1원", "l", "k", location=actual)
            return SearchKeyword("k", location=wanted).matches_location(item)

        self.assertTrue(match("서울특별시 강남구 역삼동", "역삼동"))
        self.assertTrue(match("역삼동-6035", "역삼동"))
        self.assertTrue(match("역삼동", "역삼1동"))
        self.assertTrue(match("행당동", "행당제1동"))
        self.assertTrue(match("홍제동", "홍제1동"))
        self.assertFalse(match("역삼1동", "역삼동"))
        self.assertFalse(match("역삼동", "서초동"))


CAFE = "https://cafe.naver.com/joonggonara"
SNIPPET = (
    "5장 이미지 더보기 〉 상품 정보 <mark>아이폰 15</mark> 프로 512 중고51만 680,000원 시세조회 "
    "결제 혜택 N KB국민카드 12개월 5.5% 특별 할부 수수료 페이코 1% 즉시 할인(최대 2만원) "
    "상품 상태 중고, 구성품 없음 거래 방법 직거래 거래 희망지역 {loc} "
    "판매자 정보 전설의밥순이 상품 더보기 〉 채팅하기 구매하기"
)


class JoonggonaraSearchTest(unittest.TestCase):
    def test_search_is_sorted_by_date(self):
        url = build_joonggonara_search_url("아이폰 15")
        self.assertIn("st=date", url)
        self.assertNotIn("articlec", url)

    def test_snippet_fills_price_location_seller_and_thumbnail(self):
        html = (
            f'<a href="{CAFE}/1?art=x"><img src="https://search.pstatic.net/a.jpg"><span>5</span></a>'
            f'<a href="{CAFE}/1?art=x"><mark>아이폰 15</mark> 프로 512</a>'
            f'<a href="{CAFE}/1?art=x">{SNIPPET.format(loc="운정5동")}</a>'
            f'<a href="{CAFE}/2?art=x"><mark>아이폰 15</mark> 케이스</a>'
            f'<a href="{CAFE}/2?art=x">{SNIPPET.format(loc="-")}</a>'
        )
        first, second = parse_joonggonara_search_items(html, "아이폰 15")
        self.assertEqual(first.price, "680,000원")
        self.assertEqual(first.location, "운정5동")
        self.assertEqual(first.seller, "전설의밥순이")
        self.assertEqual(first.thumbnail, "https://search.pstatic.net/a.jpg")
        self.assertIsNone(second.location)

    def test_badge_becomes_status_and_body_only_matches_are_dropped(self):
        html = (
            f'<a href="{CAFE}/1"><span class="ico_badge type_soldout">완료</span><mark>아이폰15</mark> pro</a>'
            f'<a href="{CAFE}/2">캐논 EOS M50 렌즈 세트</a>'
            f'<a href="{CAFE}/2"><mark>아이폰</mark> 17로 기변하여 카메라 판매</a>'
            f'<a href="{CAFE}/3">15 프로 팝니다</a>'
        )
        items = parse_joonggonara_search_items(html, "아이폰 15")
        self.assertEqual([item.article_id for item in items], ["1", "3"])
        self.assertEqual(items[0].title, "아이폰15 pro")
        self.assertEqual(items[0].sale_status, "sold")
        self.assertIsNone(items[1].sale_status)

    def test_block_saved_with_link_text_still_applies(self):
        engine = object.__new__(MonitorEngine)
        item = Item("joonggonara", "1", "t", "1원", "l", "k", seller="전설의밥순이")
        saved = {("전설의밥순이 상품 더보기 〉", "joonggonara")}
        self.assertTrue(engine._item_is_blocked(item, saved))
        item.seller = "다른사람"
        self.assertFalse(engine._item_is_blocked(item, saved))

    def test_detail_seller_drops_link_text(self):
        parsed = parse_joonggonara_detail_text(
            "아이폰 15프로맥스 256\n720,000원\n판매자 정보\t전설의밥순이 상품 더보기 〉"
        )
        self.assertEqual(parsed["seller"], "전설의밥순이")


class BunjangSearchTest(unittest.TestCase):
    def test_paid_ad_link_is_dropped_without_label(self):
        html = (
            '<a href="/products/1?ref_source=sa"><div>10,000원</div><div>아이폰 광고</div></a>'
            '<a href="/products/2?imp_id=a&ref_source=care"><div>20,000원</div><div>아이폰 케이스</div></a>'
        )
        items, metrics = parse_bunjang_search_items(parse_html_snapshot(html), "k")
        self.assertEqual(
            [item.link for item in items], ["https://m.bunjang.co.kr/products/2"]
        )
        self.assertEqual(metrics["drop_reason_count"], {"ad": 1})


class TrackingUrlTest(unittest.TestCase):
    def test_changed_token_does_not_touch_updated_at(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = DatabaseManager(os.path.join(tmp, "t.db"))
            try:

                def add(token: str):
                    return db.add_listing(
                        Item(
                            "joonggonara",
                            "1",
                            "아이폰 15",
                            "10,000원",
                            f"{CAFE}/1?art={token}&tc=naver_search",
                            "아이폰",
                        )
                    )

                _, _, listing_id = add("one")
                with db.lock:
                    db.conn.execute(
                        "UPDATE listings SET updated_at = '2020-01-01 00:00:00'"
                    )
                    db.conn.commit()
                add("two")
                assert listing_id is not None
                row = db.get_listing_by_id(listing_id)
                assert row is not None
                self.assertEqual(row["updated_at"], "2020-01-01 00:00:00")
                self.assertEqual(row["normalized_url"], f"{CAFE}/1")
                self.assertIn("art=two", row["url"])
            finally:
                db.close()


if __name__ == "__main__":
    unittest.main()
