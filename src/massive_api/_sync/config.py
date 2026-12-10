# Generated from src/massive_api/_async/ by build_sync.py -- do not edit.
# Change the async module and run `python build_sync.py`.
"""Massive credentials and transport configuration."""

from hashlib import sha256
from typing import Self

from pydantic import Field, model_validator
from spitzeisen import BearerHeader, SyncSpitzeisenConfig, ValidationMode, sync_single_bucket

# https://massive.com/knowledge-base/article/what-is-the-request-limit-for-massives-restful-apis
DEFAULT_REQUESTS_PER_SECOND = 100


class MassiveApiConfig(SyncSpitzeisenConfig):
    """
    Massive credentials and request settings shared by a client.

    Pass this configuration as `config` when constructing a client. Reusing the same
    instance shares its HTTP client and limiter. See `SpitzeisenConfig` for the settings
    not listed here.

    Args:
        api_key: Required, Massive API key.
        base_url: API root URL. Defaults to `https://api.massive.com`.
        limiter: Rate limiter for this client. Defaults to a local bucket of 100 requests
            per second, shared by every config using the same API key. Use `single_bucket`
            or `sync_single_bucket` to build another one, for example
            `single_bucket("massive", 5, 60)` for the basic free tier. Use `NoLimit` to
            send requests without rate limiting.
        allow_unknown_enums: Keep enum values this SDK does not know yet as `UnknownValue`.
            Defaults to False, so a new value fails validation and follows `on_validation_error`.
            Set to true if you're stuck on an old SDK version for example.
        on_validation_error: "raise" rejects an invalid record with a Pydantic error, "skip"
            logs and drops it. Defaults to "raise", so one bad record fails the call to avoid bad data.
            If you are fine with dropping these uparsable records set to "skip". If you want to handle validation
            yourself use the `_raw()` methods which each api exposes.

    Raises:
        pydantic.ValidationError: If a configuration field has an invalid value, such as
            an empty API key, a negative retry count, or a non-positive request timeout.

    """

    base_url: str = "https://api.massive.com"
    api_key: str = Field(min_length=1, repr=False)
    allow_unknown_enums: bool = False
    on_validation_error: ValidationMode = "raise"

    @model_validator(mode="after")
    def configure_massive(self) -> Self:
        """Apply bearer authentication and Massive's default rate limit."""
        self.auth = BearerHeader(self.api_key)
        if "limiter" not in self.model_fields_set:
            # Hash the key so configs using it share a bucket without the name exposing it.
            name = f"massive_{sha256(self.api_key.encode()).hexdigest()}"
            self.limiter = sync_single_bucket(name, DEFAULT_REQUESTS_PER_SECOND, 1)
        return self
