"""Test Splits API."""

from datetime import date, datetime
from typing import Any

import pytest
from conftest import with_defaults
from pydantic import ValidationError
from pytest_httpx2 import HTTPXMock
from spitzeisen import UnknownValue

from massive_api import MassiveApi, Split

# The SDK always sends these unless the call overrides them (sort folds from
# sort="execution_date" + order="desc").
DEFAULT_PARAMS = {"sort": "execution_date.desc", "limit": "5000"}

SAMPLE_SPLIT = {
    "ticker": "AAPL",
    "execution_date": "2020-08-31",
    "split_from": 1,
    "split_to": 4,
    "adjustment_type": "forward_split",
    "historical_adjustment_factor": 0.25,
    "id": "E123",
}


@pytest.mark.parametrize(
    ("kwargs", "expected_params"),
    [
        ({}, {}),  # Test default params
        ({"ticker": "AAPL"}, {"ticker": "AAPL"}),
        (
            {"execution_date_gte": date(2020, 1, 1), "execution_date_lte": date(2020, 12, 31)},
            {"execution_date.gte": "2020-01-01", "execution_date.lte": "2020-12-31"},
        ),
        (
            {"execution_date_gt": date(2020, 1, 1), "execution_date_lt": date(2020, 12, 31)},
            {"execution_date.gt": "2020-01-01", "execution_date.lt": "2020-12-31"},
        ),
        ({"execution_date": date(2020, 8, 31)}, {"execution_date": "2020-08-31"}),
        # `sort` + `order` fold into a single `sort=field.direction` (no `order` on the wire).
        (
            {"adjustment_types": ["reverse_split"], "order": "desc", "sort": "execution_date"},
            {"adjustment_type.any_of": "reverse_split", "sort": "execution_date.desc"},
        ),
        # `order` defaults to "desc" when only `sort` is given.
        ({"sort": "ticker"}, {"sort": "ticker.desc"}),
        # adjustment_types joins into a comma-separated `adjustment_type.any_of`.
        (
            {"adjustment_types": ["forward_split", "reverse_split"]},
            {"adjustment_type.any_of": "forward_split,reverse_split"},
        ),
        ({"adjustment_types": ("forward_split",)}, {"adjustment_type.any_of": "forward_split"}),
        ({"max_results": 25}, {"limit": "25"}),
    ],
)
async def test_splits_parameters(
    api: MassiveApi,
    httpx2_mock: HTTPXMock,
    kwargs: dict[str, Any],
    expected_params: dict[str, str],
) -> None:
    """get_splits builds the correct endpoint and params."""
    httpx2_mock.add_response(json={"results": [SAMPLE_SPLIT]})

    result = await api.splits_api.get_splits(**kwargs)

    request = httpx2_mock.get_requests()[0]
    assert request.url.path == "/stocks/v1/splits"
    assert dict(request.url.params) == with_defaults(expected_params, DEFAULT_PARAMS)
    assert len(result) == 1
    assert isinstance(result[0], Split)


async def test_splits_raw_returns_untouched_records(api: MassiveApi, httpx2_mock: HTTPXMock) -> None:
    """get_splits_raw returns the untouched page dicts (no model conversion)."""
    httpx2_mock.add_response(json={"results": [SAMPLE_SPLIT]})

    assert await api.splits_api.get_splits_raw(ticker="AAPL") == [SAMPLE_SPLIT]


async def test_splits_parses_typed_fields(api: MassiveApi, httpx2_mock: HTTPXMock) -> None:
    """A valid record parses into precise types (date, adjustment_type enum, floats)."""
    httpx2_mock.add_response(json={"results": [SAMPLE_SPLIT]})

    split = (await api.splits_api.get_splits())[0]

    assert split.ticker == "AAPL"
    assert split.execution_date == date(2020, 8, 31)
    assert split.adjustment_type == "forward_split"
    assert split.historical_adjustment_factor == 0.25
    assert split.split_from == 1.0
    assert split.split_to == 4.0


@pytest.mark.parametrize(
    "bad_record",
    [
        {**SAMPLE_SPLIT, "adjustment_type": "sideways_split"},  # not an AdjustmentType
        {**SAMPLE_SPLIT, "execution_date": "not-a-date"},  # unparseable date
        {k: v for k, v in SAMPLE_SPLIT.items() if k != "id"},  # missing required id
    ],
)
async def test_splits_validation_modes(api: MassiveApi, httpx2_mock: HTTPXMock, bad_record: dict[str, Any]) -> None:
    """The Split model rejects a bad field: the "raise" default raises, and "skip" drops the row."""
    for _ in range(2):
        httpx2_mock.add_response(json={"results": [SAMPLE_SPLIT, bad_record]})

    with pytest.raises(ValidationError):
        await api.splits_api.get_splits()
    kept = await api.splits_api.get_splits(on_validation_error="skip")
    assert [split.id for split in kept] == ["E123"]


async def test_splits_keeps_unknown_enum_values_when_allowed(api: MassiveApi, httpx2_mock: HTTPXMock) -> None:
    """With allow_unknown_enums, a new adjustment_type survives validation with its value."""
    api.config.allow_unknown_enums = True
    httpx2_mock.add_response(json={"results": [{**SAMPLE_SPLIT, "adjustment_type": "spin_off"}]})

    split = (await api.splits_api.get_splits(on_validation_error="raise"))[0]

    assert isinstance(split.adjustment_type, UnknownValue)
    assert split.adjustment_type == "spin_off"


@pytest.mark.parametrize(
    "bad_params",
    [
        {"order": "dec"},  # not an Order ("asc"/"desc")
        {"sort": "volume"},  # not a SplitSortField
        {"adjustment_types": ["sideways_split"]},  # not an AdjustmentType
        {"adjustment_types": "forward_split"},  # must be a list, not a bare string
        {"execution_date": "2020-01-01"},  # must be a date, not a string
        {"execution_date_gte": datetime(2020, 1, 1)},  # must be a date, not a datetime
        {"max_results": 0},  # must be a positive integer
        {"max_results": -5},  # must be a positive integer
        {"max_results": "10"},  # must be an int
    ],
)
async def test_splits_rejects_invalid_parameters(
    api: MassiveApi,
    httpx2_mock: HTTPXMock,
    bad_params: dict[str, Any],
) -> None:
    """An invalid query parameter raises before any request is made."""
    with pytest.raises(ValueError):  # noqa: PT011
        await api.splits_api.get_splits(**bad_params)
    assert not httpx2_mock.get_requests()
