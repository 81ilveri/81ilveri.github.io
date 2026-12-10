"""Load the province boundaries and match them to the GDP data.

Matching rule:
    1. By plate code, if every feature has one. Natural Earth stores it in
       the ISO 3166-2 code: "TR-34" -> plate code "34" (İstanbul).
    2. Otherwise by name, after normalising Turkish characters.
After matching by code, names are compared as a sanity check, so a wrong
code cannot silently put İstanbul's data on another province.

Any province that does not match stops the program with a clear error.
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GEOJSON_FILE = ROOT / "data" / "raw" / "turkey_provinces_natural_earth.geojson"

CODE_PROPERTY = "iso_3166_2"            # e.g. "TR-34"
NAME_PROPERTIES = ("name_tr", "name")   # Turkish name first, then English/ASCII


class BoundaryMatchError(Exception):
    """Raised when the map file and the data do not cover the same 81 provinces."""


def normalize_name(name: str) -> str:
    """Make province names comparable: 'İSTANBUL', 'Istanbul', 'istanbul' -> 'istanbul'.

    Python's .lower() does not know Turkish rules ('I'.lower() is 'i', not 'ı'),
    so we first map all dotted/dotless i's to plain 'i', then strip accents
    (ş->s, ğ->g, ç->c, ö->o, ü->u) and drop spaces, dots and hyphens.
    """
    text = unicodedata.normalize("NFC", name).translate(str.maketrans("İIı", "iii"))
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"[^a-z]", "", text.lower())


def _plate_from_feature(feature: dict) -> str | None:
    match = re.fullmatch(r"TR-(\d{2})", str(feature["properties"].get(CODE_PROPERTY, "")))
    return str(int(match[1])) if match else None  # "TR-04" -> "4", same as the CSV


def _name_from_feature(feature: dict) -> str:
    props = feature["properties"]
    return next((props[p] for p in NAME_PROPERTIES if props.get(p)), "")


def load_province_geojson(provinces: dict[str, str]) -> dict:
    """Return the GeoJSON with each feature's "id" set to its plate code.

    provinces: {plate_code: province_name} for the 81 provinces in the data.
    Plotly then links a data row to a shape when row plate_code == feature id.
    """
    with GEOJSON_FILE.open(encoding="utf-8") as f:
        geojson = json.load(f)
    features = geojson["features"]

    if all(_plate_from_feature(f) for f in features):
        method = "plate code"
        keys = [_plate_from_feature(f) for f in features]
    else:
        method = "name"
        by_name = {normalize_name(n): code for code, n in provinces.items()}
        keys = [by_name.get(normalize_name(_name_from_feature(f))) for f in features]

    errors = []
    unmatched_shapes = [_name_from_feature(f) for f, k in zip(features, keys) if k not in provinces]
    if unmatched_shapes:
        errors.append(f"Map shapes with no matching province in the data: {unmatched_shapes}")
    duplicated = sorted({k for k in keys if keys.count(k) > 1 and k is not None})
    if duplicated:
        errors.append(f"Several map shapes matched the same plate code: {duplicated}")
    missing = sorted(set(provinces) - set(keys), key=int)
    if missing:
        errors.append(f"Provinces with no map shape: {[provinces[c] for c in missing]}")

    # Sanity check: the name on the shape must agree with the name in the data.
    if method == "plate code":
        for f, code in zip(features, keys):
            if code in provinces and normalize_name(_name_from_feature(f)) != normalize_name(provinces[code]):
                errors.append(
                    f"Plate code {code}: map says '{_name_from_feature(f)}', data says '{provinces[code]}'"
                )

    if errors:
        raise BoundaryMatchError(
            f"Province boundaries do not match the data (matched by {method}):\n- "
            + "\n- ".join(errors)
        )

    for feature, code in zip(features, keys):
        feature["id"] = code
    return geojson
