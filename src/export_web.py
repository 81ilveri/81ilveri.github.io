"""Export the data for the static web site (docs/) as JSON files.

Run:  python src/export_web.py

Reads the cleaned CSVs in data/clean/, the province boundaries and the existing
convergence code, and writes:

    docs/data/provinces.json    per-province values, one array per series (2004 ... 2025)
    docs/data/map.json          the dotted map: dot positions and the province of each dot
    docs/data/convergence.json  sigma, beta and population results, nominal and real
    docs/data/texts.json        the app's texts from src/i18n.py, so the site reuses its wording
    docs/data/education.json    mean years of schooling (2011 ... 2025) and the share of
                                university graduates by sex and age band (2011 and 2025)
    docs/data/work.json         labour force participation rate, women and men aged 15+,
                                for the 26 NUTS-2 regions (2014 ... 2025) and the provinces
                                of each region
    docs/data/health.json       doctors and hospital beds per 100,000 people per province
                                (2007 ... 2024), and visits per physician in Türkiye
    docs/data/site.json         the years each source covers, for the source line in the menu

No figure on the site is typed by hand: every number the page shows comes from
these files. The script stops with an error if a check fails, and writes nothing.

Dotted map: the province shapes are projected onto a flat 360-unit-wide drawing
(longitude and latitude scaled by the cosine of Türkiye's middle latitude, so
shapes are not stretched), then a regular grid of points is laid over it. Each
grid point inside a province becomes a dot of that province. A few small provinces
contain no grid point; they get one dot at their label point (see place_dots).
"""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))

from src.boundaries import GEOJSON_FILE, _plate_from_feature  # noqa: E402
from src.clean_gdp import N_PROVINCES, NATIONAL_CODE, ValidationError  # noqa: E402
from src.clean_gdp_volume import REFERENCE_YEAR  # noqa: E402
from src.clean_education import AGE_BANDS  # noqa: E402
from src.clean_labour import N_REGIONS  # noqa: E402
from src.i18n import TEXTS  # noqa: E402
from src.convergence import (  # noqa: E402
    SERIES,
    all_beta_results,
    all_population_checks,
    data_gaps,
    load_provinces,
    sigma_convergence,
)

NOMINAL_FILE = ROOT / "data" / "clean" / "gdp_per_capita.csv"
EDU_MEAN_FILE = ROOT / "data" / "clean" / "education_mean_years.csv"
EDU_SHARE_FILE = ROOT / "data" / "clean" / "education_university_share.csv"
WORK_RATE_FILE = ROOT / "data" / "clean" / "labour_participation.csv"
WORK_REGION_FILE = ROOT / "data" / "clean" / "labour_regions.csv"
HEALTH_DOCTORS_FILE = ROOT / "data" / "clean" / "health_doctors_per_100k.csv"
HEALTH_BEDS_FILE = ROOT / "data" / "clean" / "health_beds_per_100k.csv"
HEALTH_VISITS_FILE = ROOT / "data" / "clean" / "health_visits_per_physician.csv"
HEALTH_PERSONNEL_FILE = ROOT / "data" / "clean" / "health_personnel.csv"
POPULATION_FILE = ROOT / "data" / "clean" / "population_adnks.csv"
REAL_FILE = ROOT / "data" / "clean" / "gdp_real_per_capita.csv"
OUT_DIR = ROOT / "docs" / "data"
DOCS = ROOT / "docs"

# The published address of the site. Change it here only: this script writes it into the
# link-preview tags (og:url, og:image) of every page. The README links to it as well.
SITE_URL = "https://81ilveri.github.io/"
PAGES = {"index.html": "", "convergence.html": "convergence.html", "method.html": "method.html"}

# Drawing of the dotted map, in SVG units (same frame as design/desktop.html).
MAP_WIDTH = 360
MAP_PAD = 1.5           # empty margin left and right of the country
GRID_STEP = 6.2         # distance between neighbouring dots
GRID_OFFSET = 3.1       # first grid line (half a step)

# Same choices as the Streamlit convergence page (views/convergence_view.py).
ALPHA = 0.05            # significance level used to pick the reading sentences
RECENT = (2022, 2025)   # the period the price-effect section is about


# --- Per-province values -------------------------------------------------------------

