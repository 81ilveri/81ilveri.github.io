# 81 İl: Regional Inequality in Türkiye's 81 Provinces

**Site: https://81ilveri.github.io/** (Turkish by default, English with the TR / EN switch)

An interactive map comparing Türkiye's 81 provinces in four categories, from official TÜİK data:

- **Economy (Ekonomi, called Üretim before):** GDP per capita (output per person), 2004–2025,
  at current prices and in real terms, with an analysis of whether the gap between provinces
  is closing (convergence).
- **Education (Eğitim):** mean years of schooling, 2011–2025, and the share of university
  graduates among women and men, 2011 and 2025.
- **Work (Çalışma):** labour force participation rate of women and men aged 15 and over,
  2014–2025. TÜİK publishes the total rate by province, but the split by women and men only
  for 26 regions (NUTS 2). So this topic shows Türkiye or one region, never two provinces side
  by side, and always names the region. A region of a single province (İstanbul, Ankara,
  İzmir) carries the province's own value.
- **Health (Sağlık):** doctors per 100,000 people and hospital beds per 100,000 people,
  2007–2024, and visits per doctor for Türkiye as a whole, 2009–2024.

**Status:** the static site in `docs/` is published with GitHub Pages: the map (all four categories),
the convergence page and the data and method page, in Turkish and English, for desktop and
phone. The earlier Streamlit app (`app.py`, `views/`) still works and shows the GDP results;
it has no education, work or health category.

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

### Total GDP and GDP volume index

TÜİK MEDAS: **Bölgesel Hesaplar, 2009 bazlı**, 81 provinces + Türkiye, 2004–2025:

- `data/raw/tuik_gdp_total_2004_2025.xls`: GDP in thousand TL, at current prices and in
  chained volume (2009 reference year), for B1G (gross value added), B1GQ (GDP) and
  D21X31 (net taxes on products).
- `data/raw/tuik_gdp_volume_index_2004_2025.xls`: the GDP volume index (2009 = 100, chained).

`python src/clean_gdp_volume.py` keeps the B1GQ (GDP) rows and writes:

| file / column | meaning |
|---------------|---------|
| `gdp_total.csv`: `gdp_current_thousand_tl` | GDP, thousand TL, current prices |
| `gdp_total.csv`: `gdp_chained_thousand_tl` | GDP, thousand TL, chained volume (2009 prices) |
| `gdp_volume_index.csv`: `gdp_volume_index` | volume index, 2009 = 100 |

Both have `province`, `plate_code`, `year` as in `gdp_per_capita.csv`. The script finds the
blocks by their labels and stops with an error unless: B1G + D21X31 = B1GQ at current prices;
the 81 provinces add up to Türkiye at current prices; chained volume equals current prices in
2009 (the reference year); and the index file matches the chained levels (to rounding).
Chained volumes are **not additive**: the 81 provinces' chained GDP differs from Türkiye's by
up to 0.26% (largest in 2023). This is expected and only reported.

`python src/build_real_gdp.py` then writes `data/clean/gdp_real_per_capita.csv`:

| column | meaning |
|--------|---------|
| `population` | derived: GDP at current prices ÷ GDP per capita at current prices |
| `gdp_pc_real_tl` | chained-volume GDP ÷ population (TL at 2009 prices) |
| `gdp_pc_real_rel_tr` | real GDP per capita ÷ Türkiye's in the same year × 100 |
| `gdp_pc_rel_tr` | the nominal index, copied from `gdp_per_capita.csv` |

Population is not an official series here: it is derived from TÜİK's own two figures. The
script checks that the 81 derived populations add up to Türkiye's every year (largest gap
0.005%, in 2004) and that the real and nominal indices are equal in 2009.

### Education

TÜİK MEDAS, **Ulusal Eğitim İstatistikleri** (National Education Statistics), two pipe-separated
CSV exports with the provinces in columns, stored unchanged in `data/raw/`:

- `tuik_mean_years_schooling_2011_2025.csv`: Ortalama Eğitim Süresi (mean years of schooling,
  population aged 25 and over, both sexes), every year 2011–2025, one decimal.
