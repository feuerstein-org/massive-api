# Generated from src/massive_api/_async/ by build_sync.py -- do not edit.
# Change the async module and run `python build_sync.py`.
"""Main Massive API client."""

from massive_api._sync.api.dividends import DividendsApi
from massive_api._sync.api.reference import ReferenceApi
from massive_api._sync.api.splits import SplitsApi
from massive_api._sync.base import BaseMassiveApi


class MassiveApi(BaseMassiveApi):
    """
    Massive API Client Class

    This class is the main entry point for interacting with the Massive REST API.
    Either pass a MassiveApiConfig object or an api_key string to the constructor.

    After instantiation, access specific API endpoints via properties,
    e.g. `api.reference_api.get_all_tickers()` or `api.splits_api.get_splits()`.
    """

    @property
    def reference_api(self) -> ReferenceApi:
        """ReferenceApi client (all-tickers, ticker-overview, ticker-events)."""
        return self.api(ReferenceApi)

    @property
    def splits_api(self) -> SplitsApi:
        """SplitsApi client."""
        return self.api(SplitsApi)

    @property
    def dividends_api(self) -> DividendsApi:
        """DividendsApi client."""
        return self.api(DividendsApi)
