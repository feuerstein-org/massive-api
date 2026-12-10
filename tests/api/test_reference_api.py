"""Test Reference API (all-tickers, ticker-overview, ticker-events)."""

from datetime import UTC, date, datetime
from typing import Any

import pytest
from conftest import with_defaults
from pydantic import ValidationError
from pytest_httpx2 import HTTPXMock
from spitzeisen import ResponseShapeError, UnknownValue

from massive_api import MassiveApi, Ticker, TickerEvents, TickerOverview

# The SDK always sends these unless the call overrides them.
DEFAULT_PARAMS = {"active": "true", "order": "asc", "sort": "ticker", "limit": "1000"}

SAMPLE_TICKER = {
    "ticker": "AAPL",
    "name": "Apple Inc.",
    "market": "stocks",
    "locale": "us",
    "primary_exchange": "XNAS",
    "type": "CS",
    "active": True,
    "currency_name": "usd",
    "cik": "0000320193",
    "composite_figi": "BBG000B9XRY4",
    "share_class_figi": "BBG001S5N8V8",
    "last_updated_utc": "2024-01-01T00:00:00Z",
}

SAMPLE_OVERVIEW = {
    "ticker": "AAPL",
    "name": "Apple Inc.",
    "market": "stocks",
    "locale": "us",
    "type": "CS",
    "active": True,
    "primary_exchange": "XNAS",
    "cik": "0000320193",
    "composite_figi": "BBG000B9XRY4",
    "currency_name": "usd",
    "market_cap": 3.0e12,
    "total_employees": 161000,
    "weighted_shares_outstanding": 15000000000,
    "share_class_shares_outstanding": 15000000000,
    "sic_code": "3571",
    "homepage_url": "https://www.apple.com",
    "description": "Apple designs consumer electronics.",
    "address": {"address1": "One Apple Park Way", "city": "Cupertino", "state": "CA", "postal_code": "95014"},
    "round_lot": 100,
    "list_date": "1980-12-12",
}

SAMPLE_EVENTS = {
    "name": "Meta Platforms, Inc.",
    "cik": "0001326801",
    "composite_figi": "BBG000MM2P62",
    "events": [
        {"type": "ticker_change", "date": "2022-06-09", "ticker_change": {"ticker": "META"}},
    ],
}


# All Tickers (list endpoint)
@pytest.mark.parametrize(
    ("kwargs", "expected_params"),
    [
        ({}, {}),  # Test default params
        ({"market": "stocks", "active": True}, {"market": "stocks"}),
        (
            {"ticker": "AAPL", "ticker_type": "CS", "date": date(2024, 1, 1), "max_results": 500},
            {"ticker": "AAPL", "type": "CS", "date": "2024-01-01", "limit": "500"},
        ),
        (
            {"active": False, "order": "desc", "sort": "name"},
            {"active": "false", "order": "desc", "sort": "name"},
        ),
        # max_results shrinks the page size so the single page is not over-fetched.
        ({"max_results": 10}, {"limit": "10"}),
        # ...but never above the API maximum.
        ({"max_results": 10000}, {"limit": "1000"}),
        # Range operators and identifier filters map to their dotted query params.
        (
            {"ticker_gte": "A", "ticker_lte": "B", "cusip": "037833100", "cik": "0000320193"},
            {"ticker.gte": "A", "ticker.lte": "B", "cusip": "037833100", "cik": "0000320193"},
        ),
        ({"ticker_gt": "A", "ticker_lt": "Z"}, {"ticker.gt": "A", "ticker.lt": "Z"}),
    ],
)
async def test_all_tickers_parameters(
    api: MassiveApi,
    httpx2_mock: HTTPXMock,
    kwargs: dict[str, Any],
    expected_params: dict[str, str],
) -> None:
    """get_all_tickers builds the correct endpoint and params."""
    httpx2_mock.add_response(json={"results": [SAMPLE_TICKER]})

    result = await api.reference_api.get_all_tickers(**kwargs)

    request = httpx2_mock.get_requests()[0]
    assert request.url.path == "/v3/reference/tickers"
    assert dict(request.url.params) == with_defaults(expected_params, DEFAULT_PARAMS)
    assert len(result) == 1
    assert isinstance(result[0], Ticker)