def load_panel() -> pd.DataFrame:
    """Nominal and real series in one table, one row per unit (81 + Türkiye) and year."""
    nominal = pd.read_csv(NOMINAL_FILE, dtype={"plate_code": str})
    real = pd.read_csv(REAL_FILE, dtype={"plate_code": str})
    real = real.drop(columns=["province", "gdp_pc_rel_tr"])     # both already in `nominal`
    return nominal.merge(real, on=["plate_code", "year"], how="outer", validate="one_to_one")


def check_panel(panel: pd.DataFrame) -> list[int]:
    """Stop unless every unit has every year and every value; return the years."""
    errors = []
    years = sorted(panel["year"].unique())
    if years != list(range(years[0], years[-1] + 1)):
        errors.append(f"years are not consecutive: {years}")
    provinces = panel.loc[panel["plate_code"] != NATIONAL_CODE, "plate_code"].unique()
    if sorted(provinces, key=int) != [str(i) for i in range(1, N_PROVINCES + 1)]:
        errors.append(f"expected plate codes 1-{N_PROVINCES}, found {len(provinces)} provinces")
    if NATIONAL_CODE not in set(panel["plate_code"]):
        errors.append("Türkiye row missing")
    counts = panel.groupby("plate_code")["year"].nunique()
    short = counts[counts != len(years)]
    if len(short):
        errors.append(f"units without all {len(years)} years: {dict(short)}")
    values = panel.drop(columns=["province", "plate_code", "year"])
    if values.isna().any().any():
        errors.append(f"missing values: {int(values.isna().sum().sum())}")
    if (values <= 0).any().any():
        errors.append("non-positive values")
    if errors:
        raise ValidationError("Panel check failed:\n- " + "\n- ".join(errors))
    return [int(y) for y in years]


def province_records(panel: pd.DataFrame, years: list[int]) -> dict:
    """One record per unit, each series as an array in year order."""
    def series(rows: pd.DataFrame, column: str, digits: int | None) -> list:
        values = rows.set_index("year").loc[years, column]
        return [int(v) for v in values] if digits is None else [round(float(v), digits) for v in values]

    records = []
    for plate, rows in panel.groupby("plate_code"):
        records.append({
            "plate": plate,
            "name": rows["province"].iloc[0],
            "tl": series(rows, "gdp_pc_tl", None),                # TL, current prices
            "usd": series(rows, "gdp_pc_usd", None),              # USD, current prices
            "rel": series(rows, "gdp_pc_rel_tr", 2),              # Türkiye = 100, nominal
            "real_tl": series(rows, "gdp_pc_real_tl", None),      # TL at 2009 prices (chained volume)
            "real_rel": series(rows, "gdp_pc_real_rel_tr", 2),    # Türkiye = 100, real
            "population": series(rows, "population", None),      # derived, see build_real_gdp.py
        })
    national = next(r for r in records if r["plate"] == NATIONAL_CODE)
    provinces = sorted((r for r in records if r["plate"] != NATIONAL_CODE), key=lambda r: int(r["plate"]))
    return {
        "years": years,
        "real_reference_year": REFERENCE_YEAR,
        "turkey": national,
        "provinces": provinces,
    }


# --- Education ---------------------------------------------------------------------------

