"""
Massive response models shared by the async and sync clients.

Official documentation:
  https://massive.com/docs/rest/stocks/corporate-actions/dividends
  https://massive.com/docs/rest/stocks/corporate-actions/splits
  https://massive.com/docs/rest/stocks/corporate-actions/ticker-events
  https://massive.com/docs/rest/stocks/tickers/all-tickers
  https://massive.com/docs/rest/stocks/tickers/ticker-overview
"""

import datetime as dt
from typing import TYPE_CHECKING

from pydantic import AliasPath, Field
from spitzeisen import SpitzeisenModel, UnknownValue

from massive_api.params import AdjustmentType, DistributionType, Locale, Market

# `allow_unknown_enums` defaults to False here, so a client only returns an `UnknownValue` if the caller
# opts in. Type checkers see the plain Literal, and callers who opt in must check for `UnknownValue` themselves.
if TYPE_CHECKING:
    type OpenEnum[T] = T
else:
    type OpenEnum[T] = T | UnknownValue


class Dividend(SpitzeisenModel):
    """
    A single cash dividend record from the Dividends endpoint.
    """

    ticker: str
    # ISO "yyyy-mm-dd" in the payload parsed into a real date.
    ex_dividend_date: dt.date
    # Original dividend amount per share in `currency`.
    cash_amount: float
    distribution_type: OpenEnum[DistributionType]
    # Expected payouts per year: 0 means non-recurring/irregular.
    frequency: int | None = None
    currency: str | None = None
    declaration_date: dt.date | None = None
    record_date: dt.date | None = None
    pay_date: dt.date | None = None
    # `cash_amount` restated on a current share basis (adjusted for later splits).
    split_adjusted_cash_amount: float | None = None
    # Cumulative factor used to offset dividend effects on historical prices.
    historical_adjustment_factor: float | None = None
    id: str | None = None


class Split(SpitzeisenModel):
    """
    A single stock split record from the Splits endpoint.
    """

    ticker: str
    # ISO "yyyy-mm-dd" in the payload parsed into a real date.
    execution_date: dt.date
    adjustment_type: OpenEnum[AdjustmentType]
    # Split ratio is `split_to`-for-`split_from` (e.g. 4-for-1 -> from=1, to=4).
    split_from: float
    split_to: float
    # Decimal factor used to adjust historical prices for this split (e.g. 0.017857).
    historical_adjustment_factor: float | None
    id: str | None


class Ticker(SpitzeisenModel):
    """A single ticker record from the All Tickers endpoint."""

    ticker: str
    active: bool
    name: str | None = None
    market: OpenEnum[Market] | None = None
    locale: OpenEnum[Locale] | None = None
    type: str | None = None
    primary_exchange: str | None = None
    currency_name: str | None = None
    currency_symbol: str | None = None
    base_currency_name: str | None = None
    base_currency_symbol: str | None = None
    cik: str | None = None
    composite_figi: str | None = None
    share_class_figi: str | None = None
    last_updated_utc: dt.datetime | None = None
    delisted_utc: dt.datetime | None = None


class TickerOverview(SpitzeisenModel):
    """Detailed company/ticker information from the Ticker Overview endpoint."""

    ticker: str
    name: str
    market: OpenEnum[Market]
    locale: OpenEnum[Locale]
    active: bool
    currency_name: str
    type: str | None = None
    primary_exchange: str | None = None
    cik: str | None = None
    composite_figi: str | None = None
    market_cap: float | None = None
    total_employees: int | None = None
    weighted_shares_outstanding: int | None = None
    share_class_shares_outstanding: int | None = None
    share_class_figi: str | None = None
    round_lot: int | None = None
    sic_code: str | None = None
    sic_description: str | None = None
    homepage_url: str | None = None
    description: str | None = None
    phone_number: str | None = None
    # Flattened from the nested `address` object in the response.
    address1: str | None = Field(default=None, validation_alias=AliasPath("address", "address1"))
    address2: str | None = Field(default=None, validation_alias=AliasPath("address", "address2"))
    city: str | None = Field(default=None, validation_alias=AliasPath("address", "city"))
    state: str | None = Field(default=None, validation_alias=AliasPath("address", "state"))
    postal_code: str | None = Field(default=None, validation_alias=AliasPath("address", "postal_code"))
    # Flattened from the nested `branding` object in the response.
    icon_url: str | None = Field(default=None, validation_alias=AliasPath("branding", "icon_url"))
    logo_url: str | None = Field(default=None, validation_alias=AliasPath("branding", "logo_url"))
    list_date: dt.date | None = None
    delisted_utc: dt.datetime | None = None
    last_updated_utc: dt.datetime | None = None
    ticker_root: str | None = None
    ticker_suffix: str | None = None


class TickerChange(SpitzeisenModel):
    """The new ticker recorded by a ticker_change event."""

    ticker: str


class TickerEvent(SpitzeisenModel):
    """A single corporate event (e.g. a ticker change) in a ticker's history."""

    type: str
    date: dt.date
    # Present for `ticker_change` events; absent for other event types.
    ticker_change: TickerChange | None = None


class TickerEvents(SpitzeisenModel):
    """History of corporate events for a ticker from the Ticker Events endpoint."""

    name: str
    events: list[TickerEvent]
    figi: str | None = None
    cik: str | None = None
    composite_figi: str | None = None
