"""매물 표기 규칙 SSOT (Qt 비의존).

플랫폼·상태 이름, 시각, 시세 문구를 화면마다 따로 만들지 않도록 모아 둔다.
DB의 시각은 SQLite ``CURRENT_TIMESTAMP`` 이므로 UTC 기준이다.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime, time, timezone
from typing import Any

PLATFORM_LABELS = {
    "danggeun": "당근마켓",
    "bunjang": "번개장터",
    "joonggonara": "중고나라",
}
STATUS_LABELS = {
    "for_sale": "판매중",
    "reserved": "예약중",
    "sold": "판매완료",
    "unknown": "상태 미확인",
}

# 이보다 적으면 시세를 말하지 않는다.
MIN_MARKET_SAMPLE = 5
# 중앙값과 이 비율(%) 이내면 "비슷"으로 본다.
SIMILAR_PERCENT = 3
# 이보다 많이 낮으면 부품·액세서리 여부를 확인하도록 안내한다.
SUSPICIOUS_LOW_PERCENT = -50


def platform_label(platform: str | None) -> str:
    return PLATFORM_LABELS.get(platform or "", platform or "-")


def status_label(status: str | None) -> str:
    return STATUS_LABELS.get(status or "unknown", status or STATUS_LABELS["unknown"])


def parse_db_time(value: object) -> datetime | None:
    """DB 시각(UTC) 문자열을 현지 시간대 datetime으로 바꾼다."""
    text = str(value or "").strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone()


def local_day_range_to_db(first: date, last: date) -> tuple[str, str]:
    """현지 날짜 범위(마지막 날 포함)를 DB의 UTC 문자열 범위로 바꾼다."""

    def to_db(day: date, clock: time) -> str:
        moment = datetime.combine(day, clock).astimezone(timezone.utc)
        return moment.strftime("%Y-%m-%d %H:%M:%S")

    return to_db(first, time.min), to_db(last, time.max)


def format_db_time(value: object, fallback: str = "-") -> str:
    parsed = parse_db_time(value)
    return parsed.strftime("%Y-%m-%d %H:%M") if parsed else fallback


def relative_time(
    value: object, now: datetime | None = None, fallback: str = "-"
) -> str:
    """'5분 전', '어제 21:10'처럼 훑어보기 쉬운 시각."""
    parsed = parse_db_time(value)
    if parsed is None:
        return fallback
    current = (now or datetime.now(timezone.utc)).astimezone(parsed.tzinfo)
    seconds = (current - parsed).total_seconds()
    if seconds < 60:
        return "방금"
    if seconds < 3600:
        return f"{int(seconds // 60)}분 전"
    days = (current.date() - parsed.date()).days
    if days == 0:
        return f"{int(seconds // 3600)}시간 전"
    if days == 1:
        return f"어제 {parsed:%H:%M}"
    if days < 7:
        return f"{days}일 전"
    return parsed.strftime("%m-%d" if parsed.year == current.year else "%Y-%m-%d")


def format_won(value: int | None) -> str:
    return f"{value:,}원" if value else "-"


def market_diff_percent(
    price: int | None, summary: Mapping[str, Any] | None
) -> int | None:
    """중앙값 대비 차이(%). 가격 미상이거나 표본이 부족하면 None."""
    if not price or price <= 0 or not summary:
        return None
    median = summary.get("median") or 0
    if int(summary.get("count") or 0) < MIN_MARKET_SAMPLE or median <= 0:
        return None
    return round((price - median) / median * 100)


def market_diff_label(percent: int | None) -> str:
    if percent is None:
        return "-"
    if abs(percent) <= SIMILAR_PERCENT:
        return "비슷"
    return f"{abs(percent)}% {'낮음' if percent < 0 else '높음'}"


def market_sentences(
    price: int | None, keyword: str, summary: Mapping[str, Any] | None
) -> tuple[str, str]:
    """상세 패널용 (판단, 근거) 문구."""
    count = int((summary or {}).get("count") or 0)
    label = str((summary or {}).get("label") or keyword)
    if not price or price <= 0:
        return "가격을 알 수 없어 시세와 비교할 수 없습니다.", ""
    if summary and summary.get("unknown_model"):
        return (
            "제목에서 모델을 알 수 없어 시세와 비교하지 않았습니다.",
            f"'{keyword}'에는 여러 모델이 섞여 있습니다.",
        )
    percent = market_diff_percent(price, summary)
    if percent is None or summary is None:
        return (
            "아직 시세를 비교하기에 매물이 부족합니다.",
            f"'{label}' 가격 정보 {count}건 (최소 {MIN_MARKET_SAMPLE}건 필요)",
        )
    if abs(percent) <= SIMILAR_PERCENT:
        verdict = "수집한 매물의 중간 가격과 비슷합니다."
    else:
        side = "낮습니다" if percent < 0 else "높습니다"
        verdict = f"수집한 매물의 중간 가격보다 {abs(percent)}% {side}."
    if percent <= SUSPICIOUS_LOW_PERCENT:
        verdict += " 부품이나 액세서리인지, 판매자 정보가 확실한지 확인하세요."
    basis = (
        f"'{label}' {count}건 기준 중간 가격 {format_won(summary['median'])}, "
        f"절반은 {format_won(summary['low'])}~{format_won(summary['high'])}"
    )
    return verdict, basis


__all__ = [
    "MIN_MARKET_SAMPLE",
    "PLATFORM_LABELS",
    "STATUS_LABELS",
    "format_db_time",
    "format_won",
    "local_day_range_to_db",
    "market_diff_label",
    "market_diff_percent",
    "market_sentences",
    "parse_db_time",
    "platform_label",
    "relative_time",
    "status_label",
]
