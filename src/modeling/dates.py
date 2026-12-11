"""Date recognition for the web app path (contract v0.5). DSC `classify_date` is unchanged.

Vietnamese packaging prints dates as day-month-year (dd/mm/yyyy, dd.mm.yy), or month-year / year when the rule
only asks for the month or year. Day and month use 1-2 digits, the year 2 or 4 digits; separators are "/", ".",
"-", spaces (mixed allowed: "09 06.2027"), or none ("020426", "02042026").

`parse_date_app(text)` -> (value, precision):
- ("YYYY-MM-DD", "day")   full date: d m y, y-m-d (ISO), or 6/8 digits written together (ddmmyy, ddmmyyyy);
- ("YYYY-MM", "month")    month-year: m y with a 4-digit year ("06/2027");
- ("YYYY", "year")        the text is only a 4-digit year ("2027");
- ("", "")                nothing that forms a real date.
A value must be a real calendar date (no 31/02) with a year in 1990-2099 (2-digit years mean 20yy). No digit is
changed or guessed (no O/0 swap, no missing day filled in). Only "day" values may fill an NSX/HSD field.
"""
from __future__ import annotations

import re
from datetime import date

from src.utils.data_utils import text

YEAR_MIN, YEAR_MAX = 1990, 2099
_SEP = r'\s*[./\-]\s*|\s+'
_YMD = re.compile(rf'(?<![\w.])(\d{{4}})(?:{_SEP})(\d{{1,2}})(?:{_SEP})(\d{{1,2}})(?![\d])')
_DMY = re.compile(rf'(?<![\w.])(\d{{1,2}})(?:{_SEP})(\d{{1,2}})(?:{_SEP})(\d{{4}}|\d{{2}})(?![\d])')
_COMPACT = re.compile(r'(?<![\w.])(\d{8}|\d{6})(?![\w.])')
_MY = re.compile(rf'(?<![\w.])(\d{{1,2}})(?:{_SEP})(\d{{4}})(?![\d])')
_YEAR_ONLY = re.compile(r'\d{4}')
_LABEL = re.compile(r'^[^\d:：#]{1,40}[:：#]?\s*')  # "NSX: ", "HSD ", "EXP DATE " before the value


def _year(y: str) -> int | None:
    v = int(y) + 2000 if len(y) == 2 else int(y)
    return v if YEAR_MIN <= v <= YEAR_MAX else None


def _day(y: str, m: str, d: str) -> str:
    year = _year(y)
    if year is None:
        return ''
    try:
        return date(year, int(m), int(d)).isoformat()
    except ValueError:
        return ''


def parse_date_app(value) -> tuple[str, str]:
    """Text (an OCR line or a field value) -> (normalised value, precision); see the module docstring."""
    s = text(value)
    if not s:
        return '', ''
    for m in _YMD.finditer(s):
        iso = _day(m[1], m[2], m[3])
        if iso:
            return iso, 'day'
    for m in _DMY.finditer(s):
        iso = _day(m[3], m[2], m[1])
        if iso:
            return iso, 'day'
    for m in _COMPACT.finditer(s):
        g = m[1]
        iso = _day(g[4:], g[2:4], g[:2])
        if iso:
            return iso, 'day'
    if _DMY.search(s) or _YMD.search(s):   # shaped like a full date but not a real one (31/02): not a month
        return '', ''
    for m in _MY.finditer(s):
        year = _year(m[2])
        if year is not None and 1 <= int(m[1]) <= 12:
            return f'{year:04d}-{int(m[1]):02d}', 'month'
    rest = _LABEL.sub('', s).strip(' .:')
    if _YEAR_ONLY.fullmatch(rest) and _year(rest) is not None:
        return rest, 'year'
    return '', ''


def parse_full_date(value) -> str:
    """'YYYY-MM-DD' when the text holds a full date (precision "day"), else ''."""
    iso, precision = parse_date_app(value)
    return iso if precision == 'day' else ''
