import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor

from db import DatabaseManager
from models import AppSettings, Item, SearchKeyword
from monitor_engine import MonitorEngine


class _SettingsWrapper:
    def __init__(self, **overrides):
        settings = AppSettings(
            notifications_enabled=overrides.pop("notifications_enabled", True),
            metadata_enrichment_enabled=overrides.pop(
                "metadata_enrichment_enabled", False
            ),
        )
        for key, value in overrides.items():
            setattr(settings, key, value)
        self.settings = settings


class _FakeScraper:
    def __init__(self, items=None, enrich_callback=None):
        self.items = list(items or [])
        self.calls = 0
        self.enrich_calls = 0
        self.enrich_callback = enrich_callback

    def safe_search(self, keyword: str, location: str | None = None):
        self.calls += 1
        self.last_keyword = keyword
        self.last_location = location
        return list(self.items)

    def enrich_item(self, item: Item) -> Item:
        self.enrich_calls += 1
        if self.enrich_callback is not None:
            return self.enrich_callback(item)
        return Item(
            platform=item.platform,
            article_id=item.article_id,
            title=item.title,
            price=item.price,
            link=item.link,
            keyword=item.keyword,
            thumbnail=item.thumbnail,
            seller=item.seller or f"seller-{item.article_id}",
            location=item.location or "Seoul",
            sale_status=item.sale_status,
            price_numeric=item.price_numeric,
        )

    def is_healthy(self):
        return True

    def close(self):
        return None


class _AsyncFakeScraper:
    def __init__(self, items=None, enrich_callback=None):
        self.items = list(items or [])
        self.calls = 0
        self.enrich_calls = 0
        self.enrich_callback = enrich_callback
        self.start_calls = 0
        self.close_calls = 0
        self.safe_calls = 0

    async def start(self):
        self.start_calls += 1

    async def search(self, keyword: str, location: str | None = None):
        _ = (keyword, location)
        self.calls += 1
        return list(self.items)

    def safe_search(self, keyword: str, location: str | None = None):
        _ = (keyword, location)
        self.safe_calls += 1
        return list(self.items)

    def enrich_item(self, item: Item) -> Item:
        self.enrich_calls += 1
        if self.enrich_callback is not None:
            return self.enrich_callback(item)
        return Item(
            platform=item.platform,
            article_id=item.article_id,
            title=item.title,
            price=item.price,
            link=item.link,
            keyword=item.keyword,
            thumbnail=item.thumbnail,
            seller=item.seller or f"seller-{item.article_id}",
            location=item.location or "Seoul",
            sale_status=item.sale_status,
            price_numeric=item.price_numeric,
        )

    async def enrich_item_async(self, item: Item) -> Item:
        return self.enrich_item(item)

    async def close(self):
        self.close_calls += 1

    def is_healthy(self):
        return True


