#!/usr/bin/env python3
"""Verify that edgefetch-python routes and enum literals match upstream EdgeFetch OpenAPI."""

from __future__ import annotations

import argparse
import ast
import json
import sys
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_OPENAPI_URL = "https://raw.githubusercontent.com/bartrumb/edgefetch/main/docs/openapi.json"
DEFAULT_MODELS_PATH = Path(__file__).resolve().parent.parent / "src" / "edgefetch" / "models.py"

EXPECTED_ROUTES: tuple[tuple[str, str], ...] = (
    ("/health", "get"),
    ("/openapi.json", "get"),
    ("/v1/capabilities", "get"),
    ("/v1/scrape", "post"),
    ("/v1/interact", "post"),
    ("/v1/search", "post"),
    ("/v1/extract", "post"),
    ("/v1/catalog", "post"),
    ("/agents", "get"),
)

# Maps Python Literal type alias in src/edgefetch/models.py -> (SchemaName, propertyName) pairs.
ENUM_SCHEMA_CHECKS: dict[str, tuple[tuple[str, str], ...]] = {
    "SearchTimeRange": (("SearchRequest", "timeRange"),),
    "SearchDetail": (("SearchRequest", "detail"),),
    "SearchMode": (("SearchRequest", "mode"),),
    "RenderMode": (
        ("ScrapeRequest", "renderMode"),
        ("ExtractRequest", "renderMode"),
    ),
    "VisibilityMode": (
        ("ScrapeRequest", "visibility"),
        ("SearchRequest", "visibility"),
        ("ExtractRequest", "visibility"),
    ),
    "CatalogPlatform": (("CatalogRequest", "platform"),),
    "CatalogFields": (("CatalogRequest", "fields"),),
}


