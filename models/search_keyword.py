"""Search keyword model with per-keyword filters."""

import re
from dataclasses import dataclass, field

from .item import Item


def _danggeun_location_matches(wanted: str, actual: str) -> bool:
    """당근 매물에는 동 이름만 있으므로 `시 구 동`, `동-코드` 입력은 동 이름으로 비교한다."""
    wanted = " ".join(wanted.lower().split())
    actual = actual.lower()
    dong = re.sub(r"-\d+$", "", wanted).split(" ")[-1]
    # 행정동(역삼1동, 행당제1동)은 법정동(역삼동, 행당동)으로도 찾을 수 있게 한다.
    names = (
        actual,
        re.sub(r"\d+동", "동", actual),
        re.sub(r"제\d+동", "동", actual),
    )
    return any(wanted in name or (dong and dong in name) for name in names)


@dataclass
class SearchKeyword:
    """Represents a search keyword with filters"""

    keyword: str
    min_price: int | None = None
    max_price: int | None = None
    location: str | None = None
    exclude_keywords: list[str] = field(default_factory=list)
    platforms: list[str] = field(
        default_factory=lambda: ["danggeun", "bunjang", "joonggonara"]
    )
    enabled: bool = True
    group_name: str | None = None
    custom_interval: int | None = None
    target_price: int | None = None
    notify_enabled: bool = True  # Per-keyword notification toggle

    def matches_price(self, item: Item) -> bool:
        """Check if item price is within range"""
        price = item.parse_price()
        if price == 0:
            return True  # Allow items with unknown price
        if self.min_price and price < self.min_price:
            return False
        if self.max_price and price > self.max_price:
            return False
        return True

    def matches_location(self, item: Item) -> bool:
        """Check if item location matches filter"""
        if not self.location:
            return True

        item_platform = (item.platform or "").lower()
        # Danggeun location filtering is strict: unknown location should not pass.
        if item_platform == "danggeun":
            if not item.location:
                return False
            return _danggeun_location_matches(self.location, item.location)

        # Other platforms keep best-effort behavior.
        if not item.location:
            return True
        return self.location.lower() in item.location.lower()

    def has_excluded_words(self, item: Item) -> bool:
        """Check if item contains excluded keywords"""
        if not self.exclude_keywords:
            return False
        title_lower = item.title.lower()
        return any(ex.lower() in title_lower for ex in self.exclude_keywords)

    def matches(self, item: Item) -> bool:
        """Check if item passes all filters"""
        return (
            self.matches_price(item)
            and self.matches_location(item)
            and not self.has_excluded_words(item)
        )


__all__ = ["SearchKeyword"]