def education_records() -> dict:
    """Mean years of schooling per year, and university graduate shares by sex and age band.

    Shares are in % of people whose level is known, kept with 4 decimals, as
    [first year, last year]. women_ahead lists, per age band and year, the plate codes of
    the provinces where the women's share is higher than the men's (before rounding).
    """
    mean = pd.read_csv(EDU_MEAN_FILE, dtype={"plate_code": str})
    share = pd.read_csv(EDU_SHARE_FILE, dtype={"plate_code": str})
    for name, table in (("mean years", mean), ("graduate shares", share)):
        if table.isna().any().any():
            raise ValidationError(f"education {name}: missing values")
        plates = set(table["plate_code"]) - {NATIONAL_CODE}
        if plates != {str(i) for i in range(1, N_PROVINCES + 1)} or NATIONAL_CODE not in set(table["plate_code"]):
            raise ValidationError(f"education {name}: expected 81 provinces and Türkiye")

    years = sorted(int(y) for y in mean["year"].unique())
    if years != list(range(years[0], years[-1] + 1)) or len(mean) != (N_PROVINCES + 1) * len(years):
        raise ValidationError("education mean years: a province or year is missing")
    share_years = sorted(int(y) for y in share["year"].unique())
    bands = [band for band in AGE_BANDS if band in set(share["age_band"])]   # 25-34 first
    sexes = ["female", "male", "total"]
    if len(share) != (N_PROVINCES + 1) * len(share_years) * len(bands) * len(sexes):
        raise ValidationError("education graduate shares: a province, year, sex or age band is missing")

    by_unit = share.set_index(["plate_code", "age_band", "sex", "year"])["share"]
    unknown = share.set_index(["plate_code", "age_band", "sex", "year"])[["known", "unknown"]]

    def graduates(plate: str) -> dict:
        return {band: {sex: [round(float(by_unit[(plate, band, sex, y)]), 4) for y in share_years]
                       for sex in sexes} for band in bands}

    records = []
    for plate, rows in mean.groupby("plate_code"):
        records.append({
            "plate": plate,
            "name": rows["province"].iloc[0],
            "mean": [round(float(v), 1) for v in rows.set_index("year").loc[years, "mean_years"]],
            "grad": graduates(plate),
        })
    national = next(r for r in records if r["plate"] == NATIONAL_CODE)
    provinces = sorted((r for r in records if r["plate"] != NATIONAL_CODE), key=lambda r: int(r["plate"]))

    women_ahead = {
        band: [[p["plate"] for p in provinces
                if by_unit[(p["plate"], band, "female", y)] > by_unit[(p["plate"], band, "male", y)]]
               for y in share_years]
        for band in bands}
    unknown_share = {}   # people with unknown level, % of everyone in the band (Türkiye, both sexes)
    for band in bands:
        rows = [unknown.loc[(NATIONAL_CODE, band, "total", y)] for y in share_years]
        unknown_share[band] = [round(float(r["unknown"] / (r["known"] + r["unknown"]) * 100), 4) for r in rows]

    return {
        "years": years,
        "share_years": share_years,
        "bands": bands,
        "turkey": national,
        "provinces": provinces,
        "women_ahead": women_ahead,
        "unknown_share": unknown_share,
    }


# --- Work (labour force participation) ------------------------------------------------------

def work_records() -> dict:
    """Labour force participation rate (%) of women and men aged 15+, per region and year.

    The split by sex is regional (26 NUTS-2 regions), not by province: each region lists its plate
    codes and province names, in TÜİK's order. gap = men minus women, in percentage points,
    from the one-decimal published rates. women_below_men says, per year, whether the
    highest women's rate of any region is below the lowest men's rate of any region.
    """
    rates = pd.read_csv(WORK_RATE_FILE)
    links = pd.read_csv(WORK_REGION_FILE, dtype={"plate_code": str})
    if rates.isna().any().any() or links.isna().any().any():
        raise ValidationError("work: missing values")
    if set(links["plate_code"]) != {str(i) for i in range(1, N_PROVINCES + 1)} or links["plate_code"].duplicated().any():
        raise ValidationError("work: every province must be in exactly one region")
    codes = set(rates["region_code"])
    if NATIONAL_CODE not in codes or len(codes - {NATIONAL_CODE}) != N_REGIONS or set(links["region_code"]) != codes - {NATIONAL_CODE}:
        raise ValidationError(f"work: expected {N_REGIONS} regions and Türkiye, each with its provinces")

    years = sorted(int(y) for y in rates["year"].unique())
    if years != list(range(years[0], years[-1] + 1)) or len(rates) != (N_REGIONS + 1) * len(years) * 2:
        raise ValidationError("work: a region, year or sex is missing")
    value = rates.set_index(["region_code", "sex", "year"])["rate"]

    def unit(code: str) -> dict:
        female = [round(float(value[(code, "female", y)]), 1) for y in years]
        male = [round(float(value[(code, "male", y)]), 1) for y in years]
        return {"female": female, "male": male, "gap": [round(m - f, 1) for f, m in zip(female, male)]}

    # Province order inside a region: as TÜİK writes the region's name.
    order = {}
    for name, rows in links.groupby("region"):
        names = [n.strip() for n in name.split(",")]
        if sorted(names) != sorted(rows["province"]):
            raise ValidationError(f"work: region {name!r} does not match its provinces")
        order[rows["region_code"].iloc[0]] = (name, [rows.set_index("province").loc[n, "plate_code"] for n in names], names)

    regions = [{"code": code, "name": order[code][0], "plates": order[code][1],
                "provinces": order[code][2], **unit(code)}
               for code in sorted(order)]
    women_below_men = [max(r["female"][i] for r in regions) < min(r["male"][i] for r in regions)
                       for i in range(len(years))]
    return {"years": years, "turkey": unit(NATIONAL_CODE), "regions": regions,
            "women_below_men": women_below_men}


