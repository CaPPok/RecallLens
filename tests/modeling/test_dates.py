"""Contract v0.5, section 3.3: `dates.parse_date_app` / `app_api.parse_date` (dd-mm-yy[yy], month-year, year)."""
import pytest

from src.modeling import app_api, app_api_mock
from src.modeling.dates import parse_date_app, parse_full_date


@pytest.mark.parametrize("text,expected", [
    # examples given for the task (NSX: 02/04/2026 ...)
    ("NSX: 02/04/2026", ("2026-04-02", "day")),
    ("NSX: 02.04.26", ("2026-04-02", "day")),
    ("NSX 02 04 26", ("2026-04-02", "day")),
    ("NSX: 020426", ("2026-04-02", "day")),
    ("02042026", ("2026-04-02", "day")),
    # real OCR lines (VN_001, VN_002, VN_007, VN_015 of the mini-test)
    ("09 06.2027", ("2027-06-09", "day")),
    ("19.06.2025", ("2025-06-19", "day")),
    ("HSD 221120 D221", ("2020-11-22", "day")),
    ("N5X:01.09/2025", ("2025-09-01", "day")),
    ("(SD:17/07/2023", ("2023-07-17", "day")),
    ("14 - 6 - 2024", ("2024-06-14", "day")),
    ("2025-06-19", ("2025-06-19", "day")),
    ("09/06/2027 12:00", ("2027-06-09", "day")),
    # month-year and year only
    ("06/2027", ("2027-06", "month")),
    ("HSD: 06.2027", ("2027-06", "month")),
    ("2027", ("2027", "year")),
    ("NSX: 2025", ("2025", "year")),
])
def test_recognised(text, expected):
    assert parse_date_app(text) == expected


@pytest.mark.parametrize("text", [
    "31/02/2026",          # not a real day; never downgraded to a month
    "215132", "123456",    # 6 digits that are not ddmmyy
    "8936123456789",       # barcode
    "51700017C2 / 04:10",  # lot and time
    "10-01-202€", "EXP D1 NOV 2017", "v1.2.25", "1.500", "12345", "Tel 0283 123456", "", "  ",
    "01/01/1890",          # year out of range
])
def test_not_a_date(text):
    assert parse_date_app(text) == ("", "")


def test_only_full_dates_fill_fields():
    assert parse_full_date("09 06.2027") == "2027-06-09"
    assert parse_full_date("06/2027") == parse_full_date("2027") == ""


def test_engine_api_same_in_mock():
    for module in (app_api, app_api_mock):
        assert module.parse_date("NSX: 020426") == {"value": "2026-04-02", "precision": "day"}
        assert module.parse_date("06/2027") == {"value": "2027-06", "precision": "month"}
        assert module.parse_date("abc") == {"value": "", "precision": ""}