def load_openapi(openapi_file: Path | None, openapi_url: str) -> dict[str, Any]:
    """Load OpenAPI JSON from a local file or upstream raw GitHub URL."""
    if openapi_file is not None:
        raw_text = openapi_file.read_text(encoding="utf-8")
    else:
        req = urllib.request.Request(
            openapi_url,
            headers={"Accept": "application/json", "User-Agent": "edgefetch-python-sync/1.0"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw_text = resp.read().decode("utf-8")
    parsed = json.loads(raw_text)
    if not isinstance(parsed, dict):
        raise ValueError("OpenAPI root document must be a JSON object")
    return parsed


def _extract_literal_strings(node: ast.expr) -> list[str] | None:
    if not isinstance(node, ast.Subscript):
        return None
    val = node.value
    is_literal = (isinstance(val, ast.Name) and val.id == "Literal") or (
        isinstance(val, ast.Attribute) and val.attr == "Literal"
    )
    if not is_literal:
        return None
    elts = node.slice.elts if isinstance(node.slice, ast.Tuple) else [node.slice]
    items: list[str] = []
    for elt in elts:
        if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
            items.append(elt.value)
        else:
            return None
    return items


def parse_model_literals(models_path: Path) -> dict[str, list[str]]:
    """Extract top-level `type Name = Literal[...]` aliases from models.py via AST."""
    tree = ast.parse(models_path.read_text(encoding="utf-8"), filename=str(models_path))
    literals: dict[str, list[str]] = {}
    for stmt in tree.body:
        if isinstance(stmt, ast.TypeAlias) and isinstance(stmt.name, ast.Name):
            vals = _extract_literal_strings(stmt.value)
            if vals is not None:
                literals[stmt.name.id] = vals
        elif (
            isinstance(stmt, ast.Assign)
            and len(stmt.targets) == 1
            and isinstance(stmt.targets[0], ast.Name)
        ):
            vals = _extract_literal_strings(stmt.value)
            if vals is not None:
                literals[stmt.targets[0].id] = vals
    return literals


def verify_contract(spec: dict[str, Any], model_literals: dict[str, list[str]]) -> list[str]:
    """Return a list of contract drift messages (empty list means 100% in sync)."""
    errors: list[str] = []
    paths = spec.get("paths")
    if not isinstance(paths, dict):
        return ["OpenAPI document is missing top-level 'paths' object"]

    for route, method in EXPECTED_ROUTES:
        route_item = paths.get(route)
        if not isinstance(route_item, dict):
            errors.append(f"Missing core route in OpenAPI paths: {route}")
            continue
        if method not in route_item:
            errors.append(f"Route {route} is missing HTTP method '{method.upper()}' in OpenAPI")

    schemas = spec.get("components", {}).get("schemas", {})
    if not isinstance(schemas, dict):
        errors.append("OpenAPI document is missing 'components.schemas'")
        return errors

    for alias_name, targets in ENUM_SCHEMA_CHECKS.items():
        local_vals = model_literals.get(alias_name)
        if local_vals is None:
            errors.append(f"Missing Literal type alias '{alias_name}' in src/edgefetch/models.py")
            continue
        local_set = set(local_vals)
        for schema_name, prop_name in targets:
            schema_obj = schemas.get(schema_name)
            if not isinstance(schema_obj, dict):
                errors.append(f"Missing component schema '{schema_name}' in OpenAPI")
                continue
            prop_obj = schema_obj.get("properties", {}).get(prop_name)
            if not isinstance(prop_obj, dict):
                errors.append(f"Missing property '{schema_name}.properties.{prop_name}' in OpenAPI")
                continue
            upstream_enum = prop_obj.get("enum")
            if not isinstance(upstream_enum, list):
                errors.append(f"Property '{schema_name}.properties.{prop_name}' has no 'enum' list")
                continue
            upstream_set = {str(x) for x in upstream_enum}
            if local_set != upstream_set:
                errors.append(
                    f"Enum drift for {alias_name} vs {schema_name}.{prop_name}: "
                    f"local={sorted(local_set)} != upstream={sorted(upstream_set)}"
                )

    scrape_formats = (
        schemas.get("ScrapeRequest", {}).get("properties", {}).get("formats", {}).get("items", {})
    )
    any_of = scrape_formats.get("anyOf") if isinstance(scrape_formats, dict) else None
    if isinstance(any_of, list):
        str_enums: set[str] = set()
        obj_types: set[str] = set()
        for branch in any_of:
            if not isinstance(branch, dict):
                continue
            if branch.get("type") == "string" and isinstance(branch.get("enum"), list):
                str_enums.update(str(v) for v in branch["enum"])
            if branch.get("type") == "object":
                type_enum = branch.get("properties", {}).get("type", {}).get("enum")
                if isinstance(type_enum, list):
                    obj_types.update(str(v) for v in type_enum)
        for req_fmt in ("markdown", "records", "links"):
            if req_fmt not in str_enums:
                errors.append(f"ScrapeRequest.formats string enum missing '{req_fmt}'")
        if "json" not in obj_types:
            errors.append("ScrapeRequest.formats object type enum missing 'json'")

    health_props = schemas.get("HealthResponse", {}).get("properties", {})
    if not isinstance(health_props, dict) or "packSeq" not in health_props:
        errors.append("HealthResponse.properties missing 'packSeq'")

    interact_items = (
        schemas.get("InteractRequest", {}).get("properties", {}).get("actions", {}).get("items", {})
    )
    interact_props = (
        interact_items.get("properties", {}) if isinstance(interact_items, dict) else {}
    )
    if not isinstance(interact_props, dict) or "ref" not in interact_props:
        errors.append("InteractRequest.actions.items.properties missing 'ref'")
    interact_type_enum = (
        interact_props.get("type", {}).get("enum") if isinstance(interact_props, dict) else None
    )
    local_interact_types = model_literals.get("InteractActionType")
    if local_interact_types is None:
        errors.append("Missing Literal type alias 'InteractActionType' in src/edgefetch/models.py")
    elif not isinstance(interact_type_enum, list):
        errors.append("InteractRequest.actions.items.properties.type missing 'enum' list")
    else:
        upstream_interact_set = {str(x) for x in interact_type_enum}
        local_interact_set = set(local_interact_types)
        if local_interact_set != upstream_interact_set:
            errors.append(
                f"Enum drift for InteractActionType vs InteractRequest.actions.type: "
                f"local={sorted(local_interact_set)} != upstream={sorted(upstream_interact_set)}"
            )

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--openapi-file",
        type=Path,
        default=None,
        help="Path to local EdgeFetch openapi.json (fetches upstream main URL when omitted).",
    )
    parser.add_argument(
        "--openapi-url",
        default=DEFAULT_OPENAPI_URL,
        help="Upstream raw openapi.json URL.",
    )
    parser.add_argument(
        "--models-file",
        type=Path,
        default=DEFAULT_MODELS_PATH,
        help="Path to src/edgefetch/models.py.",
    )
    args = parser.parse_args(argv)

    spec = load_openapi(args.openapi_file, args.openapi_url)
    model_literals = parse_model_literals(args.models_file)
    errors = verify_contract(spec, model_literals)

    version = spec.get("info", {}).get("version", "unknown")
    if errors:
        print(
            f"OpenAPI contract drift detected against EdgeFetch OpenAPI v{version}:",
            file=sys.stderr,
        )
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(
        f"OK: All {len(EXPECTED_ROUTES)} core routes and {len(ENUM_SCHEMA_CHECKS)} enum aliases "
        f"match EdgeFetch OpenAPI v{version}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
