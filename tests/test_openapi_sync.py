"""Unit tests for scripts/check_openapi_sync.py contract checker."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

SCRIPT_PATH = Path(__file__).resolve().parent.parent / "scripts" / "check_openapi_sync.py"


def _load_sync_module() -> Any:
    spec = importlib.util.spec_from_file_location("check_openapi_sync", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["check_openapi_sync"] = module
    spec.loader.exec_module(module)
    return module


def _matching_openapi_fixture() -> dict[str, Any]:
    return {
        "openapi": "3.1.0",
        "info": {"version": "2.8.43"},
        "paths": {
            "/health": {"get": {}},
            "/openapi.json": {"get": {}},
            "/v1/capabilities": {"get": {}},
            "/v1/scrape": {"post": {}},
            "/v1/interact": {"post": {}},
            "/v1/search": {"post": {}},
            "/v1/extract": {"post": {}},
            "/v1/catalog": {"post": {}},
            "/agents": {"get": {}},
        },
        "components": {
            "schemas": {
                "ScrapeRequest": {
                    "properties": {
                        "renderMode": {"enum": ["off", "auto", "always", "browser"]},
                        "visibility": {"enum": ["public", "private"]},
                        "formats": {
                            "items": {
                                "anyOf": [
                                    {
                                        "type": "string",
                                        "enum": ["markdown", "records", "links", "html"],
                                    },
                                    {
                                        "type": "object",
                                        "properties": {"type": {"enum": ["json", "screenshot"]}},
                                    },
                                ]
                            }
                        },
                    }
                },
                "SearchRequest": {
                    "properties": {
                        "timeRange": {"enum": ["day", "week", "month", "year"]},
                        "detail": {"enum": ["compact", "standard", "full"]},
                        "mode": {"enum": ["waterfall", "rrf", "serper"]},
                        "visibility": {"enum": ["public", "private"]},
                    }
                },
                "ExtractRequest": {
                    "properties": {
                        "renderMode": {"enum": ["off", "auto", "always", "browser"]},
                        "visibility": {"enum": ["public", "private"]},
                    }
                },
                "CatalogRequest": {
                    "properties": {
                        "platform": {"enum": ["auto", "shopify", "woocommerce"]},
                        "fields": {"enum": ["full", "lean"]},
                    }
                },
                "HealthResponse": {
                    "properties": {
                        "ok": {"type": "boolean"},
                        "packSeq": {"type": "integer", "minimum": 0},
                    }
                },
                "InteractRequest": {
                    "properties": {
                        "actions": {
                            "items": {
                                "properties": {
                                    "type": {
                                        "enum": [
                                            "observe",
                                            "click",
                                            "fill",
                                            "type",
                                            "press",
                                            "wait",
                                            "scroll",
                                            "select",
                                            "hover",
                                            "navigate",
                                        ]
                                    },
                                    "ref": {"type": "integer", "minimum": 1, "maximum": 300},
                                }
                            }
                        }
                    }
                },
            }
        },
    }


def test_openapi_sync_matches_models() -> None:
    mod = _load_sync_module()
    literals = mod.parse_model_literals(mod.DEFAULT_MODELS_PATH)
    assert set(mod.ENUM_SCHEMA_CHECKS).issubset(literals)
    errors = mod.verify_contract(_matching_openapi_fixture(), literals)
    assert errors == []


def test_openapi_sync_detects_route_and_enum_drift() -> None:
    mod = _load_sync_module()
    literals = mod.parse_model_literals(mod.DEFAULT_MODELS_PATH)
    drifted = _matching_openapi_fixture()
    del drifted["paths"]["/v1/catalog"]
    drifted["components"]["schemas"]["SearchRequest"]["properties"]["detail"]["enum"].append(
        "ultra"
    )
    errors = mod.verify_contract(drifted, literals)
    assert any("/v1/catalog" in err for err in errors)
    assert any("SearchDetail" in err for err in errors)
