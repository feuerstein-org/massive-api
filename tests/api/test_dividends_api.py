"""Test Dividends API."""

from datetime import date, datetime
from typing import Any

import pytest
from conftest import with_defaults
from pydantic import ValidationError
from pytest_httpx2 import HTTPXMock
from spitzeisen import UnknownValue

from massive_api import Dividend, MassiveApi

# The SDK always sends these unless the call overrides them.
DEFAULT_PARAMS = {"sort": "ticker.asc", "limit": "5000"}

SAMPLE_DIVIDEND = {
    "cash_amount": 0.26,
    "currency": "USD",
    "declaration_date": "2025-07-31",
    "distribution_type": "recurring",
    "ex_dividend_date": "2025-08-11",
    "frequency": 4,
    "historical_adjustment_factor": 0.997899,
    "id": "Ed2c9da60abda1e3f0e99a43f6465863c",
    "pay_date": "2025-08-14",
    "record_date": "2025-08-11",
    "split_adjusted_cash_amount": 0.26,
    "ticker": "AAPL",
}


@pytest.mark.parametrize(
    ("kwargs", "expected_params"),
    [
        ({}, {}),  # Test default params
        ({"ticker": "AAPL"}, {"ticker": "AAPL"}),
        # tickers joins into a comma-separated `ticker.any_of`.
        ({"tickers": ["AAPL", "MSFT"]}, {"ticker.any_of": "AAPL,MSFT"}),
        ({"tickers": ("AAPL", "MSFT")}, {"ticker.any_of": "AAPL,MSFT"}),
        (
            {"ticker_gte": "A", "ticker_lt": "B"},
            {"ticker.gte": "A", "ticker.lt": "B"},
        ),
        (
            {"ex_dividend_date_gte": date(2025, 1, 1), "ex_dividend_date_lte": date(2025, 12, 31)},
            {
                "ex_dividend_date.gte": "2025-01-01",
                "ex_dividend_date.lte": "2025-12-31",
            },
        ),
        (
            {"ex_dividend_date_gt": date(2025, 1, 1), "ex_dividend_date_lt": date(2025, 12, 31)},
            {
                "ex_dividend_date.gt": "2025-01-01",
                "ex_dividend_date.lt": "2025-12-31",
            },
        ),
        ({"ex_dividend_date": date(2025, 8, 11)}, {"ex_dividend_date": "2025-08-11"}),
        ({"frequency": 4}, {"frequency": "4"}),
        (
            {"frequency_gte": 1, "frequency_lte": 12},
            {"frequency.gte": "1", "frequency.lte": "12"},
        ),
        # distribution_types joins into a comma-separated `distribution_type.any_of`.
        (
            {"distribution_types": ["special", "supplemental"]},
            {"distribution_type.any_of": "special,supplemental"},
        ),
        # `sort` + `order` fold into a single `sort=field.direction` (no `order` on the wire).
        (
            {"sort": "ex_dividend_date", "order": "desc"},
            {"sort": "ex_dividend_date.desc"},
        ),
        # `order` defaults to "asc" when only `sort` is given.
        ({"sort": "ticker"}, {"sort": "ticker.asc"}),
        ({"max_results": 25}, {"limit": "25"}),
    ],
)
async def test_dividends_parameters(
    api: MassiveApi,
    httpx2_mock: HTTPXMock,
    kwargs: dict[str, Any],
    expected_params: dict[str, str],
) -> None:
    """get_dividends builds the correct endpoint and params."""
    httpx2_mock.add_response(json={"results": [SAMPLE_DIVIDEND]})

    result = await api.dividends_api.get_dividends(**kwargs)

    request = httpx2_mock.get_requests()[0]
    assert request.url.path == "/stocks/v1/dividends"
    assert dict(request.url.params) == with_defaults(expected_params, DEFAULT_PARAMS)
    assert len(result) == 1
    assert isinstance(result[0], Dividend)


async def test_dividends_raw_returns_untouched_records(api: MassiveApi, httpx2_mock: HTTPXMock) -> None:
    """get_dividends_raw returns the untouched page dicts (no model conversion)."""
    httpx2_mock.add_response(json={"results": [SAMPLE_DIVIDEND]})

    assert await api.dividends_api.get_dividends_raw(ticker="AAPL") == [SAMPLE_DIVIDEND]


