"""Shared imports for monitor engine mixins."""

import asyncio  # noqa: F401 # hub re-export (metadata,monitor,runtime,scrapers)
import inspect  # noqa: F401 # hub re-export (metadata,scrapers,search_flow)
import logging  # noqa: F401 # hub re-export (database,monitor)
from collections.abc import Awaitable, Callable  # noqa: F401 # hub re-export (metadata,monitor,runtime,scrapers)
from concurrent.futures import ThreadPoolExecutor  # noqa: F401 # hub re-export (monitor,runtime)
from datetime import datetime  # noqa: F401 # hub re-export (dashboard,record,search_flow)
from time import perf_counter  # noqa: F401 # hub re-export (scrapers,search_flow,test_monitor_stop)
from typing import Optional, cast  # noqa: F401 # hub re-export (metadata,monitor,runtime,scrapers)

from auto_tagger import AutoTagger  # noqa: F401 # hub re-export (metadata)
from db import DatabaseManager  # noqa: F401 # hub re-export (monitor)
from models import SearchKeyword  # noqa: F401 # hub re-export (cards,dialog,metadata,search_flow)
from scrapers import (  # noqa: F401 # hub re-export (metadata,monitor,scrapers,search_flow)
    BunjangScraper,
    DanggeunScraper,
    Item,
    JoonggonaraScraper,
    PlaywrightBunjangScraper,
    PlaywrightDanggeunScraper,
    PlaywrightJoonggonaraScraper,
    ScraperDependencyUnavailable,
)
from scrapers.marketplace_parsers import evaluate_scrape_quality  # noqa: F401 # hub re-export (scrapers)

from .notifications import (  # noqa: F401 # hub re-export (monitor)
    NotificationDeliveryResult,
    NotificationJob,
    NotificationPolicy,
    NotificationPolicyDecision,
)
from .types import NotifierProtocol, ScraperProtocol, SettingsProvider  # noqa: F401 # hub re-export (metadata,monitor,runtime,scrapers)
