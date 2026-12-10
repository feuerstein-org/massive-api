# Generated from src/massive_api/_async/ by build_sync.py -- do not edit.
# Change the async module and run `python build_sync.py`.
"""
Reference data API endpoints (tickers, ticker overview, ticker events).

Official documentation:
  https://massive.com/docs/rest/stocks/corporate-actions/ticker-events
  https://massive.com/docs/rest/stocks/tickers/all-tickers
  https://massive.com/docs/rest/stocks/tickers/ticker-overview
"""

import datetime as dt

from spitzeisen import (
    CursorPagination,
    JsonObject,
    SpitzeisenOperationSpec,
    ValidationMode,
    resolve_page_size,
    serialize_path_param,
    serialize_query_map,
)

from massive_api._sync.base import BaseMassiveApi
from massive_api.models import Ticker, TickerEvents, TickerOverview
from massive_api.params import Market, Order, TickerEventType, TickerSortField

TICKERS_MAX_PAGE_SIZE = 1000

_ALL_TICKERS = SpitzeisenOperationSpec(path="/v3/reference/tickers", pagination=CursorPagination())
_TICKER_OVERVIEW = SpitzeisenOperationSpec(path="/v3/reference/tickers/{ticker}")
_TICKER_EVENTS = SpitzeisenOperationSpec(path="/vX/reference/tickers/{ticker_id}/events")


