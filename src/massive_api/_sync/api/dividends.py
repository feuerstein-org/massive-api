# Generated from src/massive_api/_async/ by build_sync.py -- do not edit.
# Change the async module and run `python build_sync.py`.
"""
Dividends API endpoint.

Official documentation: https://massive.com/docs/rest/stocks/corporate-actions/dividends
"""

from collections.abc import Sequence
from datetime import date

from spitzeisen import (
    CursorPagination,
    JsonObject,
    SpitzeisenOperationSpec,
    ValidationMode,
    resolve_page_size,
    serialize_query_map,
)

from massive_api._sync.base import BaseMassiveApi
from massive_api.models import Dividend
from massive_api.params import DistributionType, DividendFrequency, DividendSortField, Order

DIVIDENDS_MAX_PAGE_SIZE = 5000

_DIVIDENDS = SpitzeisenOperationSpec(path="/stocks/v1/dividends", pagination=CursorPagination())


class DividendsApi(BaseMassiveApi):
    """Dividends endpoint: historical cash dividend distributions with adjustment factors."""

    def get_dividends_raw(  # noqa: PLR0913
        self,
        *,
        ticker: str | None = None,
        tickers: Sequence[str] | None = None,
        ticker_gt: str | None = None,
        ticker_gte: str | None = None,
        ticker_lt: str | None = None,
        ticker_lte: str | None = None,
        ex_dividend_date: date | None = None,
        ex_dividend_date_gt: date | None = None,
        ex_dividend_date_gte: date | None = None,
        ex_dividend_date_lt: date | None = None,
        ex_dividend_date_lte: date | None = None,
        frequency: DividendFrequency | None = None,
        frequency_gt: int | None = None,
        frequency_gte: int | None = None,
        frequency_lt: int | None = None,
        frequency_lte: int | None = None,
        distribution_types: Sequence[DistributionType] | None = None,
        max_results: int | None = None,
        sort: DividendSortField = "ticker",
        order: Order = "asc",
    ) -> list[JsonObject]:
        """
        Fetch dividends across pages as raw JSON dicts (no validation).

        Docs: https://massive.com/docs/rest/stocks/corporate-actions/dividends

        See `get_dividends` for the meaning of each parameter.
        """
        max_results = self.validate_input(max_results, int)
        tickers = self.validate_input(tickers, Sequence[str])
        distribution_types = self.validate_input(distribution_types, Sequence[DistributionType])
        return self.get_records(
            _DIVIDENDS,
            params=serialize_query_map(
                {
                    "ticker": ticker,
                    "ticker.any_of": ",".join(tickers) if tickers else None,
                    "ticker.gt": ticker_gt,
                    "ticker.gte": ticker_gte,
                    "ticker.lt": ticker_lt,
                    "ticker.lte": ticker_lte,
                    "ex_dividend_date": self.validate_input(ex_dividend_date, date),
                    "ex_dividend_date.gt": self.validate_input(ex_dividend_date_gt, date),
                    "ex_dividend_date.gte": self.validate_input(ex_dividend_date_gte, date),
                    "ex_dividend_date.lt": self.validate_input(ex_dividend_date_lt, date),
                    "ex_dividend_date.lte": self.validate_input(ex_dividend_date_lte, date),
                    "frequency": self.validate_input(frequency, DividendFrequency),
                    "frequency.gt": self.validate_input(frequency_gt, int),
                    "frequency.gte": self.validate_input(frequency_gte, int),
                    "frequency.lt": self.validate_input(frequency_lt, int),
                    "frequency.lte": self.validate_input(frequency_lte, int),
                    "distribution_type.any_of": ",".join(distribution_types) if distribution_types else None,
                    # This endpoint has no `order` param: direction is a `.asc`/`.desc` suffix on `sort`.
                    "sort": f"{self.validate_input(sort, DividendSortField)}.{self.validate_input(order, Order)}",
                    "limit": resolve_page_size(max_results, DIVIDENDS_MAX_PAGE_SIZE),
                },
            ),
            max_results=max_results,
        )

    def get_dividends(  # noqa: PLR0913
        self,
        *,
        ticker: str | None = None,
        tickers: Sequence[str] | None = None,
        ticker_gt: str | None = None,
        ticker_gte: str | None = None,
        ticker_lt: str | None = None,
        ticker_lte: str | None = None,
        ex_dividend_date: date | None = None,
        ex_dividend_date_gt: date | None = None,
        ex_dividend_date_gte: date | None = None,
        ex_dividend_date_lt: date | None = None,
        ex_dividend_date_lte: date | None = None,
        frequency: DividendFrequency | None = None,
        frequency_gt: int | None = None,
        frequency_gte: int | None = None,
        frequency_lt: int | None = None,
        frequency_lte: int | None = None,
        distribution_types: Sequence[DistributionType] | None = None,
        max_results: int | None = None,
        sort: DividendSortField = "ticker",
        order: Order = "asc",
        on_validation_error: ValidationMode | None = None,
    ) -> list[Dividend]:
        """
        Get cash dividends (across pages, up to `max_results`), validated into `Dividend` models.

        Docs: https://massive.com/docs/rest/stocks/corporate-actions/dividends

        Args:
            ticker: Exact ticker symbol to match.
            tickers: Match any of the given ticker symbols (the API's `ticker.any_of`).
            ticker_gt: Return tickers greater than this symbol (range scan).
            ticker_gte: Return tickers greater than or equal to this symbol.
            ticker_lt: Return tickers less than this symbol.
            ticker_lte: Return tickers less than or equal to this symbol.
            ex_dividend_date: Exact ex-dividend date.
            ex_dividend_date_gt: Ex-dividend date strictly after this date.
            ex_dividend_date_gte: Ex-dividend date on or after this date.
            ex_dividend_date_lt: Ex-dividend date strictly before this date.
            ex_dividend_date_lte: Ex-dividend date on or before this date.
            frequency: Exact payout cadence. One of the `DividendFrequency` values
                (0 = non-recurring, 1 = annual, 4 = quarterly, 12 = monthly, ...).
            frequency_gt: Payouts per year strictly greater than this value.
            frequency_gte: Payouts per year greater than or equal to this value.
            frequency_lt: Payouts per year strictly less than this value.
            frequency_lte: Payouts per year less than or equal to this value.
            distribution_types: Filter by any of the given distribution types. A list of
                `DistributionType` values ("recurring", "special", "supplemental",
                "irregular", "unknown"); pass a single-element list to match one type.
            max_results: Maximum total records to return (None = no cap).
            sort: Field to sort by. One of the `DividendSortField` values (e.g. "ex_dividend_date").
            order: Sort direction for `sort`, "asc" or "desc" (an `Order` value). Requires
                `sort` to be set, defaults to "asc".
            on_validation_error: Override the config default ("raise" or "skip") for this call.

        Returns:
            A list of `Dividend` models (at most `max_results`).

        Raises:
            pydantic.ValidationError: Invalid arguments when `validate_inputs` is True, or an
                invalid record when the effective validation mode is "raise".
            ValueError: If `max_results` is below 1.
            SpitzeisenError: Invalid response shape, HTTP error, transport error etc.

        """
        records = self.get_dividends_raw(
            ticker=ticker,
            tickers=tickers,
            ticker_gt=ticker_gt,
            ticker_gte=ticker_gte,
            ticker_lt=ticker_lt,
            ticker_lte=ticker_lte,
            ex_dividend_date=ex_dividend_date,
            ex_dividend_date_gt=ex_dividend_date_gt,
            ex_dividend_date_gte=ex_dividend_date_gte,
            ex_dividend_date_lt=ex_dividend_date_lt,
            ex_dividend_date_lte=ex_dividend_date_lte,
            frequency=frequency,
            frequency_gt=frequency_gt,
            frequency_gte=frequency_gte,
            frequency_lt=frequency_lt,
            frequency_lte=frequency_lte,
            distribution_types=distribution_types,
            order=order,
            max_results=max_results,
            sort=sort,
        )
        return self.validate_records(records, Dividend, mode=on_validation_error)