# --- Health ---------------------------------------------------------------------------------

def health_records() -> dict:
    """Doctors and hospital beds per 100,000 people, per province and year, and visits per
    physician for Türkiye.

    Doctors per 100,000 use the official ADNKS population (see src/clean_health.py), kept with
    4 decimals; beds per 100,000 are TÜİK's own rate (one decimal). Both cover the years for
    which the doctors rate exists (2007 ...), so the slider is the same for both views.
    """
    doctors = pd.read_csv(HEALTH_DOCTORS_FILE, dtype={"plate_code": str})
    beds = pd.read_csv(HEALTH_BEDS_FILE, dtype={"plate_code": str})
    visits = pd.read_csv(HEALTH_VISITS_FILE)
    years = sorted(int(y) for y in doctors["year"].unique())
    if years != list(range(years[0], years[-1] + 1)):
        raise ValidationError(f"health: doctors years are not consecutive: {years}")
    if not set(years) <= set(beds["year"]):
        raise ValidationError(f"health: beds per 100,000 do not cover the years {years[0]}–{years[-1]}")
    beds = beds[beds["year"].isin(years)]
    units = {str(i) for i in range(1, N_PROVINCES + 1)} | {NATIONAL_CODE}
    for name, table in (("doctors", doctors), ("beds", beds)):
        if table.isna().any().any() or set(table["plate_code"]) != units or len(table) != len(units) * len(years):
            raise ValidationError(f"health {name}: expected 81 provinces and Türkiye in every year, no empty value")
    if visits.isna().any().any():
        raise ValidationError("health: visits per physician has an empty value")
    span = lambda table: [int(table["year"].min()), int(table["year"].max())]   # noqa: E731
    sources = {   # the years each source file covers, for the data and method page
        "personnel": span(pd.read_csv(HEALTH_PERSONNEL_FILE, usecols=["year"])),
        "beds": span(pd.read_csv(HEALTH_BEDS_FILE, usecols=["year"])),
        "population": span(pd.read_csv(POPULATION_FILE, usecols=["year"])),
        "visits": span(visits),
    }

    per = doctors.set_index(["plate_code", "year"])
    bed = beds.set_index(["plate_code", "year"])["beds_per_100k"]

    def unit(plate: str) -> dict:
        return {"doctors": [round(float(per.loc[(plate, y), "per_100k"]), 4) for y in years],
                "beds": [round(float(bed[(plate, y)]), 1) for y in years]}

    names = doctors.drop_duplicates("plate_code").set_index("plate_code")["province"]
    provinces = [{"plate": plate, "name": names[plate], **unit(plate)}
                 for plate in sorted(units - {NATIONAL_CODE}, key=int)]
    turkey = {**unit(NATIONAL_CODE),
              "doctor_count": [int(per.loc[(NATIONAL_CODE, y), "doctors"]) for y in years],
              "population": [int(per.loc[(NATIONAL_CODE, y), "population"]) for y in years]}   # ADNKS
    return {
        "years": years,
        "turkey": turkey,
        "provinces": provinces,
        "visits": {"years": [int(y) for y in visits["year"]], "values": [round(float(v)) for v in visits["visits"]]},
        "sources": sources,
    }


# --- Dotted map ------------------------------------------------------------------------

def load_shapes() -> dict[str, dict]:
    """{plate: {"rings": [outer rings as (n, 2) lon/lat arrays], "label": (lon, lat)}}."""
    with GEOJSON_FILE.open(encoding="utf-8") as f:
        features = json.load(f)["features"]
    shapes = {}
    for feature in features:
        geom = feature["geometry"]
        polygons = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
        props = feature["properties"]
        shapes[_plate_from_feature(feature)] = {
            # outer ring and holes; a point is inside if it is inside an odd number of rings
            "rings": [np.asarray(ring, dtype=float) for polygon in polygons for ring in polygon],
            "label": (float(props["longitude"]), float(props["latitude"])),
        }
    return shapes


