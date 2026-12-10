"""Tests for the Massive-specific wiring on top of spitzeisen: config, client, and pagination."""

from datetime import date
from typing import assert_type

import pytest
from pytest_httpx2 import HTTPXMock
from spitzeisen import NoLimit
from spitzeisen.testing import SyncApiFactory
from steindamm import AsyncTokenBucket

from massive_api import (
    AdjustmentType,
    BaseMassiveApi,
    DistributionType,
    Dividend,
    DividendsApi,
    Locale,
    Market,
    MassiveApi,
    MassiveApiConfig,
    ReferenceApi,
    Split,
    SplitsApi,
    SyncMassiveApi,
    SyncMassiveApiConfig,
    Ticker,
    TickerOverview,
)

API_ENDPOINTS = [
    ("reference_api", ReferenceApi),
    ("splits_api", SplitsApi),
    ("dividends_api", DividendsApi),
]

LIST_ENDPOINTS = [
    ("reference_api", "get_all_tickers_raw", "/v3/reference/tickers"),
    ("splits_api", "get_splits_raw", "/stocks/v1/splits"),
    ("dividends_api", "get_dividends_raw", "/stocks/v1/dividends"),
]


def test_base_massive_api_requires_config_or_api_key() -> None:
    """A config or an api_key is required, and the config wins when both are passed."""
    config = MassiveApiConfig(api_key="from-config")
    assert BaseMassiveApi(config=config, api_key="ignored").config is config
    assert BaseMassiveApi(api_key="test").config.api_key == "test"

    with pytest.raises(ValueError, match="Either config or api_key must be provided"):
        BaseMassiveApi()


def test_api_key_is_not_in_repr() -> None:
    """Printing a config must not expose the credential."""
    assert "secret-key" not in repr(MassiveApiConfig(api_key="secret-key"))


def test_default_limiter_is_100_per_second_and_shared_by_api_key() -> None:
    """Configs with one API key draw from one bucket, whose name does not expose the key."""
    first = MassiveApiConfig(api_key="key-a").limiter
    second = MassiveApiConfig(api_key="key-a").limiter
    other = MassiveApiConfig(api_key="key-b").limiter
    assert isinstance(first, AsyncTokenBucket)
    assert isinstance(second, AsyncTokenBucket)
    assert isinstance(other, AsyncTokenBucket)

    assert first.capacity == 100
    assert first.refill_amount / first.refill_frequency == pytest.approx(100)
    assert first.name == second.name != other.name
    assert "key-a" not in first.name


def test_supplied_limiter_replaces_the_default() -> None:
    """Passing a limiter opts out of the default bucket."""
    limiter = NoLimit()
    assert MassiveApiConfig(api_key="test", limiter=limiter).limiter is limiter


def test_enum_fields_type_check_as_plain_literals() -> None:
    """Pyright checks these calls, so `UnknownValue` in a field's static type fails pre-commit."""
    ticker = Ticker(ticker="A", active=True, market="stocks", locale="us")
    overview = TickerOverview(ticker="A", name="n", market="stocks", locale="us", active=True, currency_name="usd")
    split = Split(
        ticker="A",
        execution_date=date(2020, 8, 31),
        adjustment_type="forward_split",
        split_from=1,
        split_to=4,
        historical_adjustment_factor=None,
        id=None,
    )
    dividend = Dividend(ticker="A", ex_dividend_date=date(2025, 8, 11), cash_amount=0.26, distribution_type="recurring")

    assert_type(ticker.market, Market | None)
    assert_type(ticker.locale, Locale | None)
    assert_type(overview.market, Market)
    assert_type(overview.locale, Locale)
    assert_type(split.adjustment_type, AdjustmentType)
    assert_type(dividend.distribution_type, DistributionType)


@pytest.mark.parametrize(("api_property_name", "api_class"), API_ENDPOINTS)
def test_endpoint_properties_share_the_client_config(api_property_name: str, api_class: type) -> None:
    """Each endpoint property returns its cached group, built on the client's config."""
    api = MassiveApi(api_key="test")

    endpoint = getattr(api, api_property_name)

    assert isinstance(endpoint, api_class)
    assert endpoint.config is api.config
    assert getattr(api, api_property_name) is endpoint


@pytest.mark.parametrize(("group", "method", "path"), LIST_ENDPOINTS)
async def test_list_endpoints_follow_next_url_with_only_the_cursor(
    api: MassiveApi,
    httpx2_mock: HTTPXMock,
    group: str,
    method: str,
    path: str,
) -> None:
    """Massive encodes the filters in the cursor, so later pages send the cursor alone."""
    url = f"https://api.massive.com{path}"
    httpx2_mock.add_response(json={"results": [{"id": "a"}], "next_url": f"{url}?cursor=page2"})
    httpx2_mock.add_response(json={"results": [{"id": "b"}]})

    records = await getattr(getattr(api, group), method)(ticker="AAPL")

    assert records == [{"id": "a"}, {"id": "b"}]
    first, second = httpx2_mock.get_requests()
    assert first.url.path == second.url.path == path
    assert first.url.host == "api.massive.com"
    assert dict(first.url.params)["ticker"] == "AAPL"
    assert dict(second.url.params) == {"cursor": "page2"}
    assert first.headers["Authorization"] == second.headers["Authorization"] == "Bearer test-key"


def test_sync_client_end_to_end(sync_api_factory: SyncApiFactory, httpx2_mock: HTTPXMock) -> None:
    """The generated client pages, validates, and maps a 404 to None, using its own default bucket."""
    api = sync_api_factory.create(SyncMassiveApi, config=SyncMassiveApiConfig(api_key="sync-key", max_retries=0))
    httpx2_mock.add_response(
        json={
            "results": [{"ticker": "AAPL", "active": True}],
            "next_url": "https://api.massive.com/v3/reference/tickers?cursor=page2",
        },
    )
    httpx2_mock.add_response(json={"results": [{"ticker": "MSFT", "active": True}]})
    httpx2_mock.add_response(
        json={
            "results": {
                "ticker": "AAPL",
                "name": "Apple Inc.",
                "market": "stocks",
                "locale": "us",
                "active": True,
                "currency_name": "usd",
            },
        },
    )
    httpx2_mock.add_response(status_code=404, json={"status": "NOT_FOUND"})

    tickers = api.reference_api.get_all_tickers()
    overview = api.reference_api.get_ticker_overview("AAPL")
    missing = api.reference_api.get_ticker_events("NOPE")

    assert [ticker.ticker for ticker in tickers] == ["AAPL", "MSFT"]
    assert isinstance(overview, TickerOverview)
    assert missing is None
    assert httpx2_mock.get_requests()[0].headers["Authorization"] == "Bearer sync-key"
