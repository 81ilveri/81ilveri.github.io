"""Download Turkey's 81 province boundaries from Natural Earth (public domain).

Source : Natural Earth 1:10m "Admin 1 – States, Provinces", release v5.1.2
         https://github.com/nvkelso/natural-earth-vector
Licence: public domain (https://www.naturalearthdata.com/about/terms-of-use/)
Output : data/raw/turkey_provinces_natural_earth.geojson

The Natural Earth file covers the whole world (~40 MB). We keep only the
features whose country is Turkey (adm0_a3 == "TUR"), without changing their
geometry or properties. The release is pinned, so the output is reproducible.

Run once from the project root:
    python src/fetch_boundaries.py
"""

import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_FILE = ROOT / "data" / "raw" / "turkey_provinces_natural_earth.geojson"
SOURCE_URL = (
    "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/"
    "v5.1.2/geojson/ne_10m_admin_1_states_provinces.geojson"
)


def main() -> int:
    # data/raw is read-only: never overwrite an existing raw file silently.
    if OUT_FILE.exists() and "--force" not in sys.argv:
        print(f"{OUT_FILE.relative_to(ROOT)} already exists (use --force to re-download).")
        return 0

    print(f"Downloading {SOURCE_URL} ...")
    with urllib.request.urlopen(SOURCE_URL, timeout=120) as response:
        world = json.load(response)

    turkey = [f for f in world["features"] if f["properties"].get("adm0_a3") == "TUR"]
    if len(turkey) != 81:
        print(f"ERROR: expected 81 Turkish provinces, found {len(turkey)}.", file=sys.stderr)
        return 1

    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with OUT_FILE.open("w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": turkey}, f, ensure_ascii=False)
    print(f"Wrote {len(turkey)} provinces to {OUT_FILE.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
