"""매물 제목에서 시세 비교 단위(모델, 저장 용량)를 읽는다.

확실한 표기만 읽는다. 애매하면 None을 돌려주어 엉뚱한 모델끼리 비교하지 않게 한다.
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import NamedTuple


class ModelKey(NamedTuple):
    model: str | None
    storage: str | None


_TIERS = {
    "promax": "프로 맥스",
    "프로맥스": "프로 맥스",
    "pro": "프로",
    "프로": "프로",
    "max": "맥스",
    "맥스": "맥스",
    "plus": "플러스",
    "플러스": "플러스",
    "+": "플러스",
    "ultra": "울트라",
    "울트라": "울트라",
    "mini": "미니",
    "미니": "미니",
    "air": "에어",
    "에어": "에어",
    "neo": "네오",
    "네오": "네오",
    "fe": "FE",
    "e": "e",
    "flip": "플립",
    "플립": "플립",
    "fold": "폴드",
    "폴드": "폴드",
    "note": "노트",
    "노트": "노트",
    "oled": "OLED",
    "올레드": "OLED",
    "lite": "라이트",
    "라이트": "라이트",
}

# '13/14/15/16'처럼 여러 세대를 늘어놓은 제목은 한 모델로 볼 수 없다.
_MANY_GENERATIONS = re.compile(r"(?<!\d)\d{2}\s*/\s*\d{2}\s*/\s*\d{2}(?!\d)")
_IPHONE = re.compile(
    r"(?:아이폰|iphone)\s*(\d{1,2}|se|x[rs]?)(?![\d])\s*"
    r"(프로\s*맥스|pro\s*max|프로|pro|플러스|plus|미니|mini|에어|air|e(?![a-z]))?"
)
_MACBOOK = re.compile(r"(?:맥북|macbook)\s*(에어|air|프로|pro|네오|neo)?")
_IPAD = re.compile(r"(?:아이패드|ipad)\s*(에어|air|프로|pro|미니|mini)?\s*(\d(?!\d))?")
_AIRPODS = re.compile(r"(?:에어팟|airpods?)\s*(프로|pro|맥스|max)?\s*(\d(?!\d))?")
_GALAXY = re.compile(
    r"(?<![a-z])(?:z\s*)?(s|a|탭\s*s|노트|note|플립|flip|폴드|fold)\s*(\d{1,2})(?!\d)\s*"
    r"(울트라|ultra|플러스|plus|\+|fe(?![a-z]))?"
)
_SWITCH = re.compile(r"(?:스위치|switch)\s*(oled|올레드|라이트|lite|2(?!\d))?")
_CHIP = re.compile(
    r"(?<![a-z0-9])m([1-9])(?!\d)\s*(pro|프로|max|맥스|ultra|울트라)?(?![a-z])"
)
_GENERATION = re.compile(r"(?<!\d)(\d{1,2})\s*세대")
_YEAR = re.compile(r"(?<!\d)(20[0-2]\d)(?!\d)")
_STORAGE_GB = re.compile(r"(?<![\d.,])(64|128|256|512)(?![\d.,]|\s*(?:만|천|원|개|mm))")
_STORAGE_TB = re.compile(r"(?<![\d.,a-z])([1248])\s*(?:tb|테라|t(?![a-z0-9]))")
# 파는 물건 자체가 아닌 글은 시세 표본에서 뺀다.
_NOT_FOR_SAMPLE = re.compile(r"삽니다|구합니다|매입|부품용|박스만|공박스|케이스만")


def _tier(value: str | None) -> str:
    return _TIERS.get(re.sub(r"\s+", "", value or ""), "")


def _join(*parts: str) -> str:
    return " ".join(part for part in parts if part)


def _chip(text: str) -> str:
    match = _CHIP.search(text)
    return _join(f"M{match[1]}", _tier(match[2])) if match else ""


def _model(text: str) -> str | None:
    if _MANY_GENERATIONS.search(text):
        return None
    if match := _IPHONE.search(text):
        tier = _tier(match[2])
        number = match[1].upper()
        return f"아이폰 {number}e" if tier == "e" else _join("아이폰", number, tier)
    if match := _MACBOOK.search(text):
        year = _YEAR.search(text)
        detail = _chip(text) or (f"{year[1]}년형" if year else "")
        return _join("맥북", _tier(match[1]), detail) if detail else None
    if match := _IPAD.search(text):
        generation = _GENERATION.search(text)
        number = generation[1] if generation else match[2]
        detail = _chip(text) or (f"{number}세대" if number else "")
        return _join("아이패드", _tier(match[1]), detail) if detail else None
    if match := _AIRPODS.search(text):
        generation = _GENERATION.search(text)
        number = generation[1] if generation else match[2]
        detail = f"{number}세대" if number else ""
        return _join("에어팟", _tier(match[1]), detail) if match[1] or detail else None
    if "갤럭시" in text or "galaxy" in text:
        match = _GALAXY.search(text)
        if match is None:
            return None
        line = re.sub(r"\s+", "", match[1])
        name = _tier(line) or line.upper()
        return _join("갤럭시", f"{name}{match[2]}", _tier(match[3]))
    if match := _SWITCH.search(text):
        return (
            _join("스위치", _tier(match[1]) or (match[1] or "")) if match[1] else None
        )
    return None


def _storage(text: str) -> str | None:
    sizes = {f"{size}GB" for size in _STORAGE_GB.findall(text)}
    sizes |= {f"{size}TB" for size in _STORAGE_TB.findall(text)}
    return sizes.pop() if len(sizes) == 1 else None


@lru_cache(maxsize=50_000)
def parse_model(title: str) -> ModelKey:
    text = title.lower()
    return ModelKey(_model(text), _storage(text))


def is_price_sample(title: str) -> bool:
    return _NOT_FOR_SAMPLE.search(title) is None


__all__ = ["ModelKey", "is_price_sample", "parse_model"]