class TestMonitorEngineBehaviors(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp.name, "test.db")
        self.db = DatabaseManager(self.db_path)

    async def asyncTearDown(self):
        try:
            self.db.close()
        finally:
            self.tmp.cleanup()

    async def _make_engine(self, **settings_overrides) -> MonitorEngine:
        engine = MonitorEngine(_SettingsWrapper(**settings_overrides), db=self.db)
        engine._executor = ThreadPoolExecutor(max_workers=2)

        async def _always_ready(platform: str, use_fallback: bool = False):
            _ = (platform, use_fallback)
            return True

        engine._ensure_scraper = _always_ready
        return engine

    async def test_first_run_skips_new_and_price_change_notifications(self):
        existing = Item(
            platform="danggeun",
            article_id="a1",
            title="existing item",
            price="10,000원",
            link="https://example.com/a1",
            keyword="test",
        )
        self.db.add_listing(existing)

        changed = Item(
            platform="danggeun",
            article_id="a1",
            title="existing item",
            price="9,000원",
            link="https://example.com/a1",
            keyword="test",
        )
        new_item = Item(
            platform="danggeun",
            article_id="a2",
            title="new item",
            price="20,000원",
            link="https://example.com/a2",
            keyword="test",
        )

        engine = await self._make_engine(notifications_enabled=True)
        scraper = _FakeScraper(items=[changed, new_item])
        engine.primary_scrapers["danggeun"] = scraper
        engine.primary_scraper_kind["danggeun"] = "playwright"
        engine.is_first_run = True

        send_calls = []

        async def _capture(*args, **kwargs):
            send_calls.append((args, kwargs))

        engine.send_notifications = _capture

        kw = SearchKeyword(keyword="test", platforms=["danggeun"])
        new_count = await engine.search_keyword(kw, blocked_set=set())
        self.assertEqual(new_count, 1)
        self.assertEqual(send_calls, [])

        if engine._executor is not None:
            engine._executor.shutdown(wait=True, cancel_futures=True)

    async def test_metadata_enrichment_is_limited_to_ten_items(self):
        engine = await self._make_engine(
            notifications_enabled=False, metadata_enrichment_enabled=True
        )
        items = [
            Item(
                platform="danggeun",
                article_id=f"a{i}",
                title=f"item number {i}",
                price=f"{10_000 + i:,}원",
                link=f"https://example.com/a{i}",
                keyword="test",
            )
            for i in range(12)
        ]
        scraper = _FakeScraper(items=items)
        engine.primary_scrapers["danggeun"] = scraper
        engine.primary_scraper_kind["danggeun"] = "playwright"

        kw = SearchKeyword(keyword="test", platforms=["danggeun"])
        new_count = await engine.search_keyword(kw, blocked_set=set())
        self.assertEqual(new_count, 12)
        self.assertEqual(scraper.enrich_calls, 10)

        with self.db.lock:
            cur = self.db.conn.cursor()
            cur.execute(
                "SELECT COUNT(*) AS count FROM listings WHERE seller IS NOT NULL"
            )
            enriched_count = cur.fetchone()["count"]
        self.assertEqual(enriched_count, 10)

        if engine._executor is not None:
            engine._executor.shutdown(wait=True, cancel_futures=True)

    async def test_prefilter_enrichment_recovers_items_for_location_filter(self):
        engine = await self._make_engine(
            notifications_enabled=False, metadata_enrichment_enabled=True
        )
        base_item = Item(
            platform="danggeun",
            article_id="loc-1",
            title="강남 아이폰",
            price="100,000원",
            link="https://example.com/loc-1",
            keyword="아이폰",
            location=None,
        )

        def _enrich(item: Item) -> Item:
            return Item(
                platform=item.platform,
                article_id=item.article_id,
                title=item.title,
                price=item.price,
                link=item.link,
                keyword=item.keyword,
                thumbnail=item.thumbnail,
                seller=item.seller or "seller-loc-1",
                location="서울 강남구",
                sale_status=item.sale_status,
                price_numeric=item.price_numeric,
            )

        scraper = _FakeScraper(items=[base_item], enrich_callback=_enrich)
        engine.primary_scrapers["danggeun"] = scraper
        engine.primary_scraper_kind["danggeun"] = "playwright"

        kw = SearchKeyword(keyword="아이폰", location="강남", platforms=["danggeun"])
        new_count = await engine.search_keyword(kw, blocked_set=set())

        self.assertEqual(new_count, 1)
        self.assertEqual(scraper.enrich_calls, 1)
        listing = self.db.get_listing("danggeun", "loc-1")
        assert listing is not None
        self.assertEqual(listing["location"], "서울 강남구")

        if engine._executor is not None:
            engine._executor.shutdown(wait=True, cancel_futures=True)

    async def test_prefilter_enrichment_applies_blocked_seller_before_insert(self):
        engine = await self._make_engine(
            notifications_enabled=False, metadata_enrichment_enabled=True
        )
        base_item = Item(
            platform="danggeun",
            article_id="seller-1",
            title="테스트 아이폰",
            price="100,000원",
            link="https://example.com/seller-1",
            keyword="아이폰",
            seller=None,
        )

        def _enrich(item: Item) -> Item:
            return Item(
                platform=item.platform,
                article_id=item.article_id,
                title=item.title,
                price=item.price,
                link=item.link,
                keyword=item.keyword,
                thumbnail=item.thumbnail,
                seller="blocked-seller",
                location=item.location,
                sale_status=item.sale_status,
                price_numeric=item.price_numeric,
            )

        scraper = _FakeScraper(items=[base_item], enrich_callback=_enrich)
        engine.primary_scrapers["danggeun"] = scraper
        engine.primary_scraper_kind["danggeun"] = "playwright"

        kw = SearchKeyword(keyword="아이폰", platforms=["danggeun"])
        blocked = {("blocked-seller", "danggeun")}
        new_count = await engine.search_keyword(kw, blocked_set=blocked)

        self.assertEqual(new_count, 0)
        self.assertEqual(scraper.enrich_calls, 1)
        self.assertIsNone(self.db.get_listing("danggeun", "seller-1"))

        if engine._executor is not None:
            engine._executor.shutdown(wait=True, cancel_futures=True)

    async def test_danggeun_location_warning_is_emitted_once_per_cycle(self):
        engine = await self._make_engine(
            notifications_enabled=False, metadata_enrichment_enabled=False
        )
        engine.settings.settings.keywords = [
            SearchKeyword(keyword="아이폰", location="강남", platforms=["danggeun"]),
            SearchKeyword(keyword="아이폰", location="강남", platforms=["danggeun"]),
        ]
        engine._cycle_platform_raw_counts = {
            p: 0 for p in ("danggeun", "bunjang", "joonggonara")
        }
        engine._cycle_platform_attempts = {
            p: 0 for p in ("danggeun", "bunjang", "joonggonara")
        }
        engine._cycle_fallback_counts = {
            p: 0 for p in ("danggeun", "bunjang", "joonggonara")
        }
        engine._cycle_danggeun_location_warning_keys = set()

        scraper = _FakeScraper(items=[])
        engine.primary_scrapers["danggeun"] = scraper
        engine.primary_scraper_kind["danggeun"] = "playwright"

        statuses: list[str] = []
        engine.on_status_update = statuses.append

        await engine.search_keyword(
            engine.settings.settings.keywords[0], blocked_set=set()
        )
        await engine.search_keyword(
            engine.settings.settings.keywords[1], blocked_set=set()
        )

        warning_count = statuses.count(MonitorEngine.DANGGEUN_LOCATION_WARNING)
        self.assertEqual(warning_count, 1)
        self.assertEqual(scraper.last_location, "강남")

        if engine._executor is not None:
            engine._executor.shutdown(wait=True, cancel_futures=True)

    async def test_danggeun_search_uses_settings_region_when_keyword_has_none(self):
        engine = await self._make_engine(
            notifications_enabled=False, metadata_enrichment_enabled=False
        )
        engine.settings.settings.danggeun_region = "역삼동"
        engine._cycle_platform_raw_counts = {
            p: 0 for p in ("danggeun", "bunjang", "joonggonara")
        }
        engine._cycle_platform_attempts = {
            p: 0 for p in ("danggeun", "bunjang", "joonggonara")
        }
        engine._cycle_fallback_counts = {
            p: 0 for p in ("danggeun", "bunjang", "joonggonara")
        }
        engine._cycle_danggeun_location_warning_keys = set()

        danggeun = _FakeScraper(items=[])
        bunjang = _FakeScraper(items=[])
        engine.primary_scrapers["danggeun"] = danggeun
        engine.primary_scrapers["bunjang"] = bunjang
        engine.primary_scraper_kind["danggeun"] = "playwright"
        engine.primary_scraper_kind["bunjang"] = "playwright"

        kw = SearchKeyword(keyword="아이폰", platforms=["danggeun", "bunjang"])
        await engine.search_keyword(kw, blocked_set=set())

        self.assertEqual(danggeun.last_location, "역삼동")
        self.assertIsNone(bunjang.last_location)

        if engine._executor is not None:
            engine._executor.shutdown(wait=True, cancel_futures=True)

    async def test_conditional_prefilter_enrichment_runs_when_global_enrichment_disabled(
        self,
    ):
        engine = await self._make_engine(
            notifications_enabled=False,
            metadata_enrichment_enabled=False,
            conditional_metadata_enrichment_enabled=True,
        )
        base_item = Item(
            platform="danggeun",
            article_id="conditional-loc-1",
            title="강남 아이폰",
            price="100,000원",
            link="https://example.com/conditional-loc-1",
            keyword="아이폰",
            location=None,
        )

        def _enrich(item: Item) -> Item:
            return Item(
                platform=item.platform,
                article_id=item.article_id,
                title=item.title,
                price=item.price,
                link=item.link,
                keyword=item.keyword,
                seller="conditional-seller",
                location="서울 강남구",
            )

        scraper = _FakeScraper(items=[base_item], enrich_callback=_enrich)
        engine.primary_scrapers["danggeun"] = scraper
        engine.primary_scraper_kind["danggeun"] = "playwright"

        new_count = await engine.search_keyword(
            SearchKeyword(keyword="아이폰", location="강남", platforms=["danggeun"])
        )

        self.assertEqual(new_count, 1)
        self.assertEqual(scraper.enrich_calls, 1)

        if engine._executor is not None:
            engine._executor.shutdown(wait=True, cancel_futures=True)

    async def test_async_scraper_search_and_enrich_are_awaited_without_safe_search(
        self,
    ):
        engine = await self._make_engine(
            notifications_enabled=False, metadata_enrichment_enabled=True
        )
        item = Item(
            platform="danggeun",
            article_id="async-1",
            title="비동기 아이폰",
            price="100,000원",
            link="https://example.com/async-1",
            keyword="아이폰",
        )
        scraper = _AsyncFakeScraper(items=[item])
        engine.primary_scrapers["danggeun"] = scraper
        engine.primary_scraper_kind["danggeun"] = "playwright"

        kw = SearchKeyword(keyword="아이폰", platforms=["danggeun"])
        new_count = await engine.search_keyword(kw, blocked_set=set())

        self.assertEqual(new_count, 1)
        self.assertEqual(scraper.calls, 1)
        self.assertEqual(scraper.safe_calls, 0)
        self.assertEqual(scraper.enrich_calls, 1)

        if engine._executor is not None:
            engine._executor.shutdown(wait=True, cancel_futures=True)

    async def test_malformed_primary_results_trigger_fallback(self):
        engine = await self._make_engine(notifications_enabled=False)
        primary = _FakeScraper(
            items=[
                Item(
                    platform="bunjang",
                    article_id=f"bad-{i}",
                    title=f"{10_000 + i:,}원",
                    price=f"{10_000 + i:,}원",
                    link=f"https://m.bunjang.co.kr/products/bad{i}",
                    keyword="아이폰",
                )
                for i in range(3)
            ]
        )
        fallback = _FakeScraper(
            items=[
                Item(
                    platform="bunjang",
                    article_id="good-1",
                    title="아이폰 12 128GB",
                    price="250,000원",
                    link="https://m.bunjang.co.kr/products/407890722",
                    keyword="아이폰",
                )
            ]
        )
        engine.primary_scrapers["bunjang"] = primary
        engine.primary_scraper_kind["bunjang"] = "playwright"
        engine.fallback_scrapers["bunjang"] = fallback
        engine.fallback_scraper_kind["bunjang"] = "selenium"

        new_count = await engine.search_keyword(
            SearchKeyword(keyword="아이폰", platforms=["bunjang"])
        )

        self.assertEqual(new_count, 1)
        self.assertEqual(primary.calls, 1)
        self.assertEqual(fallback.calls, 1)

        if engine._executor is not None:
            engine._executor.shutdown(wait=True, cancel_futures=True)

    async def test_sold_price_change_does_not_notify(self):
        existing = Item(
            platform="danggeun",
            article_id="s1",
            title="test phone",
            price="10,000원",
            link="https://example.com/s1",
            keyword="test",
        )
        self.db.add_listing(existing)

        engine = await self._make_engine(notifications_enabled=True)
        scraper = _FakeScraper(items=[existing])
        engine.primary_scrapers["danggeun"] = scraper
        engine.primary_scraper_kind["danggeun"] = "playwright"
        kw = SearchKeyword(keyword="test", platforms=["danggeun"])
        await engine.search_keyword(kw, blocked_set=set())  # baseline
        engine.is_first_run = False

        changed = Item(
            platform="danggeun",
            article_id="s1",
            title="test phone",
            price="9,000원",
            link="https://example.com/s1",
            keyword="test",
            sale_status="sold",
        )
        scraper.items = [changed]
        send_calls = []

        async def _capture(*args, **kwargs):
            send_calls.append((args, kwargs))

        engine.send_notifications = _capture
        await engine.search_keyword(kw, blocked_set=set())

        self.assertEqual(send_calls, [])
        with self.db.lock:
            cur = self.db.conn.cursor()
            cur.execute("SELECT COUNT(*) AS c FROM sale_status_history")
            self.assertGreater(cur.fetchone()["c"], 0)

        if engine._executor is not None:
            engine._executor.shutdown(wait=True, cancel_futures=True)

    async def test_burst_overflow_records_skip_telemetry(self):
        engine = await self._make_engine(notifications_enabled=True)
        seed = Item(
            platform="danggeun",
            article_id="seed-0",
            title="seed item",
            price="50,000원",
            link="https://example.com/seed-0",
            keyword="test",
        )
        scraper = _FakeScraper(items=[seed])
        engine.primary_scrapers["danggeun"] = scraper
        engine.primary_scraper_kind["danggeun"] = "playwright"
        kw = SearchKeyword(keyword="test", platforms=["danggeun"])
        await engine.search_keyword(kw, blocked_set=set())  # baseline
        engine.is_first_run = False

        overflow = engine.NOTIFICATION_BURST_LIMIT + 1
        scraper.items = [
            Item(
                platform="danggeun",
                article_id=f"b{i}",
                title=f"burst item number {i}",
                price=f"{100_000 + i:,}원",
                link=f"https://example.com/b{i}",
                keyword="test",
            )
            for i in range(overflow)
        ]
        send_calls = []

        async def _capture(*args, **kwargs):
            send_calls.append((args, kwargs))

        engine.send_notifications = _capture
        await engine.search_keyword(kw, blocked_set=set())

        self.assertEqual(len(send_calls), engine.NOTIFICATION_BURST_LIMIT)
        with self.db.lock:
            cur = self.db.conn.cursor()
            cur.execute(
                "SELECT COUNT(*) AS c FROM notification_delivery_log "
                "WHERE status = 'skipped_burst_limit'"
            )
            self.assertEqual(cur.fetchone()["c"], 1)

        if engine._executor is not None:
            engine._executor.shutdown(wait=True, cancel_futures=True)


if __name__ == "__main__":
    unittest.main()
