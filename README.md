# edgefetch

> [!IMPORTANT]
> This repository is archived and no longer updated. EdgeFetch lives in [bartrumb/edgefetch](https://github.com/bartrumb/edgefetch).
> For Python, use the single-file client [`edgefetch_client.py`](https://github.com/bartrumb/edgefetch/blob/main/sdk/py/edgefetch_client.py).
> The [Home Assistant integration](https://github.com/bartrumb/edgefetch-homeassistant) includes its own copy of the async client.

Async-only Python client (`aiohttp`, Python 3.13+) for the [EdgeFetch](https://edgefetch.dev) Hub HTTP API.

Designed for integrations such as [Home Assistant](https://www.home-assistant.io/) where the caller owns and shares a single `aiohttp.ClientSession`. All extraction, adapter routing (491+ built-in adapters), politeness (`robots.txt` + per-host pacing), and search fusion run on the EdgeFetch Hub and Go worker nodes — this library is a thin typed HTTP client.

## Installation

Install directly from GitHub:

```bash
pip install "git+https://github.com/bartrumb/edgefetch-python.git"
```

Or with `uv`:

```bash
uv add "git+https://github.com/bartrumb/edgefetch-python.git"
```

## Usage

Create a named caller key (`ef_<prefix>_<secret>`, scope `fetch`) in your Hub's `/admin` Access tab, or configure a caller token on `edgefetch --mode=hub`:

```python
import aiohttp
from edgefetch import EdgeFetchClient


async def main() -> None:
    async with aiohttp.ClientSession() as session:
        client = EdgeFetchClient(
            hub_url="https://hub.example.com",
            api_key="ef_home_example_secret",
            session=session,
        )

        health = await client.health()
        search_res = await client.search("home assistant release notes", max_results=5)
        page = await client.scrape(
            "https://www.home-assistant.io/blog/",
            formats=["markdown", "records"],
        )
        passages = await client.extract(
            ["https://www.home-assistant.io/blog/"],
            query="matter thread",
        )
```

## Supported Endpoints

- `health()` — `GET /health`
- `capabilities()` — `GET /v1/capabilities` (authenticated Hub identity & feature check)
- `scrape(url, formats=..., json_filter=..., query=...)` — `POST /v1/scrape` (`markdown`, `records`, `links`, `json`)
- `search(query, max_results=..., time_range=..., detail=...)` — `POST /v1/search`
- `extract(urls, query=...)` — `POST /v1/extract` (BM25 passage extraction)
- `catalog(url, ...)` — `POST /v1/catalog` (Shopify & WooCommerce storefront catalog snapshots/diffs)
- `agents()` — `GET /agents` (requires `admin-read` scope)