class Projection:
    """Longitude/latitude -> drawing units. Equirectangular, true to scale at the middle latitude."""

    def __init__(self, shapes: dict[str, dict]):
        points = np.vstack([ring for s in shapes.values() for ring in s["rings"]])
        self.lon0, self.lat0 = points[:, 0].min(), points[:, 1].max()
        lon_span = points[:, 0].max() - self.lon0
        mid_lat = (points[:, 1].min() + self.lat0) / 2
        self.kx = (MAP_WIDTH - 2 * MAP_PAD) / lon_span
        self.ky = self.kx / math.cos(math.radians(mid_lat))
        self.height = (self.lat0 - points[:, 1].min()) * self.ky

    def __call__(self, lon, lat):
        return MAP_PAD + (np.asarray(lon) - self.lon0) * self.kx, (self.lat0 - np.asarray(lat)) * self.ky


def inside(x: np.ndarray, y: np.ndarray, rings: list[np.ndarray]) -> np.ndarray:
    """Even-odd ray casting: True for points inside the shape (holes respected)."""
    result = np.zeros(x.shape, dtype=bool)
    for ring in rings:
        xs, ys = ring[:, 0], ring[:, 1]
        x1, y1, x2, y2 = xs[:-1], ys[:-1], xs[1:], ys[1:]
        for a, b, c, d in zip(x1, y1, x2, y2):
            crosses = ((b > y) != (d > y)) & (x < (c - a) * (y - b) / (d - b + 1e-300) + a)
            result ^= crosses
    return result


def place_dots(shapes: dict[str, dict], proj: Projection) -> tuple[list, dict, list[str]]:
    """Grid dots per province, plus one marker point per province (its label point)."""
    gx = np.arange(GRID_OFFSET, MAP_WIDTH, GRID_STEP)
    gy = np.arange(GRID_OFFSET, proj.height, GRID_STEP)
    X, Y = np.meshgrid(gx, gy)
    X, Y = X.ravel(), Y.ravel()
    owner = np.full(X.shape, "", dtype=object)
    for plate, shape in shapes.items():
        rings = [np.column_stack(proj(r[:, 0], r[:, 1])) for r in shape["rings"]]
        owner[inside(X, Y, rings) & (owner == "")] = plate

    dots = [[round(float(x), 1), round(float(y), 1), p] for x, y, p in zip(X, Y, owner) if p]
    markers = {}
    added = []
    for plate, shape in shapes.items():
        mx, my = proj(*shape["label"])
        markers[plate] = [round(float(mx), 1), round(float(my), 1)]
        if not any(d[2] == plate for d in dots):
            # too small for the grid: one dot at its label point, so it can still be seen and tapped
            dots.append([markers[plate][0], markers[plate][1], plate])
            added.append(plate)
    dots.sort(key=lambda d: (d[1], d[0]))
    return dots, markers, added


def map_records(shapes: dict[str, dict]) -> tuple[dict, list[str]]:
    proj = Projection(shapes)
    dots, markers, added = place_dots(shapes, proj)
    return {
        "width": MAP_WIDTH,
        "height": round(proj.height, 1),
        "step": GRID_STEP,
        "dots": dots,                 # [x, y, plate]
        "markers": markers,           # plate -> [x, y], used to mark the two selected provinces
        "off_grid": sorted(added, key=int),
    }, added


# --- Convergence -------------------------------------------------------------------------

