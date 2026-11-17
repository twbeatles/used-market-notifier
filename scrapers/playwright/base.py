"""Playwright scraper base package."""

from abc import ABC
from pathlib import Path
from typing import Literal, TypeVar

from .mixins import (
    PlaywrightDebugMixin,
    PlaywrightFiltersMixin,
    PlaywrightLifecycleMixin,
    PlaywrightNavigationMixin,
    PlaywrightSearchRuntimeMixin,
)

WaitUntil = Literal["commit", "domcontentloaded", "load", "networkidle"]
T = TypeVar("T")


class PlaywrightScraper(
    PlaywrightLifecycleMixin,  # pyright: ignore[reportGeneralTypeIssues]  # static-only cycle; runtime base is object
    PlaywrightNavigationMixin,  # pyright: ignore[reportGeneralTypeIssues]  # static-only cycle; runtime base is object
    PlaywrightSearchRuntimeMixin,  # pyright: ignore[reportGeneralTypeIssues]  # static-only cycle; runtime base is object
    PlaywrightDebugMixin,  # pyright: ignore[reportGeneralTypeIssues]  # static-only cycle; runtime base is object
    PlaywrightFiltersMixin,  # pyright: ignore[reportGeneralTypeIssues]  # static-only cycle; runtime base is object
    ABC,
):
    """Playwright scraper base class."""

    DEFAULT_TIMEOUT = 15000
    NAVIGATION_TIMEOUT = 20000
    SELECTOR_TIMEOUT = 10000
    WAIT_STRATEGIES = ["domcontentloaded", "load", "networkidle"]
    DEBUG_OUTPUT_DIR = Path("debug_output")
    INVALID_TITLE_PATTERNS = [
        "판매완료",
        "예약중",
        "거래완료",
        "No Title",
        "광고",
        "배송비포함",
        "검수가능",
        "제목 없음",
    ]
