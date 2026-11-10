"""Playwright scraper base package."""

from typing import Literal, TypeVar, TYPE_CHECKING


from models import Item


WaitUntil = Literal["commit", "domcontentloaded", "load", "networkidle"]
T = TypeVar("T")


if TYPE_CHECKING:
    from scrapers.playwright.base import PlaywrightScraper
    _HostBase_PlaywrightFiltersMixin = PlaywrightScraper
else:
    _HostBase_PlaywrightFiltersMixin = object

class PlaywrightFiltersMixin(_HostBase_PlaywrightFiltersMixin):
    """Filters behavior."""

    def _is_valid_title(self, title: str) -> bool:
        """Check if title is valid (not sold out or placeholder)"""
        if not title or len(title.strip()) < 2:
            return False
        title_lower = title.strip().lower()
        for pattern in self.INVALID_TITLE_PATTERNS:
            if pattern.lower() in title_lower:
                return False
        return True
    

    def filter_by_price(
        self,
        items: list[Item],
        min_price: int | None = None,
        max_price: int | None = None,
    ) -> list[Item]:
        """Filter items by price range"""
        result = []
        for item in items:
            price = item.parse_price()
            if price == 0:
                result.append(item)
                continue
            if min_price and price < min_price:
                continue
            if max_price and price > max_price:
                continue
            result.append(item)
        return result
    

    def filter_by_keywords(
        self,
        items: list[Item],
        exclude_keywords: list[str] | None = None,
    ) -> list[Item]:
        """Filter out items containing excluded keywords"""
        if not exclude_keywords:
            return items
        result = []
        for item in items:
            title_lower = item.title.lower()
            if not any(ex.lower() in title_lower for ex in exclude_keywords):
                result.append(item)
        return result
    

    @staticmethod
    def _metric_int(metrics: dict[str, object], key: str) -> int:
        value = metrics.get(key, 0)
        try:
            return int(value)  # type: ignore[arg-type]
        except Exception:
            return 0
