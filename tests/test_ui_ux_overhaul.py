"""UI/UX 개선(specs/002-ui-ux-overhaul) 회귀 테스트. 네트워크를 쓰지 않는다."""

import os
import shutil
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from db import DatabaseManager
from gui.market_format import (
    MIN_MARKET_SAMPLE,
    local_day_range_to_db,
    market_diff_label,
    market_diff_percent,
    market_sentences,
    parse_db_time,
    relative_time,
)
from models import Item, SearchKeyword, ThemeMode


def _item(article: str, title: str, price: str, **extra) -> Item:
    values = {"platform": "danggeun", "keyword": "맥북", **extra}
    return Item(
        article_id=article,
        title=title,
        price=price,
        link=f"https://example.com/{article}",
        **values,
    )


class MarketFormatTest(unittest.TestCase):
    def test_db_time_is_utc(self):
        parsed = parse_db_time("2026-12-24 08:54:00")
        assert parsed is not None
        self.assertEqual(
            parsed.astimezone(timezone.utc),
            datetime(2026, 12, 24, 8, 54, tzinfo=timezone.utc),
        )
        self.assertIsNone(parse_db_time("엉뚱한 값"))

    def test_relative_time(self):
        now = datetime.now().astimezone().replace(hour=15, minute=0)

        def stamp(**delta) -> str:
            moment = (now - timedelta(**delta)).astimezone(timezone.utc)
            return moment.strftime("%Y-%m-%d %H:%M:%S")

        self.assertEqual(relative_time(stamp(seconds=5), now), "방금")
        self.assertEqual(relative_time(stamp(minutes=5), now), "5분 전")
        self.assertEqual(relative_time(stamp(hours=3), now), "3시간 전")
        self.assertTrue(relative_time(stamp(days=1), now).startswith("어제 "))
        self.assertEqual(relative_time(stamp(days=3), now), "3일 전")
        self.assertEqual(relative_time(None), "-")

    def test_day_range_includes_whole_last_day(self):
        day = date(2026, 12, 24)
        first, last = (parse_db_time(v) for v in local_day_range_to_db(day, day))
        assert first is not None and last is not None
        self.assertEqual((first.date(), first.hour), (day, 0))
        self.assertEqual((last.date(), last.hour, last.minute), (day, 23, 59))

    def test_market_position_needs_enough_samples(self):
        summary = {"count": MIN_MARKET_SAMPLE, "median": 100, "low": 90, "high": 110}
        self.assertEqual(market_diff_percent(80, summary), -20)
        self.assertEqual(market_diff_label(-20), "20% 낮음")
        self.assertEqual(market_diff_label(2), "비슷")
        few = {**summary, "count": MIN_MARKET_SAMPLE - 1}
        self.assertIsNone(market_diff_percent(80, few))
        self.assertIn("부족", market_sentences(80, "맥북", few)[0])
        self.assertIsNone(market_diff_percent(0, summary))
        self.assertIn("부품", market_sentences(30, "맥북", summary)[0])


class _TempDbTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="umn_ui_test_")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.db_path = os.path.join(self.tmp, "test.db")
        self.db = DatabaseManager(self.db_path)
        self.addCleanup(self.db.close)

    def add(self, *args, **extra) -> int:
        listing_id = self.db.add_listing(_item(*args, **extra))[2]
        assert listing_id is not None
        return listing_id


class MarketQueryTest(_TempDbTest):
    def titles(self, **filters) -> list[str]:
        rows = self.db.search_market_listings(**filters)
        count_filters = {k: v for k, v in filters.items() if k != "sort"}
        self.assertEqual(len(rows), self.db.count_market_listings(**count_filters))
        return [row["title"] for row in rows]

    def test_every_word_must_match_in_any_position(self):
        self.add("1", "맥북 에어 M2", "900,000원")
        self.add("2", "맥북 프로 M1", "800,000원")
        self.assertEqual(self.titles(search="맥북 m2"), ["맥북 에어 M2"])
        self.assertEqual(self.titles(search="  "), ["맥북 프로 M1", "맥북 에어 M2"])

    def test_wildcards_are_literal(self):
        self.add("1", "배터리 98% 맥북", "900,000원")
        self.add("2", "배터리 980 맥북", "800,000원")
        self.assertEqual(self.titles(search="98%"), ["배터리 98% 맥북"])
        self.assertEqual(self.titles(search="_"), [])

    def test_unknown_price_sorts_last_both_ways(self):
        self.add("1", "비쌈", "900,000원")
        self.add("2", "문의", "가격문의")
        self.add("3", "쌈", "100,000원")
        self.assertEqual(self.titles(sort="price_asc"), ["쌈", "비쌈", "문의"])
        self.assertEqual(self.titles(sort="price_desc"), ["비쌈", "쌈", "문의"])

    def test_price_drop_uses_latest_change_only(self):
        self.add("1", "내림", "900,000원")
        self.add("1", "내림", "800,000원")
        self.add("2", "내렸다 올림", "900,000원")
        self.add("2", "내렸다 올림", "800,000원")
        self.add("2", "내렸다 올림", "950,000원")
        self.assertEqual(self.titles(price_drop_only=True), ["내림"])
        exported = self.db.get_listings_for_export(
            price_drop_only=True, keyword="맥북", search="내림"
        )
        self.assertEqual([row["title"] for row in exported], ["내림"])

    def test_summary_is_median_and_refreshes_after_write(self):
        for index, price in enumerate((100, 200, 300, 400, 99_000)):
            self.add(str(index), "맥북", f"{price * 1000:,}원")
        summary = self.db.get_market_price_summary()["맥북"]
        self.assertEqual((summary["count"], summary["median"]), (5, 300_000))
        self.add("9", "맥북", "300,000원")
        self.assertEqual(self.db.get_market_price_summary()["맥북"]["count"], 6)

    def test_favorites_carry_listing_id(self):
        listing_id = self.add("1", "맥북", "700,000원")
        self.db.add_favorite(listing_id, target_price=800_000)
        self.assertEqual(self.db.get_favorites()[0]["listing_id"], listing_id)
        self.assertEqual(self.db.count_target_reached_favorites(), 1)


