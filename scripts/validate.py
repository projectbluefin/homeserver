#!/usr/bin/env python3
"""Validate KubeStellar Console dashboards, presets, themes, and registry.json."""

import glob
import json
import os
import re
import sys

REPO_OWNER = "projectbluefin"
REPO_NAME = "dashboards"
SNAKE_CASE_RE = re.compile(r"^[a-z][a-z0-9_]*$")
KEBAB_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
DOWNLOAD_URL_RE = re.compile(
    rf"^https://raw\.githubusercontent\.com/{REPO_OWNER}/{REPO_NAME}/(?:main|[0-9a-f]{{40}})/(.+)$"
)
REQUIRED_THEME_COLORS = {
    "background",
    "foreground",
    "card",
    "primary",
    "secondary",
    "muted",
    "accent",
    "destructive",
    "border",
    "input",
    "ring",
}


def load_json(path: str):
    """Load and parse a JSON file, returning (data, error)."""
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f), None
    except (OSError, json.JSONDecodeError) as exc:
        return None, str(exc)


def rects_overlap(a: dict, b: dict) -> bool:
    """Return True if two grid rectangles overlap."""
    return not (
        a["x"] + a["w"] <= b["x"]
        or b["x"] + b["w"] <= a["x"]
        or a["y"] + a["h"] <= b["y"]
        or b["y"] + b["h"] <= a["y"]
    )


def validate_dashboards(base: str, errors: list[str]) -> dict[str, dict]:
    """Validate all dashboards/*/dashboard.json files and return parsed map."""
    dashboards = {}
    for path in sorted(glob.glob(os.path.join(base, "dashboards", "*", "dashboard.json"))):
        rel = os.path.relpath(path, base)
        data, err = load_json(path)
        if err:
            errors.append(f"{rel}: invalid JSON: {err}")
            continue

        dashboards[rel] = data
        if data.get("format") != "kc-dashboard-v1":
            errors.append(f"{rel}: format must be 'kc-dashboard-v1', got {data.get('format')!r}")
        if not data.get("name"):
            errors.append(f"{rel}: missing or empty 'name'")

        cards = data.get("cards")
        if not isinstance(cards, list):
            errors.append(f"{rel}: 'cards' must be a list")
            continue

        positions = []
        for idx, card in enumerate(cards):
            card_type = card.get("card_type")
            if not isinstance(card_type, str) or not SNAKE_CASE_RE.match(card_type):
                errors.append(f"{rel} cards[{idx}]: card_type {card_type!r} must be snake_case")

            pos = card.get("position")
            if not isinstance(pos, dict):
                errors.append(f"{rel} cards[{idx}]: missing 'position' object")
                continue

            missing = [k for k in ("x", "y", "w", "h") if k not in pos]
            if missing:
                errors.append(f"{rel} cards[{idx}]: position missing {missing}")
                continue

            x, y, w, h = pos["x"], pos["y"], pos["w"], pos["h"]
            if not all(isinstance(v, (int, float)) for v in (x, y, w, h)):
                errors.append(f"{rel} cards[{idx}]: position values must be numeric")
                continue

            if x < 0 or y < 0 or w < 1 or h < 1 or x + w > 12:
                errors.append(
                    f"{rel} cards[{idx}] ({card_type}): invalid 12-column bounds {pos}"
                )

            for prev_idx, prev_pos in positions:
                if rects_overlap(pos, prev_pos):
                    errors.append(
                        f"{rel} cards[{idx}] ({card_type}) overlaps cards[{prev_idx}]"
                    )
            positions.append((idx, pos))

    return dashboards


def validate_presets(base: str, errors: list[str]) -> dict[str, dict]:
    """Validate card-presets/*.json and presets/*.json."""
    presets = {}
    for pattern in ("card-presets/*.json", "presets/*.json"):
        for path in sorted(glob.glob(os.path.join(base, pattern))):
            rel = os.path.relpath(path, base)
            data, err = load_json(path)
            if err:
                errors.append(f"{rel}: invalid JSON: {err}")
                continue

            presets[rel] = data
            if data.get("format") != "kc-card-preset-v1":
                errors.append(
                    f"{rel}: format must be 'kc-card-preset-v1', got {data.get('format')!r}"
                )
            card_type = data.get("card_type")
            if not isinstance(card_type, str) or not SNAKE_CASE_RE.match(card_type):
                errors.append(f"{rel}: card_type {card_type!r} must be snake_case")
            if not data.get("title"):
                errors.append(f"{rel}: missing or empty 'title'")
    return presets