class ReferenceApi(BaseMassiveApi):
    """Reference data endpoints: All Tickers, Ticker Overview, and Ticker Events."""

    def get_all_tickers_raw(  # noqa: PLR0913
        self,
        *,
        ticker: str | None = None,
        ticker_gt: str | None = None,
        ticker_gte: str | None = None,
        ticker_lt: str | None = None,
        ticker_lte: str | None = None,
        ticker_type: str | None = None,
        active: bool = True,
        market: Market | None = None,
        exchange: str | None = None,
        cusip: str | None = None,
        cik: str | None = None,
        date: dt.date | None = None,
        search: str | None = None,
        max_results: int | None = None,
        sort: TickerSortField = "ticker",
        order: Order = "asc",
    ) -> list[JsonObject]:
        """
        Fetch tickers across pages as raw JSON dicts (no validation).

        Only available for tickers active at the date queried.

        Docs: https://massive.com/docs/rest/stocks/tickers/all-tickers

        See `get_all_tickers` for the meaning of each parameter.
        """
        max_results = self.validate_input(max_results, int)
        return self.get_records(
            _ALL_TICKERS,
            params=serialize_query_map(
                {
                    "ticker": ticker,
                    "ticker.gt": ticker_gt,
                    "ticker.gte": ticker_gte,
                    "ticker.lt": ticker_lt,
                    "ticker.lte": ticker_lte,
                    "type": ticker_type,
                    "market": self.validate_input(market, Market),
                    "exchange": exchange,
                    "cusip": cusip,
                    "cik": cik,
                    "active": self.validate_input(active, bool),
                    "date": self.validate_input(date, dt.date),
                    "search": search,
                    "order": self.validate_input(order, Order),
                    "limit": resolve_page_size(max_results, TICKERS_MAX_PAGE_SIZE),
                    "sort": self.validate_input(sort, TickerSortField),
                },
            ),
            max_results=max_results,
        )

    def get_all_tickers(  # noqa: PLR0913
        self,
        *,
        ticker: str | None = None,
        ticker_gt: str | None = None,
        ticker_gte: str | None = None,
        ticker_lt: str | None = None,
        ticker_lte: str | None = None,
        ticker_type: str | None = None,
        active: bool = True,
        market: Market | None = None,
        exchange: str | None = None,
        cusip: str | None = None,
        cik: str | None = None,
        date: dt.date | None = None,
        search: str | None = None,
        max_results: int | None = None,
        sort: TickerSortField = "ticker",
        order: Order = "asc",
        on_validation_error: ValidationMode | None = None,
    ) -> list[Ticker]:
        """
        Get tickers (across pages, up to `max_results`), validated into `Ticker` models.

        Only available for tickers active at the date queried.

        Docs: https://massive.com/docs/rest/stocks/tickers/all-tickers

        Args:
            ticker: Exact ticker symbol to match.
            ticker_gt: Return tickers greater than this symbol (range scan).
            ticker_gte: Return tickers greater than or equal to this symbol.
            ticker_lt: Return tickers less than this symbol.
            ticker_lte: Return tickers less than or equal to this symbol.
            ticker_type: Filter by ticker type (e.g. "CS", "ETF") - by default all types.
            market: Filter by market. One of the `Market` values (e.g. "stocks") - by default all markets.
            exchange: Filter by primary exchange (ISO 10383 MIC code) - by default all exchanges.
            cusip: Filter by CUSIP (note: not returned in the response for legal reasons) - by default query all CUSIPs.
            cik: Filter by SEC Central Index Key (CIK) - by default query all CIKs.
            active: Whether to return active (True and default) or delisted (False) tickers.
            date: Point-in-time date for the ticker universe - by default latest date.
            search: Case-insensitive search over ticker and name.
            max_results: Maximum total records to return.
            sort: Field to sort by. One of the `TickerSortField` values. Defaults to "ticker".
            order: Sort direction, "asc" or "desc" (an `Order` value). Defaults to "asc".
            on_validation_error: Override the config default ("raise" or "skip") for this call.

        Returns:
            A list of `Ticker` models (at most `max_results`).

        Raises:
            pydantic.ValidationError: Invalid arguments when `validate_inputs` is True, or an
                invalid record when the effective validation mode is "raise".
            ValueError: If `max_results` is below 1.
            SpitzeisenError: Invalid response shape, HTTP error, transport error etc.

        """
        records = self.get_all_tickers_raw(
            ticker=ticker,
            ticker_gt=ticker_gt,
            ticker_gte=ticker_gte,
            ticker_lt=ticker_lt,
            ticker_lte=ticker_lte,
            ticker_type=ticker_type,
            market=market,
            exchange=exchange,
            cusip=cusip,
            cik=cik,
            active=active,
            date=date,
            search=search,
            order=order,
            max_results=max_results,
            sort=sort,
        )
        return self.validate_records(records, Ticker, mode=on_validation_error)

    def get_ticker_overview_raw(
        self,
        ticker: str,
        *,
        date: dt.date | None = None,
    ) -> JsonObject | None:
        """
        Fetch the raw JSON `results` object for a single ticker (no validation).

        Returns None if the ticker does not exist (HTTP 404).

        Docs: https://massive.com/docs/rest/stocks/tickers/ticker-overview
        """
        return self.get_object(
            _TICKER_OVERVIEW,
            result_key="results",
            not_found_ok=True,
            params=serialize_query_map({"date": self.validate_input(date, dt.date)}),
            ticker=serialize_path_param(ticker),
        )

    def get_ticker_overview(
        self,
        ticker: str,
        *,
        date: dt.date | None = None,
        on_validation_error: ValidationMode | None = None,
    ) -> TickerOverview | None:
        """
        Get detailed information for a single ticker, validated into a `TickerOverview`.

        Docs: https://massive.com/docs/rest/stocks/tickers/ticker-overview

        Args:
            ticker: Case-sensitive ticker symbol (e.g. "AAPL").
            date: Optional point-in-time date, defaults to latest.
            on_validation_error: Override the config default ("raise" or "skip") for this call.

        Returns:
            A validated `TickerOverview`, or None if the ticker does not exist (HTTP 404) or
            validation fails under "skip".

        Raises:
            pydantic.ValidationError: Invalid arguments when `validate_inputs` is True, or an
                invalid response when the effective validation mode is "raise".
            SpitzeisenError: Invalid response shape, HTTP error, transport error etc.

        """
        raw = self.get_ticker_overview_raw(ticker, date=date)
        if raw is None:
            return None
        return self.validate_record(raw, TickerOverview, mode=on_validation_error)

    def get_ticker_events_raw(
        self,
        ticker_id: str,
        *,
        types: TickerEventType | None = None,
    ) -> JsonObject | None:
        """
        Fetch the raw JSON `results` object of ticker events (no validation).

        Returns None if the ticker does not exist (HTTP 404).

        Docs: https://massive.com/docs/rest/stocks/corporate-actions/ticker-events
        """
        return self.get_object(
            _TICKER_EVENTS,
            result_key="results",
            not_found_ok=True,
            params=serialize_query_map({"types": self.validate_input(types, TickerEventType)}),
            ticker_id=serialize_path_param(ticker_id),
        )

    def get_ticker_events(
        self,
        ticker_id: str,
        *,
        types: TickerEventType | None = None,
        on_validation_error: ValidationMode | None = None,
    ) -> TickerEvents | None:
        """
        Get the corporate-event history for a ticker, validated into `TickerEvents`.

        Docs: https://massive.com/docs/rest/stocks/corporate-actions/ticker-events

        Args:
            ticker_id: A ticker symbol, CUSIP, or Composite FIGI.
            types: Event type to include. A `TickerEventType` value (e.g. "ticker_change").
            on_validation_error: Override the config default ("raise" or "skip") for this call.

        Returns:
            A validated `TickerEvents`, or None if the ticker does not exist (HTTP 404) or
            validation fails under "skip".

        Raises:
            pydantic.ValidationError: Invalid arguments when `validate_inputs` is True, or an
                invalid response when the effective validation mode is "raise".
            SpitzeisenError: Invalid response shape, HTTP error, transport error etc.

        """
        raw = self.get_ticker_events_raw(ticker_id, types=types)
        if raw is None:
            return None
        return self.validate_record(raw, TickerEvents, mode=on_validation_error)
