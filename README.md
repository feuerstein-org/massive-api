# massive-api

An async and sync Python client for the [Massive](https://massive.com/) financial-data REST API, with smooth built-in rate limiting, cursor pagination, and pydantic validation. It is built on [spitzeisen](https://github.com/feuerstein-org/spitzeisen), which handles the HTTP requests, retries, rate limiting, and pagination. This is an individual project and is not associated with or sponsored by Massive.

## Installation

```bash
pip install massive-py
```

## Quick Start

```python
import asyncio
from massive_api import MassiveApi


async def main():
    async with MassiveApi(api_key="YOUR_API_KEY") as api:
        # All tickers (paginated automatically, validated into models)
        tickers = await api.reference_api.get_all_tickers(market="stocks", active=True)
        print(len(tickers), "tickers")

        # Single ticker overview
        overview = await api.reference_api.get_ticker_overview("AAPL")
        print(overview.market_cap, overview.total_employees)

        # Corporate events (e.g. ticker changes)
        events = await api.reference_api.get_ticker_events("META")

        # Stock splits (paginated automatically)
        splits = await api.splits_api.get_splits(ticker="AAPL")


asyncio.run(main())
```

For blocking code, use `SyncMassiveApi` and `SyncMassiveApiConfig`. The methods are the same, without `await`:

```python
from massive_api import SyncMassiveApi

with SyncMassiveApi(api_key="YOUR_API_KEY") as api:
    splits = api.splits_api.get_splits(ticker="AAPL")
```

## Supported APIs

| Accessor | Method | Massive endpoint |
| --- | --- | --- |
| `reference_api` | `get_all_tickers(...)` | `GET /v3/reference/tickers` |
| `reference_api` | `get_ticker_overview(ticker, ...)` | `GET /v3/reference/tickers/{ticker}` |
| `reference_api` | `get_ticker_events(ticker_id, ...)` | `GET /vX/reference/tickers/{id}/events` |
| `splits_api` | `get_splits(...)` | `GET /stocks/v1/splits` |
| `dividends_api` | `get_dividends(...)` | `GET /stocks/v1/dividends` |

More endpoints are coming soon. Contributions are welcome - see [Contributing](#contributing).

## Config

By default, a single in-memory token bucket enforces **100 requests every second** with smooth refill. Bucket capacity equals one period's allowance, so it tolerates a burst of 100 requests before settling to the steady rate. Every request - including each page of a paginated result and each retry - draws one token.
Replace it by passing a `limiter` to `MassiveApiConfig`:

```python
from massive_api import MassiveApiConfig
from spitzeisen import single_bucket

config = MassiveApiConfig(
    api_key="YOUR_API_KEY",
    # 100 requests per 1 second, raise MaxSleepExceededError beyond a 60 second wait
    # connection=redis_conn: optional, distributed rate limiting via redis.asyncio
    limiter=single_bucket("massive", 100, 1, max_sleep=60),
    max_retries=3,  # exponential backoff on HTTP 429, 5xx, and transport errors
    request_timeout=30,  # per-request timeout in seconds
)
```

Sync clients use `sync_single_bucket`. Pass `NoLimit()` to send requests without rate limiting.

For the Massive **basic free tier** (5 requests/minute), set:

```python
config = MassiveApiConfig(
    api_key="YOUR_API_KEY",
    limiter=single_bucket("massive", 5, 60),
    retry_backoff_floor=12,
)
```

Requests that receive HTTP 429 are retried up to `max_retries` with exponential backoff (1s, 2s, 4s, …), floored at `retry_backoff_floor`. On a slow tier, set the floor to the token-refill interval so each retry waits long enough for the next token. On the 5/minute free tier, each retry then waits at least 12s rather than earning another 429.

Transient server faults (HTTP 5xx) and transport failures (timeouts, connection errors) are retried the same way. If a 5xx persists past `max_retries`, the final `ServerError` is raised; persistent transport failures raise `TransportError`; persistent 429s raise `MaxRetriesExceededError`.

Each request times out after `request_timeout` seconds (default 30), including when you supply your own `httpx2` client.

See [`SpitzeisenConfig`](https://github.com/feuerstein-org/spitzeisen) for the remaining settings.

## Shared HTTP client & rate limiter

Everything built from one `MassiveApiConfig` - all endpoint accessors of a `MassiveApi` client, extra clients, standalone endpoint instances - shares a single `httpx2` client, i.e. one connection pool reusing TCP/TLS connections across every request. The HTTP client is created lazily on the first request (constructing a client opens nothing) and is reference-counted across `async with` blocks: the config closes it automatically when the last instance using it exits.

```python
config = MassiveApiConfig(api_key="YOUR_API_KEY")

async with MassiveApi(config) as api, MassiveApi(config) as api2:
    ...  # one connection pool, one token bucket

# Need custom transport settings? Bring your own HTTP client:
config = MassiveApiConfig(api_key="YOUR_API_KEY", http_client=httpx2.AsyncClient(...))
```

The default rate limiter is shared even more broadly: its token bucket is keyed by API key, so every instance using the same key draws from one bucket **even across separate config objects**. That means concurrent fan-out (see [Concurrency](#concurrency)) can never overrun your plan's limit no matter how the client objects are arranged. Pass your own `limiter` to opt out of this sharing, or a `single_bucket` with a `connection` to extend it across processes or machines.
<!-- TODO: This will change once `steindamm` gets updated. -->

> Note: If you bring your own HTTP client, it stays open unless you set `owns_http_client=True`.

## Error handling

Every failure the client raises at request time is a subclass of `SpitzeisenError`, so you never have to catch the underlying transport (`httpx2`) exceptions:

```python
from spitzeisen import (
    SpitzeisenError,  # base class for everything below
    AuthenticationError,  # HTTP 401 / 403
    NotFoundError,  # HTTP 404
    ServerError,  # HTTP 5xx
    HTTPError,  # any other HTTP error status
    MaxRetriesExceededError,  # 429 persisted past max_retries
    TransportError,  # timeout / connection error persisted past max_retries
    ResponseShapeError,  # a successful response with an unexpected structure
)

try:
    overview = await api.reference_api.get_ticker_overview("AAPL")
except AuthenticationError:
    ...  # bad/missing key or insufficient plan entitlement
except SpitzeisenError as e:
    ...  # anything else the client raises
```

HTTP errors carry `.status`, `.message`, `.body`, and `.headers`. Single-resource lookups (`get_ticker_overview`, `get_ticker_events`, etc.) map 404 to `None` instead of raising. Only unexpected 404s raise an exception.

Two failures are not subclasses of `SpitzeisenError`. A record that fails [response validation](#response-validation) raises `pydantic.ValidationError`, and a rate limit wait longer than `max_sleep` raises `steindamm.MaxSleepExceededError`.
<!-- TODO: This will change once `steindamm` gets updated. -->

## Pagination

List endpoints (`get_all_tickers`, `get_splits`, `get_custom_bars`) follow Massive's
`next_url` cursor automatically. A single client-side control governs how much is fetched:

- **`max_results`** - a cap on the *total* records returned across all pages. Pagination
  stops as soon as the cap is reached, so `max_results=10` costs **one** request, not
  one-per-record. `None` (default) means "every matching record".

Each request always asks for the API's maximum page size (fewest requests), automatically
reduced to `max_results` when that is smaller so a small cap never over-fetches.

```python
await api.reference_api.get_all_tickers(max_results=10)  # 1 request, ≤10 rows
await api.reference_api.get_all_tickers(max_results=10_000)  # ~10 requests, ≤10k rows
await api.reference_api.get_all_tickers()  # every row, page size = API max
```

A malformed `next_url` raises `ResponseShapeError` rather than silently returning a partial result.

## Sorting & defaults

The client bakes in explicit `sort`/`order` defaults rather than relying on the API's server-side defaults, so results are deterministic even if the API changes its own defaults. Every list call sends these unless you override `sort`/`order`:

| Endpoint | Default sort | Default order | On the wire |
| --- | --- | --- | --- |
| `get_all_tickers` | `ticker` | `asc` | `sort=ticker` + `order=asc` |
| `get_dividends` | `ticker` | `asc` | `sort=ticker.asc` |
| `get_splits` | `execution_date` | `desc` | `sort=execution_date.desc` |

For dividends and splits there is no separate `order` parameter: the client folds
`sort` + `order` into the API's `sort=field.direction` form. `get_all_tickers` sends
`sort` and `order` as separate params, and also always sends `active=true` explicitly
(pass `active=False` for delisted tickers).

```python
# Uses the baked-in default (sort=execution_date.desc)
await api.splits_api.get_splits(ticker="AAPL")

# Override either or both
await api.splits_api.get_splits(ticker="AAPL", sort="ticker", order="asc")
```

## Concurrency

Use `gather_bounded` to fan out many requests (e.g. Ticker Overview across ~10k tickers) while keeping the number of in-flight coroutines bounded so they saturate - but do not overrun - the 100/s bucket ([Massive rate limit](https://massive.com/knowledge-base/article/what-is-the-request-limit-for-massives-restful-apis)):

```python
from spitzeisen import gather_bounded

symbols = [...]  # thousands of tickers
overviews = await gather_bounded(
    50,
    *(api.reference_api.get_ticker_overview(s) for s in symbols),
)
```

The `gather_bounded` function is just a small and lightweight wrapper, for real-world usage with things like exception handling etc. you most likely would want to manage the coroutines yourself.

See [Little's law](https://en.wikipedia.org/wiki/Little%27s_law) to calculate the amount of coroutines needed. At an average latency of 250ms 50 coroutines should be more than enough for 100 requests/s.

## Response validation

Each endpoint offers three ways to handle response validation:

1. **raise (default)** - validate every record and raise `pydantic.ValidationError` listing every bad row. Returns `list[Model]` or `Model`.
2. **skip** - validate per record, drop invalid rows (logging each), and return only the valid ones. List endpoints return `list[Model]` (possibly shorter). Single-resource lookups return `None`.
3. **raw** - no response validation, return the untouched JSON dicts exactly as sent. Exposed as separate `*_raw()` methods.

The default of (1) vs (2) is set on the config and can be overridden per call:

```python
config = MassiveApiConfig(api_key="...", on_validation_error="skip")  # default for all calls

# Per-call override
tickers = await api.reference_api.get_all_tickers(on_validation_error="raise")

# Raw path (returns list[dict], no response validation):
raw = await api.reference_api.get_all_tickers_raw(market="stocks")
```

`massive-api` defaults to `on_validation_error="raise"` and `allow_unknown_enums=False`, so unexpected data fails the call. These differ from the [spitzeisen defaults](https://github.com/feuerstein-org/spitzeisen/blob/master/docs/validation.md), and you can override both on the config.

These details apply to the modes:

- **Errors.** On list endpoints, the first item of each error's `loc` is the record's index, e.g. `exc.errors()[0]["loc"][0]`.
- **Timing.** List endpoints validate after fetching every page. With `raise`, a bad record on the first page fails only after the last page is fetched, and every page uses a rate limit token.
- **`max_results`.** The cap counts records before validation, so `skip` can return fewer rows than `max_results` even when more exist.
- **`None` from a lookup.** `get_ticker_overview` and `get_ticker_events` return `None` for an HTTP 404. With `skip`, they also return `None` for an invalid record. Use `raise` to tell them apart.
- **Other errors.** HTTP errors, transport errors, invalid JSON, and `ResponseShapeError` raise in every mode, including on `*_raw()` methods. `pydantic.ValidationError` is not a `SpitzeisenError`, so `except SpitzeisenError` does not catch it.

### New enum values

These fields can receive a value Massive adds after this release: `Ticker.market`, `Ticker.locale`, `TickerOverview.market`, `TickerOverview.locale`, `Split.adjustment_type`, and `Dividend.distribution_type`. `allow_unknown_enums` decides what happens to it:

| `allow_unknown_enums` | `on_validation_error="raise"` | `on_validation_error="skip"` |
| --- | --- | --- |
| `False` (default) | Raises `pydantic.ValidationError` | Drops the row and logs a warning |
| `True` | Kept as `UnknownValue` | Kept as `UnknownValue` |

`UnknownValue` is a `str` subclass holding what the API sent. It compares equal to that string and serializes as that string:

```python
from spitzeisen import UnknownValue

config = MassiveApiConfig(api_key="...", allow_unknown_enums=True)

async with MassiveApi(config) as api:
    for ticker in await api.reference_api.get_all_tickers():
        if isinstance(ticker.market, UnknownValue):
            ...  # a market this version of the client does not know
```

Each kept value logs an `unknown_enum_value` warning with the model and a count, e.g. `model=Ticker field=market value=futures count=100`. A list endpoint logs one line per value for the whole pull, and a lookup logs per call. A non-string value fails validation at either setting. `Ticker.model_validate(...)` called without a client has no config to read, so it rejects new values. To validate stored data with your settings, such as raw responses saved earlier, pass it through the client, e.g. `api.reference_api.validate_records(raw, Ticker)`.

Type checkers see these fields as the plain `Literal`, because neither a client on the default settings nor direct validation returns an `UnknownValue`. This is done on purpose to avoid annoying `isinstance` checks in the client code. The downside is: if you set `allow_unknown_enums=True`, the type checker does not know a new value can arrive, so nothing prompts you to handle it. This means you'd need to use `isinstance(value, UnknownValue)` as shown above.

## Input validation

Closed-set parameters are typed `Literal`s, and date filters take `datetime.date` objects. The client checks them before sending the request, and an invalid value raises `pydantic.ValidationError`. Set `validate_inputs=False` on the config to skip the check, for example to send a value Massive added after this SDK release.

This check also runs on `*_raw()` methods, and `on_validation_error` does not apply to it. Other parameters that are not enums (such as `ticker` and `search`), are sent without this check.

## Development

```bash
mise run install     # sync deps + install pre-commit hooks
mise run build-sync  # regenerate _sync/ after editing _async/
mise run lint        # ruff check + format check
mise run test        # pyright + ruff + pytest with coverage
```

`src/massive_api/_sync/` is generated from `src/massive_api/_async/` with `unasync`. Edit only the async code. `mise run check-sync` fails when the generated files are stale.

See [`example.py`](example.py) for a runnable end-to-end example.

## Contributing

Contributions are welcome! Additional endpoint coverage is on the roadmap, and pull requests that add endpoints, fix bugs, or improve the docs are appreciated. Please run the lint and test suite above before opening a pull request.
