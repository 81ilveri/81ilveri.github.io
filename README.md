# Turkey's 81 Provinces: Regional Inequality Map

An interactive map comparing Turkey's 81 provinces: regional inequality,
convergence over time, and a development index whose weights the user chooses.

**Status:** data cleaning and a first interactive map of GDP per capita are done.
The analysis (inequality, convergence, development index) comes next.

## Data sources

### GDP per capita

TÜİK (Turkish Statistical Institute), Merkezi Dağıtım Sistemi (MEDAS):
**Bölgesel Hesaplar > Kişi Başına GSYH, 2009 bazlı**
(GDP per capita by province, 2009 base year), 2004–2025, in current prices in TL and USD.

The original export is stored unchanged in `data/raw/tuik_gdp_per_capita_2004_2025.xls`.
Files in `data/raw/` are never modified; all cleaning happens in code.

### Sector shares of GDP

TÜİK MEDAS: **Bölgesel Hesaplar > Sektörlerin GSYH İçindeki Payı, 2009 bazlı**, current
prices, A10 sectors, 81 provinces + Türkiye, 2004–2025. The original export is stored
unchanged in `data/raw/tuik_sector_shares_2004_2025.xls`. `python src/clean_sectors.py`
writes `data/clean/sector_shares.csv`, one row per unit, year and sector:

| column           | meaning                                                                    |
|------------------|----------------------------------------------------------------------------|
| `province`, `plate_code`, `year` | as in `gdp_per_capita.csv`                                 |
| `sector_code`    | A10 code: A, BTE, F, GTI, J, K, L, M_N, OTQ, RTU, plus C                   |
| `sector_name`    | TÜİK's Turkish name; `sector_name_en`: English name                       |
| `a10`            | `False` for C (manufacturing), which is part of BTE (industry): never add it to the others |
| `share`          | share of the province's GDP in %, as published by TÜİK                     |
| `share_gva`      | share of gross value added in % (the 10 A10 sectors rescaled to sum to 100) |

The 10 published shares add up to 87.5–90.3, not 100, because GDP also includes net taxes
on products, which belong to no sector. Within a year, this sum is the same for every
province (to within 0.05), so the taxes are spread in proportion to value added. The
script checks this, and that C never exceeds BTE.

### Province boundaries