async def test_dividends_parses_typed_fields(api: MassiveApi, httpx2_mock: HTTPXMock) -> None:
    """A valid record parses into precise types (dates, distribution_type enum, floats)."""
    httpx2_mock.add_response(json={"results": [SAMPLE_DIVIDEND]})

    dividend = (await api.dividends_api.get_dividends())[0]

    assert dividend.ticker == "AAPL"
    assert dividend.ex_dividend_date == date(2025, 8, 11)
    assert dividend.declaration_date == date(2025, 7, 31)
    assert dividend.record_date == date(2025, 8, 11)
    assert dividend.pay_date == date(2025, 8, 14)
    assert dividend.distribution_type == "recurring"
    assert dividend.frequency == 4
    assert dividend.cash_amount == 0.26
    assert dividend.split_adjusted_cash_amount == 0.26
    assert dividend.historical_adjustment_factor == 0.997899
    assert dividend.currency == "USD"


async def test_dividends_tolerates_missing_optional_fields(api: MassiveApi, httpx2_mock: HTTPXMock) -> None:
    """Announcement/payment metadata may be absent; the record still validates."""
    core_only = {
        "ticker": "AAPL",
        "ex_dividend_date": "2025-08-11",
        "cash_amount": 0.26,
        "distribution_type": "recurring",
        "frequency": 4,
    }
    httpx2_mock.add_response(json={"results": [core_only]})

    dividend = (await api.dividends_api.get_dividends(on_validation_error="raise"))[0]

    assert dividend.declaration_date is None
    assert dividend.pay_date is None
    assert dividend.historical_adjustment_factor is None


@pytest.mark.parametrize(
    "bad_record",
    [
        {**SAMPLE_DIVIDEND, "distribution_type": "bonus"},  # not a DistributionType
        {**SAMPLE_DIVIDEND, "ex_dividend_date": "not-a-date"},  # unparseable date
        {**SAMPLE_DIVIDEND, "cash_amount": "a lot"},  # not a number
        {k: v for k, v in SAMPLE_DIVIDEND.items() if k != "ticker"},  # missing required ticker
    ],
)
async def test_dividends_validation_modes(api: MassiveApi, httpx2_mock: HTTPXMock, bad_record: dict[str, Any]) -> None:
    """The Dividend model rejects a bad field: the "raise" default raises, and "skip" drops the row."""
    for _ in range(2):
        httpx2_mock.add_response(json={"results": [SAMPLE_DIVIDEND, bad_record]})

    with pytest.raises(ValidationError):
        await api.dividends_api.get_dividends()
    assert len(await api.dividends_api.get_dividends(on_validation_error="skip")) == 1


async def test_dividends_keeps_unknown_enum_values_when_allowed(api: MassiveApi, httpx2_mock: HTTPXMock) -> None:
    """With allow_unknown_enums, a new distribution_type survives validation with its value."""
    api.config.allow_unknown_enums = True
    httpx2_mock.add_response(json={"results": [{**SAMPLE_DIVIDEND, "distribution_type": "bonus"}]})

    dividend = (await api.dividends_api.get_dividends(on_validation_error="raise"))[0]

    assert isinstance(dividend.distribution_type, UnknownValue)
    assert dividend.distribution_type == "bonus"


@pytest.mark.parametrize(
    "bad_params",
    [
        {"order": "dec"},  # not an Order ("asc"/"desc")
        {"sort": "cash_amount"},  # not a DividendSortField
        {"frequency": 5},  # not a documented payout cadence
        {"frequency_gt": True},  # must be an int, not a bool
        {"distribution_types": ["bonus"]},  # not a DistributionType
        {"distribution_types": "recurring"},  # must be a list, not a bare string
        {"tickers": "AAPL"},  # must be a list, not a bare string
        {"ex_dividend_date": "2025-01-01"},  # must be a date, not a string
        {"ex_dividend_date_gte": datetime(2025, 1, 1)},  # must be a date, not a datetime
        {"max_results": 0},  # must be a positive integer
        {"max_results": -5},  # must be a positive integer
        {"max_results": 10.5},  # must be an int
    ],
)
async def test_dividends_rejects_invalid_parameters(
    api: MassiveApi,
    httpx2_mock: HTTPXMock,
    bad_params: dict[str, Any],
) -> None:
    """An invalid query parameter raises before any request is made."""
    with pytest.raises(ValueError):  # noqa: PT011
        await api.dividends_api.get_dividends(**bad_params)
    assert not httpx2_mock.get_requests()