class ModelParsingTest(unittest.TestCase):
    """실제 검색 결과에 나온 제목 형식."""

    def test_titles(self):
        from storage.market_model import parse_model

        cases = {
            "아이폰15 옐로우 256기가": ("아이폰 15", "256GB"),
            "애플 아이폰 15 블랙 128": ("아이폰 15", "128GB"),
            "아이폰15플러스 256기가": ("아이폰 15 플러스", "256GB"),
            "아이폰 15Pro 256GB 네추럴티타늄": ("아이폰 15 프로", "256GB"),
            "S급 아이폰 15pro256GB 블랙 (배터리91%)": ("아이폰 15 프로", "256GB"),
            "아이폰15프로맥스 256GB 깨끗!": ("아이폰 15 프로 맥스", "256GB"),
            "아이폰15 배터리100% 판매합니다": ("아이폰 15", None),
            "특가 아이폰17에어 한정판매 프로/13/14/15/16": (None, None),
            "맥북에어 m4 16GB 512GB 팝니다(+애케플)": ("맥북 에어 M4", "512GB"),
            "애플 맥북에어 15 m5 실버 10코어 512gb/16gb": ("맥북 에어 M5", "512GB"),
            "맥북에어 M5 13인치 16GB 1TB 풀박스": ("맥북 에어 M5", "1TB"),
            "애플 맥북에어 M1(2020)": ("맥북 에어 M1", None),
            "맥북 프로 14 M3 Pro 18GB 512GB": ("맥북 프로 M3 프로", "512GB"),
            "2015년형 맥북에어 13인치 판매합니다": ("맥북 에어 2015년형", None),
            "애플 맥북 에어 13 실버": (None, None),
            "갤럭시 S24 울트라 256GB": ("갤럭시 S24 울트라", "256GB"),
            "갤럭시 Z플립5 512": ("갤럭시 플립5", "512GB"),
            "아이패드 에어 5세대 64GB": ("아이패드 에어 5세대", "64GB"),
            "에어팟 프로 2세대 C타입": ("에어팟 프로 2세대", None),
            "닌텐도 스위치 OLED 화이트": ("스위치 OLED", None),
            "허먼밀러 에어론 B사이즈 128만원": (None, None),
        }
        for title, expected in cases.items():
            with self.subTest(title=title):
                self.assertEqual(tuple(parse_model(title)), expected)


class ModelReferenceTest(_TempDbTest):
    def setUp(self):
        super().setUp()
        for index in range(5):
            self.add(f"a{index}", f"맥북 에어 M1 256GB {index}", "500,000원")
            self.add(f"b{index}", f"맥북 에어 M4 256GB {index}", "1,300,000원")
        self.add("c", "맥북 에어 M4 512GB", "1,600,000원")
        self.add("d", "맥북 에어 2010년형", "50,000원")
        self.add("e", "맥북 에어 M4 삽니다", "10,000원")

    def test_compares_same_model_then_same_storage(self):
        reference = self.db.get_market_reference("맥북에어 m1 256", "맥북")
        assert reference is not None
        self.assertEqual(
            (reference["label"], reference["median"], reference["count"]),
            ("맥북 에어 M1 256GB", 500_000, 5),
        )
        # 512GB는 1건뿐이라 모델 시세로 넓힌다. '삽니다' 글은 표본에서 빠진다.
        wider = self.db.get_market_reference("맥북 에어 M4 512GB", "맥북")
        assert wider is not None
        self.assertEqual((wider["label"], wider["count"]), ("맥북 에어 M4", 6))

    def test_never_falls_back_to_other_models(self):
        rare = self.db.get_market_reference("맥북 에어 2010년형", "맥북")
        self.assertIsNone(market_diff_percent(50_000, rare))
        unknown = self.db.get_market_reference("맥북 에어 실버", "맥북")
        self.assertIsNone(market_diff_percent(170_000, unknown))
        self.assertIn("모델을 알 수 없어", market_sentences(1, "맥북", unknown)[0])

    def test_keyword_without_models_uses_keyword_price(self):
        for index in range(5):
            self.add(f"z{index}", "허먼밀러 에어론", "900,000원", keyword="에어론")
        reference = self.db.get_market_reference("에어론 B사이즈", "에어론")
        self.assertEqual(market_diff_percent(450_000, reference), -50)

    def test_breakdown_lists_models_under_keyword(self):
        self.assertEqual(
            list(self.db.get_market_price_breakdown()),
            ["맥북", "맥북 › 맥북 에어 M4", "맥북 › 맥북 에어 M1"],
        )


