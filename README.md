# Turkey's 81 Provinces: Regional Inequality Map

An interactive map comparing Turkey's 81 provinces: regional inequality,
convergence over time, and a development index whose weights the user chooses.

**Status:** step 1 of the project, data cleaning. The map and analysis come later.

## Data source

TÜİK (Turkish Statistical Institute), Merkezi Dağıtım Sistemi (MEDAS):
**Bölgesel Hesaplar > Kişi Başına GSYH, 2009 bazlı**
(GDP per capita by province, 2009 base year), 2004–2025, in current prices in TL and USD.

The original export is stored unchanged in `data/raw/tuik_gdp_per_capita_2004_2025.xls`.
Files in `data/raw/` are never modified; all cleaning happens in code.

## Project structure

```
data/raw/      original downloads (read-only)
data/clean/    cleaned outputs created by the scripts
src/           Python scripts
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

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python src/clean_gdp.py
```

The script finds the header row, the USD/TL blocks and the year column by their
labels, so it keeps working when TÜİK adds a new year. It stops with an error if
the data does not contain exactly 81 provinces (plate codes 1–81) plus Türkiye,
if any province-year is missing, non-positive or duplicated.
