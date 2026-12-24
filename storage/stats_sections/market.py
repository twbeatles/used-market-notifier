# pyright: reportAttributeAccessIssue=false
"""Market browsing queries: filtered search, price summary, price history."""

from typing import Any, NamedTuple

from storage.market_model import is_price_sample, parse_model

# 가장 최근 가격 변동 1건만 붙인다 (price_history.listing_id 색인 사용).
_LATEST_PRICE_JOIN = """
    LEFT JOIN price_history ph ON ph.id = (
        SELECT MAX(p2.id) FROM price_history p2 WHERE p2.listing_id = l.id
    )
"""
_PRICE_DROPPED = (
    "ph.old_price_numeric > 0 AND ph.new_price_numeric < ph.old_price_numeric"
)
# 가격 미상(0)은 어느 방향으로 정렬해도 뒤로 보낸다.
_SORTS = {
    "newest": "l.created_at DESC, l.id DESC",
    "price_asc": "(l.price_numeric > 0) DESC, l.price_numeric ASC, l.id DESC",
    "price_desc": "l.price_numeric DESC, l.id DESC",
    "price_drop": "ph.changed_at DESC, l.id DESC",
}
MARKET_SORTS = tuple(_SORTS)


def search_conditions(search: str | None, column: str) -> tuple[list[str], list[str]]:
    """공백으로 나눈 모든 단어가 들어 있어야 일치한다 ('맥북 M2' → '맥북 에어 M2')."""
    conditions: list[str] = []
    params: list[str] = []
    for term in (search or "").split():
        escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        conditions.append(f"{column} LIKE ? ESCAPE '\\'")
        params.append(f"%{escaped}%")
    return conditions, params


def _percentile(ordered: list[int], fraction: float) -> int:
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    return round(
        ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)
    )


def _summary(prices: list[int]) -> dict[str, int]:
    ordered = sorted(prices)
    return {
        "count": len(ordered),
        "median": _percentile(ordered, 0.5),
        "low": _percentile(ordered, 0.25),
        "high": _percentile(ordered, 0.75),
    }


class _MarketSnapshot(NamedTuple):
    keywords: dict[str, dict[str, int]]
    # (키워드, 모델, 용량) → 분포. 용량이 ""이면 모델 전체다.
    models: dict[tuple[str, str, str], dict[str, int]]
    # 여러 모델이 섞여 키워드 전체 시세가 의미 없는 키워드.
    mixed: set[str]


# 이보다 적으면 용량까지 나눈 시세 대신 모델 시세를 쓴다.
_MIN_GROUP = 5
# 키워드 매물 중 이 비율 이상에서 모델을 읽었으면 모델이 섞인 키워드로 본다.
_MIXED_MODEL_RATIO = 0.5


