# Generated from src/massive_api/_async/ by build_sync.py -- do not edit.
# Change the async module and run `python build_sync.py`.
"""
Stock Splits API endpoint.

Official documentation: https://massive.com/docs/rest/stocks/corporate-actions/splits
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
from massive_api.models import Split
from massive_api.params import AdjustmentType, Order, SplitSortField

SPLITS_MAX_PAGE_SIZE = 5000

_SPLITS = SpitzeisenOperationSpec(path="/stocks/v1/splits", pagination=CursorPagination())


class SplitsApi(BaseMassiveApi):
    """Splits endpoint: historical stock split events with adjustment factors."""

    def get_splits_raw(
        self,
        *,
        ticker: str | None = None,
        execution_date: date | None = None,
        execution_date_gt: date | None = None,
        execution_date_gte: date | None = None,
        execution_date_lt: date | None = None,
        execution_date_lte: date | None = None,
        adjustment_types: Sequence[AdjustmentType] | None = None,
        max_results: int | None = None,
        sort: SplitSortField = "execution_date",
        order: Order = "desc",
    ) -> list[JsonObject]:
        """
        Fetch splits across pages as raw JSON dicts (no validation).

        Docs: https://massive.com/docs/rest/stocks/corporate-actions/splits

        See `get_splits` for the meaning of each parameter.
        """
        max_results = self.validate_input(max_results, int)
        adjustment_types = self.validate_input(adjustment_types, Sequence[AdjustmentType])
        return self.get_records(
            _SPLITS,
            params=serialize_query_map(
                {
                    "ticker": ticker,
                    "execution_date": self.validate_input(execution_date, date),
                    "execution_date.gt": self.validate_input(execution_date_gt, date),
                    "execution_date.gte": self.validate_input(execution_date_gte, date),
                    "execution_date.lt": self.validate_input(execution_date_lt, date),
                    "execution_date.lte": self.validate_input(execution_date_lte, date),
                    "adjustment_type.any_of": ",".join(adjustment_types) if adjustment_types else None,
                    # This endpoint has no `order` param: direction is a `.asc`/`.desc` suffix on `sort`.
                    "sort": f"{self.validate_input(sort, SplitSortField)}.{self.validate_input(order, Order)}",
                    "limit": resolve_page_size(max_results, SPLITS_MAX_PAGE_SIZE),
                },
            ),
            max_results=max_results,
        )

    def get_splits(
        self,
        *,
        ticker: str | None = None,
        execution_date: date | None = None,
        execution_date_gt: date | None = None,
        execution_date_gte: date | None = None,
        execution_date_lt: date | None = None,
        execution_date_lte: date | None = None,
        adjustment_types: Sequence[AdjustmentType] | None = None,
        max_results: int | None = None,
        sort: SplitSortField = "execution_date",
        order: Order = "desc",
        on_validation_error: ValidationMode | None = None,
    ) -> list[Split]:
        """
        Get stock splits (across pages, up to `max_results`), validated into `Split` models.

        Docs: https://massive.com/docs/rest/stocks/corporate-actions/splits

        Args:
            ticker: Exact ticker symbol to match.
            execution_date: Exact split execution date.
            execution_date_gt: Splits executed strictly after this date.
            execution_date_gte: Splits executed on or after this date.
            execution_date_lt: Splits executed strictly before this date.
            execution_date_lte: Splits executed on or before this date.
            adjustment_types: Filter by any of the given adjustment types. A list of
                `AdjustmentType` values ("forward_split", "reverse_split", "stock_dividend");
                pass a single-element list to match one type, e.g. ["forward_split"].
            max_results: Maximum total records to return (None = no cap).
            sort: Field to sort by. One of the `SplitSortField` values (defaults to "execution_date").
            order: Sort direction for `sort`, "asc" or "desc" (an `Order` value). Requires
                `sort` to be set, defaults to "desc".
            on_validation_error: Override the config default ("raise" or "skip") for this call.

        Returns:
            A list of `Split` models (at most `max_results`).

        Raises:
            pydantic.ValidationError: Invalid arguments when `validate_inputs` is True, or an
                invalid record when the effective validation mode is "raise".
            ValueError: If `max_results` is below 1.
            SpitzeisenError: Invalid response shape, HTTP error, transport error etc.

        """
        records = self.get_splits_raw(
            ticker=ticker,
            execution_date=execution_date,
            execution_date_gt=execution_date_gt,
            execution_date_gte=execution_date_gte,
            execution_date_lt=execution_date_lt,
            execution_date_lte=execution_date_lte,
            adjustment_types=adjustment_types,
            order=order,
            max_results=max_results,
            sort=sort,
        )
        return self.validate_records(records, Split, mode=on_validation_error)
