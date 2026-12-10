"""Test fixtures for API client tests."""

import pytest
from spitzeisen import NoLimit
from spitzeisen.testing import ApiFactory

from massive_api import MassiveApi, MassiveApiConfig

pytest_plugins = ["spitzeisen.testing.plugin"]


@pytest.fixture
async def api(api_factory: ApiFactory) -> MassiveApi:
    """A real client over mocked HTTP, without retries or rate limiting to slow the tests."""
    return await api_factory.create(
        MassiveApi,
        config=MassiveApiConfig(api_key="test-key", max_retries=0, limiter=NoLimit()),
    )


def with_defaults(params: dict[str, str], defaults: dict[str, str]) -> dict[str, str]:
    """Expected wire params: the SDK's always-sent defaults, overridden by anything the test specifies."""
    return {**defaults, **params}