class StatsMarketMixin:
    @staticmethod
    def _market_where(
        platform: str | None,
        status: str | None,
        keyword: str | None,
        search: str | None,
        price_drop_only: bool,
    ) -> tuple[str, list[Any]]:
        conditions, params = search_conditions(search, "l.title")
        values: list[Any] = list(params)
        for column, value in (
            ("l.platform", platform),
            ("l.sale_status", status),
            ("l.keyword", keyword),
        ):
            if value:
                conditions.append(f"{column} = ?")
                values.append(value)
        if price_drop_only:
            conditions.append(_PRICE_DROPPED)
        return (" WHERE " + " AND ".join(conditions) if conditions else ""), values

    def search_market_listings(
        self,
        platform: str | None = None,
        status: str | None = None,
        keyword: str | None = None,
        search: str | None = None,
        price_drop_only: bool = False,
        sort: str = "newest",
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """Listings plus favorite flag and the latest price change."""
        where, params = self._market_where(
            platform, status, keyword, search, price_drop_only
        )
        order = _SORTS.get(sort, _SORTS["newest"])
        with self.lock:
            cursor = self.conn.cursor()
            cursor.execute(
                f"""
                SELECT l.*,
                       EXISTS(SELECT 1 FROM favorites f WHERE f.listing_id = l.id)
                           AS is_favorite,
                       ph.old_price AS previous_price,
                       ph.old_price_numeric AS previous_price_numeric,
                       ph.changed_at AS price_changed_at,
                       ({_PRICE_DROPPED}) AS price_dropped
                FROM listings l {_LATEST_PRICE_JOIN} {where}
                ORDER BY {order} LIMIT ? OFFSET ?
                """,  # noqa: S608 - 조건과 정렬은 고정 문자열, 값은 바인딩
                [*params, limit, offset],
            )
            return [dict(row) for row in cursor.fetchall()]

    def count_market_listings(
        self,
        platform: str | None = None,
        status: str | None = None,
        keyword: str | None = None,
        search: str | None = None,
        price_drop_only: bool = False,
    ) -> int:
        where, params = self._market_where(
            platform, status, keyword, search, price_drop_only
        )
        join = _LATEST_PRICE_JOIN if price_drop_only else ""
        with self.lock:
            cursor = self.conn.cursor()
            cursor.execute(
                f"SELECT COUNT(*) FROM listings l {join} {where}",  # noqa: S608
                params,
            )
            return int(cursor.fetchone()[0])

    def get_market_price_summary(self) -> dict[str, dict[str, int]]:
        """키워드별 가격 분포."""
        return self._market_snapshot().keywords

    def _market_snapshot(self) -> _MarketSnapshot:
        """키워드별 가격 분포. 평균 대신 중앙값과 사분위를 써서 이상치 영향을 줄인다."""
        cache_key = "market_snapshot"
        with self.lock:
            # 매물이 바뀌면 _invalidate_cache()가 이 사전을 비운다.
            cached = self._stats_cache.get(cache_key)
            if cached is not None:
                return cached
            cursor = self.conn.cursor()
            cursor.execute(
                """
                SELECT keyword, title, price_numeric FROM listings
                WHERE price_numeric > 0 AND keyword IS NOT NULL
                """
            )
            grouped: dict[str, list[int]] = {}
            models: dict[tuple[str, str, str], list[int]] = {}
            recognized: dict[str, int] = {}
            for row in cursor.fetchall():
                keyword, title = row["keyword"], row["title"] or ""
                if not is_price_sample(title):
                    continue
                price = int(row["price_numeric"])
                grouped.setdefault(keyword, []).append(price)
                key = parse_model(title)
                if key.model is None:
                    continue
                recognized[keyword] = recognized.get(keyword, 0) + 1
                models.setdefault((keyword, key.model, ""), []).append(price)
                if key.storage:
                    models.setdefault((keyword, key.model, key.storage), []).append(
                        price
                    )
            snapshot = _MarketSnapshot(
                keywords={k: _summary(grouped[k]) for k in sorted(grouped)},
                models={group: _summary(prices) for group, prices in models.items()},
                mixed={
                    keyword
                    for keyword, count in recognized.items()
                    if count >= len(grouped[keyword]) * _MIXED_MODEL_RATIO
                },
            )
            self._stats_cache[cache_key] = snapshot
            return snapshot

    def get_market_reference(self, title: str, keyword: str) -> dict[str, Any] | None:
        """이 매물과 비교할 시세.

        같은 모델·용량, 같은 모델 순으로 찾는다. 모델은 알지만 표본이 부족하면 부족한
        그대로 돌려준다. 다른 모델과 비교한 값은 오해를 부르기 때문이다.
        """
        snapshot = self._market_snapshot()
        overall, models = snapshot.keywords.get(keyword), snapshot.models
        key = parse_model(title or "")
        if key.model:
            if key.storage:
                exact = models.get((keyword, key.model, key.storage))
                if exact and exact["count"] >= _MIN_GROUP:
                    return {**exact, "label": f"{key.model} {key.storage}"}
            same_model = models.get((keyword, key.model, ""))
            if same_model:
                return {**same_model, "label": key.model}
            return {"count": 0, "label": key.model}
        if keyword in snapshot.mixed:
            return {"count": 0, "label": keyword, "unknown_model": True}
        return {**overall, "label": keyword} if overall else None

    def get_market_price_breakdown(self) -> dict[str, dict[str, int]]:
        """통계 화면용: 키워드 전체와, 매물이 충분한 모델별 시세."""
        snapshot = self._market_snapshot()
        overall, models = snapshot.keywords, snapshot.models
        rows: dict[str, dict[str, int]] = {}
        for keyword, summary in overall.items():
            rows[keyword] = summary
            groups = [
                (model, values)
                for (owner, model, storage), values in models.items()
                if owner == keyword and not storage and values["count"] >= _MIN_GROUP
            ]
            # 모델이 하나뿐이면 키워드 전체와 같은 내용이라 나누지 않는다.
            if len(groups) > 1:
                for model, values in sorted(groups, key=lambda g: -g[1]["count"]):
                    rows[f"{keyword} › {model}"] = values
        return rows

    def get_listing_price_history(
        self, listing_id: int, limit: int = 10
    ) -> list[dict[str, Any]]:
        with self.lock:
            cursor = self.conn.cursor()
            cursor.execute(
                """
                SELECT old_price, new_price, old_price_numeric,
                       new_price_numeric, changed_at
                FROM price_history WHERE listing_id = ?
                ORDER BY id DESC LIMIT ?
                """,
                (listing_id, limit),
            )
            return [dict(row) for row in cursor.fetchall()]

    def count_target_reached_favorites(self) -> int:
        """목표가 이하로 내려온, 아직 팔리지 않은 즐겨찾기 수."""
        with self.lock:
            cursor = self.conn.cursor()
            cursor.execute(
                """
                SELECT COUNT(*) FROM favorites f JOIN listings l ON l.id = f.listing_id
                WHERE f.target_price > 0 AND l.price_numeric > 0
                  AND l.price_numeric <= f.target_price
                  AND COALESCE(l.sale_status, '') != 'sold'
                """
            )
            return int(cursor.fetchone()[0])


__all__ = ["MARKET_SORTS", "StatsMarketMixin", "search_conditions"]