- `tuik_education_level_by_sex_age_2011_2025.csv`: Bitirilen Eğitim Düzeyi (number of people
  by sex, age group and completed level), 2011 and 2025. Empty cells mean zero.

`python src/clean_education.py` writes to `data/clean/`:

| file | content |
|------|---------|
| `education_mean_years.csv` | `province`, `plate_code`, `year`, `mean_years` |
| `education_level.csv` | `province`, `plate_code`, `year`, `sex`, `sex_en`, `age_group`, `level`, `count` |
| `education_university_share.csv` | per `sex` (female, male, total) and `age_band` (25-34, 25+): `graduates`, `known`, `unknown`, `share` in % |

University graduate share = (Yüksekokul Veya Fakülte + Yüksek Lisans + Doktora) ÷ everyone of
that sex and age band whose level is known (`Bilinmeyen` left out) × 100. The script stops with
an error if a province or year is missing, a value is empty, or the 81 provinces do not add up
to Türkiye in every cell of the counts file. Provinces are where people live, not where they
studied.

### Work: labour force participation

TÜİK MEDAS, **Hanehalkı İşgücü Araştırması** (Household Labour Force Survey), stored unchanged
in `data/raw/tuik_labour_participation_by_sex_nuts2_2014_2025.csv`: İşgücüne Katılma Oranı (%)
by sex, ages 15+ and 15-64, 2014–2025, for the 26 NUTS-2 regions and Türkiye, one decimal.
Pipe-separated, with the regions in columns (`Antalya, Isparta, Burdur-TR61`). Only the 15+
rows are used. TÜİK also publishes the total rate (both sexes) by province; the split by sex
used here exists only for the 26 regions.

`python src/clean_labour.py` writes to `data/clean/`:

| file | content |
|------|---------|
| `labour_participation.csv` | `region_code`, `region`, `year`, `sex` (female, male), `rate` in %, for 26 regions and Türkiye |
| `labour_regions.csv` | `plate_code`, `province`, `region_code`, `region`: the region of each of the 81 provinces |

Each province is linked to its region from the province names in the column headers. The
script stops with an error if a name is not one of the 81 provinces, if a province is in no
region or in two, if a region or year is missing, or if a value is empty. The rates are
survey estimates, so small differences between regions or years should not be over-read.

### Health and official population

TÜİK MEDAS, stored unchanged in `data/raw/` (pipe-separated, provinces in columns unless noted):

- `tuik_health_personnel_by_type_sector_2002_2024.csv`: Sağlık Personeli Sayısı, number of
  health personnel by type (specialist, general practitioner and resident doctors, dentists,
  nurses, midwives, pharmacists) and sector (Ministry of Health, university, private).
- `tuik_hospital_beds_per_100k_2002_2024.csv`: hospital beds per 100,000 people, TÜİK's own rate.
- `tuik_visits_per_physician_turkiye_2009_2024.csv`: visits per physician, Türkiye only.
- `tuik_population_adnks_2007_2025.csv`: ADNKS (address-based) population by province, one row
  per province and year; some numbers are written in scientific notation (`1.2573836E7`).

`python src/clean_health.py` writes to `data/clean/`:

| file | content |
|------|---------|
| `population_adnks.csv` | `province`, `plate_code`, `year`, `population` |
| `health_personnel.csv` | `province`, `plate_code`, `year`, `type`, `sector`, `count` |
| `health_doctors_per_100k.csv` | `province`, `plate_code`, `year`, `doctors`, `population`, `per_100k` |
| `health_beds_per_100k.csv` | `province`, `plate_code`, `year`, `beds_per_100k` |
| `health_visits_per_physician.csv` | `year`, `visits` (Türkiye) |