def validate_themes(base: str, errors: list[str]) -> None:
    """Validate themes/*.json."""
    for path in sorted(glob.glob(os.path.join(base, "themes", "*.json"))):
        rel = os.path.relpath(path, base)
        data, err = load_json(path)
        if err:
            errors.append(f"{rel}: invalid JSON: {err}")
            continue
        for key in ("id", "name", "dark"):
            if key not in data:
                errors.append(f"{rel}: missing required key '{key}'")
        colors = data.get("colors")
        if not isinstance(colors, dict):
            errors.append(f"{rel}: 'colors' must be an object")
            continue
        for key in REQUIRED_THEME_COLORS:
            if key not in colors:
                errors.append(f"{rel}: colors missing '{key}'")


def validate_registry(base: str, dashboards: dict[str, dict], errors: list[str]) -> int:
    """Validate registry.json against files on disk."""
    registry_path = os.path.join(base, "registry.json")
    data, err = load_json(registry_path)
    if err:
        errors.append(f"registry.json: invalid JSON: {err}")
        return 0

    entries = data.get("items", []) + data.get("presets", [])
    seen_ids = set()

    for entry in entries:
        item_id = entry.get("id")
        item_type = entry.get("type")

        if not isinstance(item_id, str) or not KEBAB_ID_RE.match(item_id):
            errors.append(f"registry.json: invalid entry id {item_id!r}")
            continue
        if item_id in seen_ids:
            errors.append(f"registry.json: duplicate id '{item_id}'")
        seen_ids.add(item_id)

        if item_type == "dashboard":
            expected = [f"dashboards/{item_id}/dashboard.json"]
        elif item_type == "card-preset":
            expected = [f"card-presets/{item_id}.json", f"presets/{item_id}.json"]
        elif item_type == "theme":
            expected = [f"themes/{item_id}.json"]
        else:
            errors.append(f"registry.json '{item_id}': unknown type {item_type!r}")
            continue

        matched = [p for p in expected if os.path.isfile(os.path.join(base, p))]
        if not matched:
            errors.append(
                f"registry.json '{item_id}' ({item_type}): no file found at {', '.join(expected)}"
            )

        url = entry.get("downloadUrl", "")
        m = DOWNLOAD_URL_RE.match(url)
        if not m:
            errors.append(
                f"registry.json '{item_id}': downloadUrl must point to "
                f"{REPO_OWNER}/{REPO_NAME} raw main/SHA URL, got {url!r}"
            )
        else:
            target = os.path.normpath(os.path.join(base, m.group(1)))
            if not target.startswith(os.path.abspath(base) + os.sep) or not os.path.isfile(target):
                errors.append(
                    f"registry.json '{item_id}': downloadUrl target '{m.group(1)}' does not exist"
                )

        if item_type == "dashboard" and matched and matched[0] in dashboards:
            expected_count = len(dashboards[matched[0]].get("cards", []))
            if entry.get("cardCount") != expected_count:
                errors.append(
                    f"registry.json '{item_id}': cardCount is {entry.get('cardCount')}, "
                    f"expected {expected_count}"
                )

    return len(entries)


def main() -> int:
    base = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    errors: list[str] = []

    dashboards = validate_dashboards(base, errors)
    presets = validate_presets(base, errors)
    validate_themes(base, errors)
    entry_count = validate_registry(base, dashboards, errors)

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        print(f"\nValidation failed with {len(errors)} error(s).", file=sys.stderr)
        return 1

    print(
        f"Validation passed: {len(dashboards)} dashboard(s), "
        f"{len(presets)} preset(s), {entry_count} registry entry(s)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
