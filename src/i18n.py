"""All user-facing text of the app, in Turkish and English, plus number formatting.

To translate a new feature: add a key to BOTH dictionaries below and use
    t(lang, "my_key")             or    t(lang, "my_key", year=2025)
in the code. A test at the bottom of this file (run: python -m src.i18n)
checks that both languages have the same keys.

Province names are data, not translated: they stay Turkish in both languages.
"""

LANGUAGES = {"tr": "TR", "en": "EN"}   # code -> label on the switch
DEFAULT_LANGUAGE = "tr"

TEXTS = {
    "tr": {
        "page_title": "Türkiye: illere göre kişi başına GSYH",
        "title": "Türkiye'nin 81 ilinde kişi başına GSYH",
        "description": (
            "Göreli endeks: ilin kişi başına GSYH'si ÷ Türkiye'nin kişi başına GSYH'si × 100. "
            "Mavi = ülke ortalamasının üzerinde, kırmızı = altında. "
            "Haritanın altındaki yıl çubuğunu sürükleyin veya Oynat'a basın."
        ),
        # map
        "legend_title": "Endeks, Türkiye = 100 (logaritmik ölçek)",
        "slider_prefix": "Yıl: ",
        "play": "▶ Oynat",
        "pause": "❚❚ Duraklat",
        "hover_index": "Endeks (Türkiye = 100)",
        "hover_gdp": "Kişi başına GSYH",
        # Plotly number templates: ',' = thousands separator, '.1f' = one decimal.
        # The actual separator characters come from "plotly_separators".
        "hover_tl": "%{customdata[2]:,.0f} TL",
        "hover_usd": "%{customdata[3]:,.0f} ABD doları",
        "plotly_separators": ",.",        # decimal ',' then thousands '.'
        # tables
        "tables_heading": "En yüksek ve en düşük iller",
        "table_year_label": "Tablolar için yıl (harita çubuğundan bağımsız)",
        "top5": "{year} yılında en yüksek 5 il",
        "bottom5": "{year} yılında en düşük 5 il",
        "col_province": "İl",
        "col_index": "Endeks (TR = 100)",
        "col_tl": "Kişi başına GSYH (TL)",
        "col_usd": "Kişi başına GSYH (ABD doları)",
        # footer
        "footer": (
            "Veri: TÜİK, Kişi Başına GSYH (2009 bazlı), cari fiyatlarla. "
            "Sınırlar: Natural Earth (kamu malı)."
        ),
    },
    "en": {
        "page_title": "Turkey: GDP per capita by province",
        "title": "GDP per capita across Turkey's 81 provinces",
        "description": (
            "Relative index: province GDP per capita ÷ Türkiye GDP per capita × 100. "
            "Blue = above the national average, red = below. "
            "Drag the year slider under the map or press Play."
        ),
        "legend_title": "Index, Türkiye = 100 (log scale)",
        "slider_prefix": "Year: ",
        "play": "▶ Play",
        "pause": "❚❚ Pause",
        "hover_index": "Index (Türkiye = 100)",
        "hover_gdp": "GDP per capita",
        "hover_tl": "%{customdata[2]:,.0f} TL",
        "hover_usd": "$%{customdata[3]:,.0f}",
        "plotly_separators": ".,",        # decimal '.' then thousands ','
        "tables_heading": "Highest and lowest provinces",
        "table_year_label": "Year for the tables below (separate from the map slider)",
        "top5": "Highest 5 in {year}",
        "bottom5": "Lowest 5 in {year}",
        "col_province": "Province",
        "col_index": "Index (TR = 100)",
        "col_tl": "GDP per capita (TL)",
        "col_usd": "GDP per capita (USD)",
        "footer": (
            "Data: TÜİK, Kişi Başına GSYH (2009 bazlı), current prices. "
            "Boundaries: Natural Earth (public domain)."
        ),
    },
}


def t(lang: str, key: str, **values) -> str:
    """Return the text for `key` in `lang`, filling in {placeholders} if given."""
    text = TEXTS[lang][key]
    return text.format(**values) if values else text


def format_number(value: float, lang: str, decimals: int = 0) -> str:
    """1142649 -> '1.142.649' (tr) / '1,142,649' (en); 159.88 -> '159,9' / '159.9'."""
    english = f"{value:,.{decimals}f}"           # Python always formats the English way
    if lang == "tr":
        # swap the two separators: ',' <-> '.'
        return english.translate(str.maketrans(",.", ".,"))
    return english


if __name__ == "__main__":
    missing = set(TEXTS["tr"]) ^ set(TEXTS["en"])
    assert not missing, f"Keys missing in one language: {missing}"
    assert format_number(1142649, "tr") == "1.142.649"
    assert format_number(1142649, "en") == "1,142,649"
    assert format_number(159.88, "tr", 1) == "159,9"
    assert format_number(159.88, "en", 1) == "159.9"
    print("i18n OK:", len(TEXTS["tr"]), "keys in each language")