[Natural Earth](https://www.naturalearthdata.com/) 1:10m *Admin 1 – States, Provinces*,
release v5.1.2 ([GitHub](https://github.com/nvkelso/natural-earth-vector)).
**Licence: public domain** ([terms of use](https://www.naturalearthdata.com/about/terms-of-use/)).
Made with Natural Earth.

`data/raw/turkey_provinces_natural_earth.geojson` contains the 81 Turkish features of
that world file, with geometry and properties unchanged. It is created by
`python src/fetch_boundaries.py`. Provinces are matched to the data by plate code,
taken from the ISO 3166-2 code (`TR-34` → 34), and the Turkish names are checked as well.
The app stops with an error if any of the 81 provinces does not match.

## Project structure

```
data/raw/      original downloads (read-only)
data/clean/    cleaned outputs created by the scripts
src/           Python code (cleaning, boundaries, figures, convergence analysis, translations)
app.py         Streamlit entry point: language, navigation, shared title and footer
views/         the app's pages (map, convergence)
.streamlit/    Streamlit settings (visitors see no developer toolbar items)
```

## Cleaned data: `data/clean/gdp_per_capita.csv`

One row per province per year (long/tidy format), UTF-8:

| column          | meaning                                                         |
|-----------------|-----------------------------------------------------------------|
| `province`      | province name with Turkish characters (`Türkiye` for national) |
| `plate_code`    | licence-plate code `1`–`81`; `TR` for the national total        |
| `year`          | year                                                            |
| `gdp_pc_tl`     | GDP per capita, TL, current prices                              |
| `gdp_pc_usd`    | GDP per capita, USD, current prices                             |
| `gdp_pc_rel_tr` | province TL value ÷ Türkiye TL value in the same year × 100     |

Values are nominal (current prices), so the TL level is not comparable across years
because of inflation. `gdp_pc_rel_tr` (Türkiye = 100) is the measure to use for
comparisons over time. To keep provinces only, filter out `plate_code == "TR"`.

## How to run

Set up once:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Start the interactive map (opens in your browser at http://localhost:8501):

```bash
streamlit run app.py
```

The cleaned CSV and the boundary file are already in the repository. To rebuild them:

```bash
python src/clean_gdp.py          # TÜİK .xls -> data/clean/gdp_per_capita.csv
python src/clean_sectors.py      # TÜİK .xls -> data/clean/sector_shares.csv
python src/fetch_boundaries.py   # downloads the Natural Earth boundaries (once)
```

Print the convergence results in the terminal:

```bash
python -m src.convergence
```

`clean_gdp.py` finds the header row, the USD/TL blocks and the year column by their
labels, so it keeps working when TÜİK adds a new year. It stops with an error if
the data does not contain exactly 81 provinces (plate codes 1–81) plus Türkiye,
if any province-year is missing, non-positive or duplicated.

## The app

- Choropleth map of the 81 provinces coloured by `gdp_pc_rel_tr`, animated by year with
  Plotly's own slider and a Play/Pause button. All years are sent to the browser as
  animation frames, so the map changes instantly while the slider is dragged.
  The page opens on the latest year.
- The mouse wheel scrolls the page, not the map; zoom with the map's +/- buttons.
  On phones and tablets, dragging the map is also off, so a finger drag scrolls the page
  (tap a province to see its values). Touch devices are recognised from the browser's
  User-Agent header (`src/device.py`). iPads that report themselves as a Mac get
  the desktop behaviour.
- Diverging colour scale on a **log scale** centred on 100: blue above the national
  average, red below. Halving (50) and doubling (200) are equally far from the centre.
  The legend is labelled with the original index values (25, 50, 100, 200), and the
  colour range (25–400) is the same for every year, so colours are comparable across years.
- Transparent background, so the map fits Streamlit's light and dark themes.
- **Language:** Turkish by default, English via the TR / EN switch at the top right.
  The choice is stored in the URL (`?lang=en` / `?lang=tr`), so reloads and shared links keep it.
  All visible text, including map labels and hover text, switches language. Numbers follow the
  language: `1.142.649` and `159,9` in Turkish, `1,142,649` and `159.9` in English.
  Province names stay in Turkish in both languages.

### Adding or changing text

All user-facing text lives in `src/i18n.py`, in one dictionary per language.
To add text for a new feature, add the same key to both dictionaries and use
`t(lang, "key")` in the code. Run `python -m src.i18n` to check that both
languages have the same keys.
- Hover shows the province name, the index, and GDP per capita in TL and USD.
- Tables of the 5 highest and 5 lowest provinces, with their own year selector
  (Plotly's slider runs in the browser, so the Python tables cannot follow it).

## Convergence page (Yakınsama)

The second page asks whether provinces are getting closer to each other over time.
It uses `gdp_pc_rel_tr` (Türkiye = 100) for the 81 provinces. Dividing by the national
value removes inflation and national growth. The analysis lives in
`src/convergence.py`, without any Streamlit code, so it can be run and tested on its own.

- **Sigma convergence:** for each year, the standard deviation of ln(index) across
  provinces and the coefficient of variation (sd ÷ mean). A falling line means
  provinces are getting closer.
- **Beta convergence:** average annual log growth of the index over a period,
  regressed on ln(start index / 100). OLS with heteroskedasticity-robust (HC3) standard
  errors, via statsmodels. β < 0 means provinces that started lower grew faster.
  Implied convergence speed: λ = −ln(1 + β·T) / T. Run for 2004–2025,
  2004–2014 and 2014–2025.
- **Caveats (also shown in the app):** provinces are not weighted by population; the
  data are nominal GDP relative to the national average; the measures describe
  patterns, not causes.
- **Is it a price effect? (preliminary):** in 2022–2025, could the catch-up come from
  farm prices raising agricultural provinces' nominal GDP? Average annual growth of the
  index is regressed on (a) ln(starting index), (b) agriculture's share of GDP in the year
  before the period, and (c) both, with HC3 errors. The same is run for 2014–2022, with the
  2013 agriculture share. In 2022–2025, agriculture's effect on its own (b) disappears in
  (c), while the starting index's coefficient barely changes, so in this test agriculture
  does not explain the convergence.
