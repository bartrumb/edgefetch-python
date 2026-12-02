"""Async Python client for the EdgeFetch Hub HTTP API."""

from .client import EdgeFetchClient
from .exceptions import (
    EdgeFetchAuthError,
    EdgeFetchConnectionError,
    EdgeFetchError,
    EdgeFetchRateLimitError,
)
from .models import (
    AgentNodeInfo,
    AgentsStatus,
    CapabilitiesStatus,
    CatalogFields,
    CatalogPlatform,
    CatalogResult,
    ExtractChunk,
    ExtractItem,
    ExtractResult,
    HealthStatus,
    JsonFormatSpec,
    RenderMode,
    ScrapeFormat,
    ScrapeResult,
    SearchDetail,
    SearchHit,
    SearchMode,
    SearchResult,
    SearchTimeRange,
    VisibilityMode,
)

__version__ = "0.1.0"

__all__ = [
    "AgentNodeInfo",
    "AgentsStatus",
    "CapabilitiesStatus",
    "CatalogFields",
    "CatalogPlatform",
    "CatalogResult",
    "EdgeFetchAuthError",
    "EdgeFetchClient",
    "EdgeFetchConnectionError",
    "EdgeFetchError",
    "EdgeFetchRateLimitError",
    "ExtractChunk",
    "ExtractItem",
    "ExtractResult",
    "HealthStatus",
    "JsonFormatSpec",
    "RenderMode",
    "ScrapeFormat",
    "ScrapeResult",
    "SearchDetail",
    "SearchHit",
    "SearchMode",
    "SearchResult",
    "SearchTimeRange",
    "VisibilityMode",
    "__version__",
]
