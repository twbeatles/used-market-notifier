"""Favorite and seller-filter models."""

from dataclasses import dataclass


@dataclass
class FavoriteItem:
    """Represents a favorited item"""

    listing_id: int
    added_at: str  # ISO format string
    notes: str = ""
    target_price: int | None = None


@dataclass
class SellerFilter:
    """Filter for specific sellers"""

    seller_name: str
    platform: str
    is_blocked: bool = True
    notes: str = ""


__all__ = ["FavoriteItem", "SellerFilter"]