async def test_all_tickers_raw_returns_untouched_records(api: MassiveApi, httpx2_mock: HTTPXMock) -> None:
    """get_all_tickers_raw returns the untouched page dicts (no model conversion)."""
    httpx2_mock.add_response(json={"results": [SAMPLE_TICKER]})

    assert await api.reference_api.get_all_tickers_raw(market="stocks") == [SAMPLE_TICKER]


async def test_all_tickers_parses_typed_fields(api: MassiveApi, httpx2_mock: HTTPXMock) -> None:
    """A valid ticker parses into precise types (market/locale enums, datetime)."""
    httpx2_mock.add_response(json={"results": [SAMPLE_TICKER]})

    ticker = (await api.reference_api.get_all_tickers())[0]

    assert ticker.ticker == "AAPL"
    assert ticker.market == "stocks"
    assert ticker.locale == "us"
    assert ticker.active is True
    assert ticker.last_updated_utc == datetime(2024, 1, 1, tzinfo=UTC)


@pytest.mark.parametrize(
    "bad_record",
    [
        {**SAMPLE_TICKER, "market": "planets"},  # not a Market value
        {**SAMPLE_TICKER, "last_updated_utc": "not-a-timestamp"},  # unparseable datetime
        {k: v for k, v in SAMPLE_TICKER.items() if k != "ticker"},  # missing required ticker
        {k: v for k, v in SAMPLE_TICKER.items() if k != "active"},  # missing required active
    ],
)
async def test_all_tickers_validation_modes(
    api: MassiveApi,
    httpx2_mock: HTTPXMock,
    bad_record: dict[str, Any],
) -> None:
    """The Ticker model rejects a bad field: the "raise" default raises, and "skip" drops the row."""
    for _ in range(2):
        httpx2_mock.add_response(json={"results": [SAMPLE_TICKER, bad_record]})

    with pytest.raises(ValidationError):
        await api.reference_api.get_all_tickers()
    assert len(await api.reference_api.get_all_tickers(on_validation_error="skip")) == 1


@pytest.mark.parametrize("field", ["market", "locale"])
async def test_all_tickers_keeps_unknown_enum_values_when_allowed(
    api: MassiveApi,
    httpx2_mock: HTTPXMock,
    field: str,
) -> None:
    """With allow_unknown_enums, a new market or locale survives validation with its value."""
    api.config.allow_unknown_enums = True
    httpx2_mock.add_response(json={"results": [{**SAMPLE_TICKER, field: "brand_new"}]})

    ticker = (await api.reference_api.get_all_tickers(on_validation_error="raise"))[0]

    assert isinstance(getattr(ticker, field), UnknownValue)
    assert getattr(ticker, field) == "brand_new"


@pytest.mark.parametrize(
    "bad_params",
    [
        {"order": "dec"},  # not an Order ("asc"/"desc")
        {"market": "planets"},  # not a Market value
        {"sort": "volume"},  # not a TickerSortField
        {"date": "2024-01-01"},  # must be a date, not a string
        {"date": datetime(2024, 1, 1)},  # must be a date, not a datetime
        {"max_results": 0},  # must be a positive integer
        {"max_results": -5},  # must be a positive integer
        {"active": 1},  # must be a bool
    ],
)
async def test_all_tickers_rejects_invalid_parameters(
    api: MassiveApi,
    httpx2_mock: HTTPXMock,
    bad_params: dict[str, Any],
) -> None:
    """An invalid query parameter raises before any request is made."""
    with pytest.raises(ValueError):  # noqa: PT011
        await api.reference_api.get_all_tickers(**bad_params)
    assert not httpx2_mock.get_requests()


# --------------------------------------------------------------------------- #
# Ticker Overview (single-record endpoint)
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("kwargs", "expected_params"),
    [
        ({}, {}),
        ({"date": date(2024, 1, 1)}, {"date": "2024-01-01"}),
    ],
)
async def test_ticker_overview_parameters(
    api: MassiveApi,
    httpx2_mock: HTTPXMock,
    kwargs: dict[str, Any],
    expected_params: dict[str, str],
) -> None:
    """get_ticker_overview requests the right URL with the right params."""
    httpx2_mock.add_response(json={"results": SAMPLE_OVERVIEW})

    result = await api.reference_api.get_ticker_overview("AAPL", **kwargs)

    request = httpx2_mock.get_requests()[0]
    assert request.url.path == "/v3/reference/tickers/AAPL"
    assert dict(request.url.params) == expected_params
    assert isinstance(result, TickerOverview)


