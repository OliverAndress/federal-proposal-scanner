"""Deterministic checks that don't trust the model.

* quote_in_doc: every quote the model says it extracted must appear (whitespace-insensitive) in the
  document it names. If not, the fact is marked unverified.
* numbers_in / number_supported: every number in a drafted claim must appear in the text the claim
  cites. "$18.4 million" matches "$18,400,000"; "99.95%" does not match "99.99%".
"""
from __future__ import annotations

import re

_WS = re.compile(r"\s+")


def norm(s: str) -> str:
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = s.replace("–", "-").replace("—", "-").replace("**", "").replace("|", " ")
    return _WS.sub(" ", s).strip().lower()


def quote_in_doc(quote: str, doc_text: str) -> bool:
    q = norm(quote).strip(" .,;:")
    if len(q) < 3:
        return False
    return q in norm(doc_text)


_NUM = re.compile(
    r"(?<![A-Za-z0-9\-/_.:])(?P<cur>\$)?\s?(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"(?:\s?(?P<unit>%|percent\b|million\b|billion\b|thousand\b|M\b|B\b|K\b))?"
    # Not glued to letters/digits (ids, "24x7"), not the start of a date, phone number or time of day
    # ("2026-06-30", "12/9/2026", "10:00 PM"). A dash or slash followed by a word is fine: "15-minute", "$4.2M/year".
    r"(?![A-Za-z0-9_]|\.\d|[\-/:]\d)",
)
# "4.6/5" and "10-15%": split so both halves are read as numbers instead of being skipped as codes.
_RATIO = re.compile(r"(?<=\d\.\d)/(?=\d)|(?<=\d)/(?=\d+\.\d)")
_PCT_RANGE = re.compile(r"(?<=\d)[\-–—](?=\d[\d.,]*\s?(?:%|percent\b))")

_SCALE = {"million": 1e6, "m": 1e6, "billion": 1e9, "b": 1e9, "thousand": 1e3, "k": 1e3}


def numbers_in(text: str) -> list[dict]:
    """Return numbers in text: money, percentages, decimals, and counts >= 10. Ignores ids, dates, phone
    numbers and codes (anything glued to letters or inside a dashed/slashed code), list markers and
    small whole numbers."""
    out = []
    text = _PCT_RANGE.sub(" ", _RATIO.sub(" ", text))  # same length, so "raw" is still found in the text
    for m in _NUM.finditer(text):
        raw = m.group(0).strip()
        try:
            val = float(m.group("num").replace(",", ""))
        except ValueError:
            continue
        unit = (m.group("unit") or "").lower()
        is_money = bool(m.group("cur"))
        is_pct = unit in ("%", "percent")
        scaled = val * _SCALE[unit] if unit in _SCALE else val
        if not (is_money or is_pct) and val < 10 and unit not in _SCALE and "." not in m.group("num"):
            continue
        # "June 30, 2026": a day of the month is part of a date, not a result.
        if not (is_money or is_pct) and re.search(r"(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+$", text[max(0, m.start() - 11):m.start()]):
            continue
        # "12-month", "15-minute", "24-hour", "5-year": a descriptor of a period, not a result to confirm.
        if not (is_money or is_pct) and re.match(r"[\-\u2010\u2011]\s?(?:month|day|minute|hour|year|week|business)", text[m.end():m.end() + 12], re.I):
            continue
        out.append({"raw": raw, "value": scaled, "money": is_money, "pct": is_pct})
    return out


def _values(text: str) -> list[float]:
    return [n["value"] for n in numbers_in(text)] + [
        float(m.replace(",", "")) for m in re.findall(r"\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?", text)
    ]


def number_supported(n: dict, source_text: str) -> bool:
    """Exact match only (after unit scaling). 99.99% vs 99.95% must fail; $18.4M vs $18,400,000 must pass."""
    target = n["value"]
    for v in _values(source_text):
        if abs(v - target) <= 1e-9 * max(1.0, abs(target)):
            return True
    return False


def is_year(n: dict) -> bool:
    v = n["value"]
    # "2024" is a year; "2,024" (users, tickets) is a count that has to be confirmed.
    return not n["money"] and not n["pct"] and float(v).is_integer() and 1990 <= v <= 2040 \
        and "," not in n["raw"] and len(n["raw"]) == 4


def key_numbers(text: str) -> list[dict]:
    """Numbers a reviewer must personally confirm: money, percentages and non-year counts."""
    return [n for n in numbers_in(text) if not is_year(n)]