class ThumbnailTest(unittest.TestCase):
    def test_only_known_https_hosts(self):
        from gui.thumbnails import thumbnail_url

        self.assertEqual(
            thumbnail_url(
                "https://img.kr.gcp-karroter.net/a.webp?q=95&s=1440x1440&t=inside", 96
            ),
            "https://img.kr.gcp-karroter.net/a.webp?q=95&s=96x96&t=inside",
        )
        self.assertEqual(
            thumbnail_url("https://media.bunjang.co.kr/p/1_w360.jpg?crop=0", 96),
            "https://media.bunjang.co.kr/p/1_w180.jpg?crop=0",
        )
        for bad in (
            None,
            {"url": "x"},
            "",
            "file:///C:/a.png",
            "http://media.bunjang.co.kr/a.jpg",
            "https://bunjang.co.kr.evil.com/a.jpg",
            "https://evilbunjang.co.kr/a.jpg",
            "https://media.bunjang.co.kr:8443/a.jpg",
            "https://media.bunjang.co.kr@evil.com/a.jpg",
            "https://media.bunjang.co.kr:bad/a.jpg",
            "https://127.0.0.1/a.jpg",
        ):
            with self.subTest(url=bad):
                self.assertIsNone(thumbnail_url(bad, 96))

    def test_loads_once_and_remembers_failure(self):
        from PySide6.QtGui import QImage
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication

        from gui.thumbnails import ThumbnailLoader

        app = QApplication.instance() or QApplication([])
        self.assertIsNotNone(app)
        calls: list[str] = []

        def fetch(url: str) -> QImage:
            calls.append(url)
            if url == "bad":
                raise OSError("boom")
            image = QImage(4, 4, QImage.Format.Format_RGB32)
            image.fill(0)
            return image

        loader = ThumbnailLoader(fetch=fetch)
        self.addCleanup(loader.shutdown)
        for _ in range(2):
            loader.get("good")
            loader.get("bad")
        for _ in range(100):
            if loader.get("good") is not None and loader.has_failed("bad"):
                break
            QTest.qWait(20)
        self.assertIsNotNone(loader.get("good"))
        self.assertTrue(loader.has_failed("bad"))
        self.assertIsNone(loader.get("bad"))
        self.assertEqual(sorted(calls), ["bad", "good"])