async def test_ticker_overview_encodes_the_ticker(api: MassiveApi, httpx2_mock: HTTPXMock) -> None:
    """A ticker with a slash stays one path segment."""
    httpx2_mock.add_response(json={"results": SAMPLE_OVERVIEW})

    await api.reference_api.get_ticker_overview("BF/B")

    assert httpx2_mock.get_requests()[0].url.raw_path == b"/v3/reference/tickers/BF%2FB"


async def test_ticker_overview_raw_returns_untouched_records(api: MassiveApi, httpx2_mock: HTTPXMock) -> None:
    """get_ticker_overview_raw returns the untouched `results` dict (no model conversion)."""
    httpx2_mock.add_response(json={"results": SAMPLE_OVERVIEW})

    assert await api.reference_api.get_ticker_overview_raw("AAPL") == SAMPLE_OVERVIEW


async def test_ticker_overview_returns_none_on_404(api: MassiveApi, httpx2_mock: HTTPXMock) -> None:
    """A 404 (unknown ticker) yields None rather than raising, for both the raw and typed methods."""
    for _ in range(2):
        httpx2_mock.add_response(status_code=404, json={"status": "NOT_FOUND"})

    assert await api.reference_api.get_ticker_overview_raw("NOPE") is None
    assert await api.reference_api.get_ticker_overview("NOPE") is None


async def test_ticker_overview_rejects_a_response_without_results(api: MassiveApi, httpx2_mock: HTTPXMock) -> None:
    """A successful response with no `results` is an error, not a missing ticker."""
    httpx2_mock.add_response(json={"status": "OK"})

    with pytest.raises(ResponseShapeError):
        await api.reference_api.get_ticker_overview("AAPL")


async def test_ticker_overview_parses_typed_fields(api: MassiveApi, httpx2_mock: HTTPXMock) -> None:
    """A valid overview parses into precise types and flattens the nested address."""
    httpx2_mock.add_response(json={"results": SAMPLE_OVERVIEW})

    result = await api.reference_api.get_ticker_overview("AAPL")

    assert result is not None
    assert result.market == "stocks"
    assert result.locale == "us"
    assert result.market_cap == 3.0e12
    assert result.total_employees == 161000
    assert result.list_date == date(1980, 12, 12)
    # Flattened from the nested `address` object.
    assert result.city == "Cupertino"
    assert result.postal_code == "95014"


@pytest.mark.parametrize(
    "bad_record",
    [
        {**SAMPLE_OVERVIEW, "market": "planets"},  # not a Market value
        {**SAMPLE_OVERVIEW, "list_date": "not-a-date"},  # unparseable date
        {k: v for k, v in SAMPLE_OVERVIEW.items() if k != "market"},  # missing required market
        {k: v for k, v in SAMPLE_OVERVIEW.items() if k != "name"},  # missing required name
        {k: v for k, v in SAMPLE_OVERVIEW.items() if k != "currency_name"},  # missing required currency_name
    ],
)
async def test_ticker_overview_validation_modes(
    api: MassiveApi,
    httpx2_mock: HTTPXMock,
    bad_record: dict[str, Any],
) -> None:
    """The TickerOverview model rejects a bad field: the "raise" default raises, and "skip" returns None."""
    for _ in range(2):
        httpx2_mock.add_response(json={"results": bad_record})

    with pytest.raises(ValidationError):
        await api.reference_api.get_ticker_overview("AAPL")
    assert await api.reference_api.get_ticker_overview("AAPL", on_validation_error="skip") is None


@pytest.mark.parametrize("field", ["market", "locale"])
async def test_ticker_overview_keeps_unknown_enum_values_when_allowed(
    api: MassiveApi,
    httpx2_mock: HTTPXMock,
    field: str,
) -> None:
    """With allow_unknown_enums, a new market or locale survives validation with its value."""
    api.config.allow_unknown_enums = True
    httpx2_mock.add_response(json={"results": {**SAMPLE_OVERVIEW, field: "brand_new"}})

    overview = await api.reference_api.get_ticker_overview("AAPL", on_validation_error="raise")

    assert isinstance(getattr(overview, field), UnknownValue)
    assert getattr(overview, field) == "brand_new"


