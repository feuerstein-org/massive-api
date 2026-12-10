# Generated from src/massive_api/_async/ by build_sync.py -- do not edit.
# Change the async module and run `python build_sync.py`.
"""Base class for MassiveApi and its endpoints."""

from spitzeisen import SyncSpitzeisenApi

from massive_api._sync.config import MassiveApiConfig


class BaseMassiveApi(SyncSpitzeisenApi):
    """Base class for all MassiveApi endpoint classes."""

    config: MassiveApiConfig

    def __init__(self, config: MassiveApiConfig | None = None, api_key: str | None = None) -> None:
        """Initialize with either a config or an api_key. The config wins when both are passed."""
        if config is None:
            if not api_key:
                msg = "Either config or api_key must be provided"
                raise ValueError(msg)
            config = MassiveApiConfig(api_key=api_key)
        super().__init__(config)
