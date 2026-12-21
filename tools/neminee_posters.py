#!/usr/bin/env python3
"""Validate neminee/posters.json and write neminee/portfolio-data.js.

Stdlib only. Called by build.py. Exit 0 when the catalog is valid.
"""

from __future__ import annotations

import json
import os
import sys

THEMES = ("m-monde", "uomo-blush", "gallery-serif", "monochrome-frame")
CATEGORIES = ("posters", "artwork", "editorial", "covers", "film")
PALETTES = ("white-pink", "uomo-blush", "gallery-ivory", "mono-ink")
FONT_PAIRS = ("condensed-sans", "display-sans", "editorial-serif", "mono-sans")
PLATE_REQUIRED = (
    "id",
    "category",
    "theme",
    "palette",
    "fontPair",
    "masthead",
    "title",
    "subtitle",
    "issue",
)
IMAGE_PREFIX = "images/"


class CatalogError(ValueError):
    pass


def _fail(message):
    raise CatalogError(message)


def load_catalog(root):
    path = os.path.join(root, "neminee", "posters.json")
    if not os.path.isfile(path):
        _fail("mangler neminee/posters.json")
    with open(path, encoding="utf-8") as fh:
        try:
            data = json.load(fh)
        except json.JSONDecodeError as exc:
            _fail(f"neminee/posters.json er ikke gyldig JSON: {exc}")
    validate_catalog(data, root)
    return data


def validate_catalog(data, root):
    if not isinstance(data, dict):
        _fail("posters.json må være et objekt")
    if data.get("brand") != "NEMINEE":
        _fail("posters.json: brand må være NEMINEE")
    plates = data.get("plates")
    categories = data.get("categories")
    if not isinstance(plates, list) or not plates:
        _fail("posters.json: plates må være en ikke-tom liste")
    if not isinstance(categories, list) or len(categories) != 5:
        _fail("posters.json: categories må ha de fem porteføljene")

    by_id = {}
    for i, plate in enumerate(plates):
        if not isinstance(plate, dict):
            _fail(f"plates[{i}] må være et objekt")
        for key in PLATE_REQUIRED:
            if not str(plate.get(key, "")).strip():
                _fail(f"plates[{i}] mangler {key}")
        plate_id = plate["id"]
        if plate_id in by_id:
            _fail(f"duplikat plate-id: {plate_id}")
        if plate["category"] not in CATEGORIES:
            _fail(f"{plate_id}: ukjent category {plate['category']!r}")
        if plate["theme"] not in THEMES:
            _fail(f"{plate_id}: ukjent theme {plate['theme']!r}")
        if plate["palette"] not in PALETTES:
            _fail(f"{plate_id}: ukjent palette {plate['palette']!r}")
        if plate["fontPair"] not in FONT_PAIRS:
            _fail(f"{plate_id}: ukjent fontPair {plate['fontPair']!r}")
        image_url = str(plate.get("imageUrl") or "").strip()
        if image_url:
            if image_url.startswith(("http://", "https://", "/", "..")):
                _fail(f"{plate_id}: imageUrl må være en lokal sti under images/")
            if not image_url.startswith(IMAGE_PREFIX):
                _fail(f"{plate_id}: imageUrl må starte med images/")
            disk = os.path.join(root, "neminee", image_url)
            if not os.path.isfile(disk):
                _fail(f"{plate_id}: finner ikke {image_url}")
        fit = plate.get("fit", "cover")
        if fit not in ("cover", "contain"):
            _fail(f"{plate_id}: fit må være cover eller contain")
        by_id[plate_id] = plate

    seen_cats = []
    for category in categories:
        if not isinstance(category, dict):
            _fail("category må være et objekt")
        cat_id = category.get("id")
        if cat_id not in CATEGORIES:
            _fail(f"ukjent category id {cat_id!r}")
        if cat_id in seen_cats:
            _fail(f"duplikat category {cat_id}")
        seen_cats.append(cat_id)
        if not str(category.get("label", "")).strip():
            _fail(f"{cat_id}: mangler label")
        cover_id = category.get("coverId")
        if cover_id not in by_id:
            _fail(f"{cat_id}: coverId {cover_id!r} finnes ikke")
        if by_id[cover_id]["category"] != cat_id:
            _fail(f"{cat_id}: cover tilhører en annen category")
        spreads = category.get("spreads")
        if not isinstance(spreads, list) or not (5 <= len(spreads) <= 6):
            _fail(f"{cat_id}: spreads må ha 5 eller 6 oppslag")
        for spread in spreads:
            plate_ids = spread.get("plates") if isinstance(spread, dict) else None
            if not isinstance(plate_ids, list) or len(plate_ids) != 2:
                _fail(f"{cat_id}: hvert spread må ha to plate-ider")
            for plate_id in plate_ids:
                if plate_id not in by_id:
                    _fail(f"{cat_id}: ukjent plate {plate_id}")
                if by_id[plate_id]["category"] != cat_id:
                    _fail(f"{plate_id} er brukt i feil category")

    if seen_cats != list(CATEGORIES):
        _fail("categories må komme i rekkefølgen posters, artwork, editorial, covers, film")
    return True


def emit_js(data):
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    return (
        "/* Generated by build.py from neminee/posters.json. Edit the JSON, then rebuild. */\n"
        "window.NEMINEE_PORTFOLIO = "
        + payload
        + ";\n"
    )


def write_portfolio_data(root):
    data = load_catalog(root)
    out_path = os.path.join(root, "neminee", "portfolio-data.js")
    text = emit_js(data)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return out_path


def main(argv=None):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        path = write_portfolio_data(root)
    except CatalogError as exc:
        print(f"neminee_posters: {exc}", file=sys.stderr)
        return 1
    print(f"neminee_posters: wrote {os.path.relpath(path, root)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
