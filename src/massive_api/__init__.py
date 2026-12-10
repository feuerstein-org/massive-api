"""Package allows for querying the Massive API using an async or sync interface."""

from massive_api._async.api.dividends import DividendsApi
from massive_api._async.api.reference import ReferenceApi
from massive_api._async.api.splits import SplitsApi
from massive_api._async.base import BaseMassiveApi
from massive_api._async.client import MassiveApi
from massive_api._async.config import MassiveApiConfig
from massive_api._sync.api.dividends import DividendsApi as SyncDividendsApi
from massive_api._sync.api.reference import ReferenceApi as SyncReferenceApi
from massive_api._sync.api.splits import SplitsApi as SyncSplitsApi
from massive_api._sync.base import BaseMassiveApi as SyncBaseMassiveApi
from massive_api._sync.client import MassiveApi as SyncMassiveApi
from massive_api._sync.config import MassiveApiConfig as SyncMassiveApiConfig
from massive_api.models import (
    Dividend,
    Split,
    Ticker,
    TickerChange,
    TickerEvent,
    TickerEvents,
    TickerOverview,
)
from massive_api.params import (
    AdjustmentType,
    DistributionType,
    DividendFrequency,
    DividendSortField,
    Locale,
    Market,
    Order,
    SplitSortField,
    TickerEventType,
    TickerSortField,
)

__all__ = (
    "AdjustmentType",
    "BaseMassiveApi",
    "DistributionType",
    "Dividend",
    "DividendFrequency",
    "DividendSortField",
    "DividendsApi",
    "Locale",
    "Market",
    "MassiveApi",
    "MassiveApiConfig",
    "Order",
    "ReferenceApi",
    "Split",
    "SplitSortField",
    "SplitsApi",
    "SyncBaseMassiveApi",
    "SyncDividendsApi",
    "SyncMassiveApi",
    "SyncMassiveApiConfig",
    "SyncReferenceApi",
    "SyncSplitsApi",
    "Ticker",
    "TickerChange",
    "TickerEvent",
    "TickerEventType",
    "TickerEvents",
    "TickerOverview",
    "TickerSortField",
)
