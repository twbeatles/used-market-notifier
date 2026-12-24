"""매물 썸네일을 백그라운드에서 받아 메모리에만 보관한다.

주소는 검색 결과에서 온 외부 값이므로 알려진 이미지 서버의 https 주소만 연다.
"""

from __future__ import annotations

import logging
import re
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from PySide6.QtCore import QCoreApplication, QObject, Qt, Signal
from PySide6.QtGui import QImage, QPixmap

logger = logging.getLogger(__name__)

LIST_EDGE = 96
DETAIL_EDGE = 360
_ALLOWED_DOMAINS = ("gcp-karroter.net", "karroter.net", "bunjang.co.kr", "pstatic.net")
_MAX_BYTES = 5 * 1024 * 1024
_TIMEOUT_SECONDS = 8
_CACHE_SIZE = 400


def thumbnail_url(value: object, edge: int) -> str | None:
    """허용한 주소면 필요한 크기로 줄인 주소를, 아니면 None을 돌려준다."""
    if not isinstance(value, str):
        return None
    try:
        parts = urlsplit(value.strip())
        host, port = (parts.hostname or "").lower(), parts.port
    except ValueError:
        return None
    if parts.scheme != "https" or port not in (None, 443) or parts.username:
        return None
    if not any(host == d or host.endswith(f".{d}") for d in _ALLOWED_DOMAINS):
        return None
    url = parts.geturl()
    if host.endswith("karroter.net"):
        return re.sub(r"([?&]s=)\d+x\d+", rf"\g<1>{edge}x{edge}", url)
    if host.endswith("bunjang.co.kr") and edge <= 180:
        return re.sub(r"_w\d+(\.\w+)", r"_w180\1", url)
    return url


class _NoRedirect(HTTPRedirectHandler):
    """다른 서버로 넘어가지 않도록 리디렉션을 실패로 처리한다."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch_image(url: str) -> QImage:
    request = Request(url, headers={"User-Agent": "Mozilla/5.0"})  # noqa: S310
    with build_opener(_NoRedirect).open(request, timeout=_TIMEOUT_SECONDS) as response:
        data = response.read(_MAX_BYTES + 1)
    return QImage() if len(data) > _MAX_BYTES else QImage.fromData(data)


class ThumbnailLoader(QObject):
    """같은 주소는 한 번만 받는다. 실패한 주소는 이번 실행 동안 다시 받지 않는다."""

    ready = Signal(str)
    failed = Signal(str)
    _loaded = Signal(str, QImage)

    def __init__(self, parent: QObject | None = None, fetch: Any = fetch_image):
        super().__init__(parent)
        self._fetch = fetch
        self._cache: OrderedDict[str, QPixmap | None] = OrderedDict()
        self._pending: set[str] = set()
        self._pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="thumb")
        self._loaded.connect(self._store, Qt.ConnectionType.QueuedConnection)

    def get(self, url: str) -> QPixmap | None:
        """받아 둔 이미지를 돌려준다. 없으면 받기 시작하고 None을 돌려준다."""
        if url in self._cache:
            self._cache.move_to_end(url)
            return self._cache[url]
        if url not in self._pending:
            try:
                self._pool.submit(self._work, url)
            except RuntimeError:  # 종료 중
                return None
            self._pending.add(url)
        return None

    def has_failed(self, url: str) -> bool:
        return url in self._cache and self._cache[url] is None

    def shutdown(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)

    def _work(self, url: str) -> None:
        try:
            image = self._fetch(url)
        except Exception as error:
            logger.debug("썸네일을 받지 못했습니다: %s", error)
            image = QImage()
        try:
            self._loaded.emit(url, image)
        except RuntimeError:
            pass  # 창이 먼저 닫혔다

    def _store(self, url: str, image: QImage) -> None:
        self._pending.discard(url)
        self._cache[url] = None if image.isNull() else QPixmap.fromImage(image)
        while len(self._cache) > _CACHE_SIZE:
            self._cache.popitem(last=False)
        (self.failed if image.isNull() else self.ready).emit(url)


_loader: ThumbnailLoader | None = None


def thumbnail_loader() -> ThumbnailLoader:
    global _loader
    if _loader is None:
        _loader = ThumbnailLoader()
        app = QCoreApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(_loader.shutdown)
    return _loader


__all__ = [
    "DETAIL_EDGE",
    "LIST_EDGE",
    "ThumbnailLoader",
    "thumbnail_loader",
    "thumbnail_url",
]