Doctors per 100,000 people = (Uzman + Pratisyen + Asistan Hekim, all three sectors) ÷ ADNKS
population of the same year × 100,000; dentists, nurses, midwives and pharmacists are left
out. This uses the official ADNKS population, not the population derived from the GDP files
(total GDP ÷ GDP per capita), which is higher; the Economy calculations are unchanged. The
script stops with an error if a province, year, personnel type or sector is missing, if a
value is empty, or if the 81 provinces do not add up to Türkiye (personnel and population).
Doctors are counted where they work and people also use hospitals in other provinces, so the
rate says where doctors are, not who they treat. Small provinces can change sharply from year
to year.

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
docs/          the static website (published with GitHub Pages, see below)
app.py         Streamlit entry point: language, navigation, shared title and footer
views/         the Streamlit app's pages (map, convergence)
.streamlit/    Streamlit settings (visitors see no developer toolbar items)
```

## The website: `docs/`

A static site with no framework and no build step: plain HTML, CSS and JavaScript modules.
GitHub Pages serves the `docs/` folder of the `main` branch as it is.

```
docs/index.html         Map: two provinces compared, dotted map by year, ranked list;
                        categories Ekonomi (GDP), Eğitim (education), Çalışma (work)
                        and Sağlık (health)
docs/convergence.html   Convergence: summary, sigma and beta charts, nominal vs real,
                        population shift, price effect