class MainWindowFlowTest(_TempDbTest):
    def setUp(self):
        super().setUp()
        from PySide6.QtWidgets import QApplication

        from gui.main_window import MainWindow
        from settings_manager import SettingsManager

        self.app = QApplication.instance() or QApplication([])
        prices = (900, 850, 800, 880, 300, 920)
        self.ids = [
            self.add(str(i), f"맥북 에어 M2 {i}번", f"{price},000원")
            for i, price in enumerate(prices)
        ]
        self.db.add_favorite(self.ids[0], notes="메모", target_price=1_000_000)
        self.db.add_favorite(self.ids[4])
        manager = SettingsManager(settings_path=os.path.join(self.tmp, "settings.json"))
        manager.settings.db_path = self.db_path
        manager.settings.auto_backup_enabled = False
        manager.settings.auto_check_update = False
        manager.settings.keywords = [
            SearchKeyword("맥북", custom_interval=15, group_name="노트북")
        ]
        self.manager = manager
        self.window = MainWindow(settings_manager=manager)
        self.addCleanup(self._close_window)
        self.window.show()

    def _close_window(self):
        self.window.tray_icon.hide()
        self.window._is_quitting = True
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()

    def test_saved_data_is_visible_without_monitoring(self):
        from PySide6.QtTest import QTest

        QTest.qWait(300)
        self.assertEqual(self.window.monitor_page.recent_table.rowCount(), 6)
        self.assertEqual(self.window.listings_widget.table.rowCount(), 6)
        self.assertEqual(self.window.favorites_widget.table.rowCount(), 2)
        self.assertEqual(self.window.stats_widget.total_card.value_label.text(), "6")

    def test_home_row_opens_detail_with_market_position(self):
        self.window.monitor_page.listing_requested.emit(self.ids[4])
        widget = self.window.listings_widget
        self.assertIs(
            self.window.stackedWidget.currentWidget(), self.window.listings_page
        )
        self.assertEqual(widget.detail.listing_id, self.ids[4])
        self.assertIn("낮습니다", widget.detail.market_label.text())

    def test_selection_survives_refresh_and_filters_reset(self):
        widget = self.window.listings_widget
        widget.show_listing(self.ids[2])
        self.add("new", "맥북 새 매물", "890,000원")
        widget.refresh_listings(force=True)
        self.assertEqual(widget._selected_ids(), [self.ids[2]])
        self.assertEqual(widget.detail.listing_id, self.ids[2])

        widget.apply_filters(search="없는 물건")
        self.assertEqual(widget.total_count, 0)
        self.assertFalse(widget.no_match_state.isHidden())
        self.assertTrue(widget.empty_state.isHidden())
        widget.reset_filters()
        self.assertEqual(widget.total_count, 7)

    def test_favorite_toggle_reaches_favorites_page(self):
        widget = self.window.listings_widget
        widget.show_listing(self.ids[1])
        widget._toggle_detail_favorite()
        self.assertTrue(self.db.is_favorite(self.ids[1]))
        self.window.switchTo(self.window.favorites_page)
        self.assertEqual(self.window.favorites_widget.table.rowCount(), 3)

    def test_favorites_sort_by_number_and_keep_rows_together(self):
        from PySide6.QtCore import Qt

        widget = self.window.favorites_widget
        widget.table.sortItems(2, Qt.SortOrder.AscendingOrder)
        widget.refresh_list()
        rows = [
            (widget._row_data(row) or {}).get("price")
            for row in range(widget.table.rowCount())
        ]
        shown = [
            getattr(widget.table.item(row, 2), "text", str)()
            for row in range(widget.table.rowCount())
        ]
        self.assertEqual(rows, ["300,000원", "900,000원"])
        self.assertEqual(shown, rows)

    def test_ctrl_f_is_registered_once(self):
        from PySide6.QtGui import QKeySequence, QShortcut

        matches = [
            shortcut
            for shortcut in self.window.findChildren(QShortcut)
            if shortcut.key() == QKeySequence("Ctrl+F")
        ]
        self.assertEqual(len(matches), 1)

    def test_keyword_switch_applies_to_its_own_card(self):
        card = self.window.keyword_widget.cards[0]
        card.switch.setChecked(False)
        self.assertFalse(self.manager.settings.keywords[0].enabled)
        self.assertIn("6건", card.market_label.text())

    def test_keyword_edit_keeps_fields_not_in_dialog(self):
        from gui.keyword_manager import KeywordEditDialog

        dialog = KeywordEditDialog(self.manager.settings.keywords[0], self.manager)
        self.addCleanup(dialog.deleteLater)
        edited = dialog.get_keyword()
        self.assertEqual((edited.custom_interval, edited.group_name), (15, "노트북"))


class EarlyResizeTest(unittest.TestCase):
    """A real display sends a resize event before the navigation bar exists."""

    def test_resize_before_navigation_is_ignored(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtCore import QSize
        from PySide6.QtGui import QResizeEvent
        from PySide6.QtWidgets import QApplication

        from gui.main.window_mixins.ui_setup import UiSetupMixin

        app = QApplication.instance() or QApplication([])
        self.assertIsNotNone(app)
        widget = UiSetupMixin()
        widget.resizeEvent(QResizeEvent(QSize(800, 600), QSize(0, 0)))
        widget.deleteLater()


class ThemeModeTest(unittest.TestCase):
    def test_explicit_mode_is_not_overridden_by_system_poll(self):
        from unittest import mock

        from PySide6.QtWidgets import QApplication
        from qfluentwidgets import isDarkTheme

        from gui import fluent_theme

        app = QApplication.instance() or QApplication([])
        assert isinstance(app, QApplication)
        self.addCleanup(fluent_theme.apply_theme_mode, ThemeMode.SYSTEM)
        for mode, opposite, dark in (
            (ThemeMode.LIGHT, "Dark", False),
            (ThemeMode.DARK, "Light", True),
        ):
            fluent_theme.apply_theme_mode(mode)
            with mock.patch("darkdetect.theme", return_value=opposite):
                fluent_theme.sync_system_theme()
            self.assertEqual(isDarkTheme(), dark)
            self.assertEqual(app.palette().window().color().lightness() < 128, dark)


if __name__ == "__main__":
    unittest.main()