def _num(value: float, digits: int = 6):
    """Round to `digits` significant digits; NaN becomes null (JSON has no NaN)."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    return float(f"{value:.{digits}g}")


def convergence_records() -> dict:
    df = load_provinces()
    out = {"alpha": ALPHA, "recent": list(RECENT), "series": {}}
    for name, column in SERIES.items():
        sigma = sigma_convergence(df, column)
        out["series"][name] = {
            "sigma": [{"year": int(r.year), "sd_log": _num(r.sd_log), "cv": _num(r.cv)}
                      for r in sigma.itertuples()],
            "beta": [{
                "start": b.start, "end": b.end, "n": b.n,
                "beta": _num(b.beta), "ci_low": _num(b.ci_low), "ci_high": _num(b.ci_high),
                "p": _num(b.p_value), "r2": _num(b.r2), "intercept": _num(b.intercept), "lambda": _num(b.lam),
                # scatter points: province, index at start and end, average annual log growth
                "points": [[p.province, _num(p.rel_start, 5), _num(p.rel_end, 5), _num(p.growth, 5)]
                           for p in b.points.itertuples()],
            } for b in all_beta_results(df, column)],
        }
    out["population"] = [{
        "start": c.start, "end": c.end,
        "beta_pop": _num(c.beta_pop.estimate), "p": _num(c.beta_pop.p_value), "r2": _num(c.r2),
        "beta_pc": _num(c.beta_pc), "beta_gdp": _num(c.beta_gdp), "part": _num(c.migration_part),
    } for c in all_population_checks(df, SERIES["real"])]
    out["gaps"] = {k: _num(v) for k, v in data_gaps().items()}
    return out


# --- Main ----------------------------------------------------------------------------------

def set_site_address(url: str) -> list[str]:
    """Write the site address into the og:url and og:image tags; return the changed pages."""
    if not url.endswith("/"):
        raise ValidationError(f"SITE_URL must end with '/': {url}")
    url_tag = re.compile(r'(<meta property="og:url" content=")[^"]*(")')
    image_tag = re.compile(r'(<meta property="og:image" content=")[^"]*?([^"/]+)(")')
    changed = []
    for page, path in PAGES.items():
        file = DOCS / page
        html = file.read_text(encoding="utf-8")
        new, n_url = url_tag.subn(lambda m: m[1] + url + path + m[2], html)
        new, n_image = image_tag.subn(lambda m: m[1] + url + m[2] + m[3], new)
        if (n_url, n_image) != (1, 1):
            raise ValidationError(f"{page}: expected one og:url and one og:image tag")
        if new != html:
            file.write_text(new, encoding="utf-8")
            changed.append(page)
    return changed


def write_json(path: Path, data: dict) -> int:
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    path.write_text(text, encoding="utf-8")
    return len(text.encode("utf-8"))


def main() -> int:
    try:
        panel = load_panel()
        years = check_panel(panel)
        provinces = province_records(panel, years)

        shapes = load_shapes()
        missing = sorted(set(p["plate"] for p in provinces["provinces"]) - set(shapes), key=int)
        if missing:
            raise ValidationError(f"provinces with no shape on the map: {missing}")
        map_data, added = map_records(shapes)
        no_dot = set(shapes) - {d[2] for d in map_data["dots"]}
        if no_dot:
            raise ValidationError(f"provinces with no dot: {sorted(no_dot, key=int)}")

        convergence = convergence_records()
        education = education_records()
        work = work_records()
        health = health_records()
    except (ValidationError, OSError, KeyError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    try:
        changed = set_site_address(SITE_URL)
    except (ValidationError, OSError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(f"Site address {SITE_URL}: " + (f"updated in {', '.join(changed)}" if changed else "already in every page"))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sizes = {
        "provinces.json": write_json(OUT_DIR / "provinces.json", provinces),
        "map.json": write_json(OUT_DIR / "map.json", map_data),
        "convergence.json": write_json(OUT_DIR / "convergence.json", convergence),
        "texts.json": write_json(OUT_DIR / "texts.json", TEXTS),
        "education.json": write_json(OUT_DIR / "education.json", education),
        "work.json": write_json(OUT_DIR / "work.json", work),
        "health.json": write_json(OUT_DIR / "health.json", health),
        "site.json": write_json(OUT_DIR / "site.json", {
            "gdp_years": [years[0], years[-1]],
            "edu_years": [education["years"][0], education["years"][-1]],
            "work_years": [work["years"][0], work["years"][-1]],
            "health_years": [health["years"][0], health["years"][-1]],
        }),
    }
    print(f"Years {years[0]}–{years[-1]} ({len(years)}), {len(provinces['provinces'])} provinces + Türkiye")
    small = ", ".join(next(p["name"] for p in provinces["provinces"] if p["plate"] == a) for a in added)
    print(f"Map: {len(map_data['dots'])} dots, every province has at least one"
          + (f"; off-grid dot for: {small}" if small else ""))
    print(f"Education: mean years {education['years'][0]}–{education['years'][-1]}, "
          f"graduate shares {education['share_years']}, age bands {education['bands']}")
    print(f"Work: {len(work['regions'])} regions + Türkiye, {work['years'][0]}–{work['years'][-1]}, "
          f"{sum(len(r['plates']) for r in work['regions'])} provinces in the regions")
    print(f"Health: {len(health['provinces'])} provinces + Türkiye, {health['years'][0]}–{health['years'][-1]}; "
          f"visits per physician {health['visits']['years'][0]}–{health['visits']['years'][-1]}")
    for name, size in sizes.items():
        print(f"Wrote docs/data/{name} ({size / 1024:.1f} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