@pytest.mark.parametrize(
    "bad_params",
    [
        {"date": "2024-01-01"},  # must be a date, not a string
        {"date": datetime(2024, 1, 1)},  # must be a date, not a datetime
    ],
)
async def test_ticker_overview_rejects_invalid_parameters(
    api: MassiveApi,
    httpx2_mock: HTTPXMock,
    bad_params: dict[str, Any],
) -> None:
    """An invalid query parameter raises before any request is made."""
    with pytest.raises(ValueError):  # noqa: PT011
        await api.reference_api.get_ticker_overview("AAPL", **bad_params)
    assert not httpx2_mock.get_requests()


# --------------------------------------------------------------------------- #
# Ticker Events (single-record endpoint)
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("kwargs", "expected_params"),
    [
        ({}, {}),
        ({"types": "ticker_change"}, {"types": "ticker_change"}),
    ],
)
async def test_ticker_events_parameters(
    api: MassiveApi,
    httpx2_mock: HTTPXMock,
    kwargs: dict[str, Any],
    expected_params: dict[str, str],
) -> None:
    """get_ticker_events requests the right URL with the right params."""
    httpx2_mock.add_response(json={"results": SAMPLE_EVENTS})

    result = await api.reference_api.get_ticker_events("META", **kwargs)

    request = httpx2_mock.get_requests()[0]
    assert request.url.path == "/vX/reference/tickers/META/events"
    assert dict(request.url.params) == expected_params
    assert isinstance(result, TickerEvents)


async def test_ticker_events_raw_returns_untouched_records(api: MassiveApi, httpx2_mock: HTTPXMock) -> None:
    """get_ticker_events_raw returns the untouched `results` dict (no model conversion)."""
    httpx2_mock.add_response(json={"results": SAMPLE_EVENTS})

    assert await api.reference_api.get_ticker_events_raw("META") == SAMPLE_EVENTS


async def test_ticker_events_returns_none_on_404(api: MassiveApi, httpx2_mock: HTTPXMock) -> None:
    """A 404 (unknown ticker) yields None rather than raising, for both the raw and typed methods."""
    for _ in range(2):
        httpx2_mock.add_response(status_code=404, json={"status": "NOT_FOUND"})

    assert await api.reference_api.get_ticker_events_raw("NOPE") is None
    assert await api.reference_api.get_ticker_events("NOPE") is None


async def test_ticker_events_parses_typed_fields(api: MassiveApi, httpx2_mock: HTTPXMock) -> None:
    """A valid response parses nested events into precise types (date, nested ticker_change)."""
    httpx2_mock.add_response(json={"results": SAMPLE_EVENTS})

    result = await api.reference_api.get_ticker_events("META")

    assert result is not None
    assert result.name == "Meta Platforms, Inc."
    assert len(result.events) == 1
    event = result.events[0]
    assert event.type == "ticker_change"
    assert event.date == date(2022, 6, 9)
    assert event.ticker_change is not None
    assert event.ticker_change.ticker == "META"


@pytest.mark.parametrize(
    "bad_record",
    [
        {**SAMPLE_EVENTS, "events": [{"type": "ticker_change", "date": "not-a-date"}]},  # unparseable event date
        {**SAMPLE_EVENTS, "events": [{"type": "ticker_change"}]},  # event missing required date
        {k: v for k, v in SAMPLE_EVENTS.items() if k != "name"},  # missing required name
        {k: v for k, v in SAMPLE_EVENTS.items() if k != "events"},  # missing required events
    ],
)
async def test_ticker_events_validation_modes(
    api: MassiveApi,
    httpx2_mock: HTTPXMock,
    bad_record: dict[str, Any],
) -> None:
    """The TickerEvents model rejects a bad field: the "raise" default raises, and "skip" returns None."""
    for _ in range(2):
        httpx2_mock.add_response(json={"results": bad_record})

    with pytest.raises(ValidationError):
        await api.reference_api.get_ticker_events("META")
    assert await api.reference_api.get_ticker_events("META", on_validation_error="skip") is None


async def test_ticker_events_rejects_invalid_parameters(api: MassiveApi, httpx2_mock: HTTPXMock) -> None:
    """An invalid query parameter raises before any request is made."""
    with pytest.raises(ValidationError):
        await api.reference_api.get_ticker_events("META", types="merger")  # type: ignore[arg-type]
    assert not httpx2_mock.get_requests()