docs/method.html        Data and method: sources, definitions, known limits
docs/css/site.css       all styles (desktop, and a phone layout below 800 px)
docs/js/common.js       translation, number formatting (Turkish / English), shared page shell
docs/js/texts.js        texts used only by the site; the rest come from src/i18n.py
docs/js/*-page.js       the logic of each page; charts are drawn as SVG by hand
docs/js/counter.js      visitor counter (GoatCounter, see below)
docs/data/*.json        every figure the site shows, written by src/export_web.py
```

No figure is typed by hand in the HTML or JavaScript: every number comes from the JSON
files. The page state (language, topic, provinces, year, series, period) is kept in the URL,
so a link opens the same view. Links without a topic open Ekonomi (the former Üretim), so old
links keep working.

`python src/export_web.py` reads `data/clean/`, the boundary file, `src/convergence.py`
and `src/i18n.py`, and writes:

| file | content |
|------|---------|
| `provinces.json` | per province and year: TL, USD, index, real TL (2009 prices), real index, population |
| `map.json` | the dot grid of the map: each dot's position and province, and a marker per province |
| `convergence.json` | sigma and beta results for both series, the population split, data checks |
| `texts.json` | the Turkish and English texts of `src/i18n.py` |
| `education.json` | mean years per province and year; graduate shares by sex and age band; the provinces where women lead; the share of unknown level |
| `work.json` | per region (26) and year: women's and men's labour force participation rate and the gap in points, the provinces of each region, and per year whether the highest women's rate is below the lowest men's rate |
| `health.json` | per province and year (2007–2024): doctors and hospital beds per 100,000 people; Türkiye's doctor count and ADNKS population; visits per doctor in Türkiye; the years each health source covers |
| `site.json` | the years each source covers, for the source line in the menu |

It stops with an error unless there are 81 provinces, consecutive years, no missing or
non-positive values, and at least one map dot per province. Run it again after the data
changes. To view the site locally (the pages load JSON, so opening the files directly
does not work):

```bash
cd docs && python3 -m http.server 8000   # then open http://localhost:8000
```

**Site address.** It is set in one place, `SITE_URL` in `src/export_web.py`: the script writes
it into the link-preview tags (`og:url`, `og:image`) of every page. To move the site, change
`SITE_URL`, run `python src/export_web.py`, and update the link at the top of this README.

**Visitor counter.** `docs/js/counter.js` loads [GoatCounter](https://www.goatcounter.com/)
(no cookies). It counts each page once per load, sends only the path (never the `?...` part),
is not loaded on localhost, and nothing on the page depends on it, so the site works when it
is blocked.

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
python src/clean_gdp_volume.py   # TÜİK .xls -> data/clean/gdp_total.csv, gdp_volume_index.csv
python src/build_real_gdp.py     # -> data/clean/gdp_real_per_capita.csv (run after the two above)
python src/fetch_boundaries.py   # downloads the Natural Earth boundaries (once)
python src/clean_education.py    # TÜİK .csv -> data/clean/education_*.csv
python src/clean_labour.py       # TÜİK .csv -> data/clean/labour_*.csv
python src/clean_health.py       # TÜİK .csv -> data/clean/health_*.csv, population_adnks.csv
python src/export_web.py         # -> docs/data/*.json for the website (run last)
```

Print the convergence results in the terminal:

```bash
python -m src.convergence
```

`clean_gdp.py` finds the header row, the USD/TL blocks and the year column by their
labels, so it keeps working when TÜİK adds a new year. It stops with an error if
the data does not contain exactly 81 provinces (plate codes 1–81) plus Türkiye,
if any province-year is missing, non-positive or duplicated.

## The Streamlit app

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
- Hover shows the province name, the index, and GDP per capita in TL and USD.
- Tables of the 5 highest and 5 lowest provinces, with their own year selector
  (Plotly's slider runs in the browser, so the Python tables cannot follow it).

### Adding or changing text

All user-facing text lives in `src/i18n.py`, in one dictionary per language.
To add text for a new feature, add the same key to both dictionaries and use
`t(lang, "key")` in the code. Run `python -m src.i18n` to check that both
languages have the same keys.

## Convergence page (Yakınsama)

The second page asks whether provinces are getting closer to each other over time, for the
81 provinces, relative to Türkiye (= 100). A switch chooses the series:

- **Nominal** (`gdp_pc_rel_tr`, current prices): relative to Türkiye, so national inflation
  and growth drop out, but differences in *price* movements between provinces remain.
- **Real** (`gdp_pc_real_rel_tr`, chained volume): removes the province's own price changes
  too, leaving only relative output volume. The two are equal in 2009.

The analysis lives in `src/convergence.py`, without any Streamlit code, so it can be run and
tested on its own (`python -m src.convergence` prints everything below for both series).

- **Sigma convergence:** for each year, the standard deviation of ln(index) across
  provinces and the coefficient of variation (sd ÷ mean). A falling line means
  provinces are getting closer.
- **Beta convergence:** average annual log growth of the index over a period,
  regressed on ln(start index / 100). OLS with heteroskedasticity-robust (HC3) standard
  errors, via statsmodels. β < 0 means provinces that started lower grew faster.
  Implied convergence speed: λ = −ln(1 + β·T) / T. Run for 2004–2025, 2004–2014,
  2014–2022 and 2022–2025.
- **Nominal vs real:** both series side by side, with a sentence per period chosen from the
  results (e.g. convergence weaker in real terms, or visible only in real terms).

  | Period | β nominal | p | β real | p |
  |---|---|---|---|---|
  | 2004–2025 | −0.0158 | <0.001 | −0.0142 | <0.001 |
  | 2004–2014 | −0.0152 | <0.001 | −0.0116 | <0.001 |
  | 2014–2022 | −0.0004 | 0.909 | −0.0101 | 0.001 |
  | 2022–2025 | −0.0810 | <0.001 | −0.0560 | <0.001 |

- **Population and migration:** the per-capita index is GDP share ÷ population share, so
  with the same regressor β(per capita) = β(GDP share) − β(population share) exactly (OLS is
  linear). Population-share growth is regressed on ln(start real index); a positive β means
  richer provinces gained population share. Over 2004–2025, β = +0.0078 (p = 0.004): about
  55% of the real per-capita convergence comes from this shift. Population shares change
  through both migration and birth rates, and this data cannot separate the two.
- **Is it a price effect? (preliminary):** for 2022–2025, the page compares nominal and
  real β: about 69% of the nominal slope remains in the real series, and about 31% comes
  from relative prices. So there is a price effect, but the convergence is not only prices.
  Agriculture's share of GDP was also tested (`python -m src.convergence` prints it) and did
  not explain the 2022–2025 catch-up.
- **Caveats (also shown in the app):** provinces are not weighted by population; chained
  volumes are not additive across provinces; population is derived from TÜİK's own figures;
  the real series rests on TÜİK's regional price estimates (single large plants, e.g. the
  Kırıkkale refinery, can make nominal and real differ a lot); the measures describe
  patterns, not causes.
