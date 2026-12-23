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
            "Veri: TÜİK Bölgesel Hesaplar (2009 bazlı): kişi başına GSYH ve toplam GSYH (cari fiyatlar ve zincirlenmiş hacim). "
            "Sınırlar: Natural Earth (kamu malı)."
        ),
        # navigation
        "nav_map": "Harita",
        "nav_convergence": "Yakınsama",
        # convergence page
        "conv_title": "İller arası yakınsama",
        "conv_intro": (
            "İllerin kişi başına GSYH'si, Türkiye ortalamasına göre (Türkiye = 100) "
            "zaman içinde birbirine yaklaşıyor mu? İki klasik ölçüyle, hem nominal (cari fiyatlar) "
            "hem reel (zincirlenmiş hacim) seriyle bakıyoruz."
        ),
        "sigma_heading": "Sigma yakınsaması: iller arasındaki fark daralıyor mu?",
        "sigma_explain": (
            "Her yıl 81 il arasındaki dağılım: endeksin logaritmasının standart sapması ve "
            "değişim katsayısı (standart sapma ÷ ortalama). Çizgi düşüyorsa iller birbirine "
            "yaklaşıyor, yükseliyorsa birbirinden uzaklaşıyor."
        ),
        "sigma_summary": (
            "Log endeksin standart sapması {start} yılında {sd_start}, {end} yılında {sd_end} "
            "({change}). Değişim katsayısı {cv_start} → {cv_end}."
        ),
        "sigma_sd_log": "Log endeksin standart sapması",
        "sigma_cv": "Değişim katsayısı",
        "sigma_axis": "Dağılım",
        "axis_year": "Yıl",
        "beta_heading": "Beta yakınsaması: geride başlayan iller daha hızlı mı büyüdü?",
        "beta_explain": (
            "Her nokta bir il. Yatay eksen: başlangıç yılındaki endeks (logaritmik ölçek). "
            "Dikey eksen: endeksin yıllık ortalama büyümesi. Doğrunun eğimi (β) negatifse, "
            "düşük başlayan iller Türkiye ortalamasına göre daha hızlı büyümüş demektir."
        ),
        "beta_period_label": "Grafikteki dönem",
        "beta_x": "Nominal endeks, {year} (Türkiye = 100, logaritmik ölçek)",
        "beta_x_real": "Reel endeks, {year} (Türkiye = 100, logaritmik ölçek)",
        "beta_y": "Endeksin yıllık ortalama büyümesi (%, log)",
        "beta_fit": "Regresyon doğrusu",
        "beta_provinces": "İller",
        "beta_hover_start": "{year} endeksi",
        "beta_hover_end": "{year} endeksi",
        "beta_hover_growth": "Yıllık büyüme",
        "beta_table_heading": "Sonuçlar",
        "col_period": "Dönem",
        "col_beta": "β",
        "col_ci": "%95 güven aralığı",
        "col_p": "p değeri",
        "col_r2": "R²",
        "col_lambda": "Yakınsama hızı λ (yıllık)",
        "col_n": "İl sayısı",
        "beta_table_note": (
            "β: endeksin yıllık ortalama log büyümesinin, başlangıç endeksinin logaritmasına "
            "göre eğimi (EKK, değişen varyansa dirençli HC3 standart hataları). "
            "λ = −ln(1 + β·T) / T: illerin ortak patikaya olan farkının her yıl kapanan payı."
        ),
        "notes_heading": "Okurken dikkat",
        "notes": (
            "- **Nüfusa göre ağırlıklandırılmamıştır:** her il, nüfusundan bağımsız olarak aynı ağırlıkta sayılır.\n"
            "- **Türkiye'ye göre:** nominal seri cari fiyatlarla, reel seri zincirlenmiş hacimle "
            "(2009 fiyatları); ikisinde de her il o yılın Türkiye değerine bölünür, böylece ülke geneli "
            "enflasyon ve büyüme ortadan kalkar.\n"
            "- **Neden değil, örüntü:** bu ölçüler iller arası farkların nasıl değiştiğini gösterir, "
            "neden değiştiğini açıklamaz."
        ),
        # price-effect section
        "price_heading": "Fiyat etkisi mi?",
        "price_preliminary": (
            "**Ön inceleme.** Bu basit bir karşılaştırmadır, kesin bir sonuç değildir: dönem kısa "
            "ve nedensellik iddiası yok."
        ),
        "price_intro": (
            "Son yıllardaki yakınsama gerçek bir yakınlaşma mı, yoksa fiyat hareketlerinin bir "
            "yansıması mı? En doğrudan test, göreli fiyatları tamamen dışarıda bırakan reel seride "
            "ne kaldığına bakmaktır."
        ),
        "price_real_weaker": (
            "{period} için nominal β = {nom}, reel β = {real} (p = {p_real}). Nominal yakınsamanın "
            "yaklaşık {kept} kadarı hacimde de görülüyor; yaklaşık {price} kadarı göreli fiyatlardan "
            "geliyor. Yani bir fiyat etkisi var, ama yakınsama yalnızca fiyatlardan ibaret değil."
        ),
        "price_real_none": (
            "{period} için nominal β = {nom}, reel β = {real} (p = {p_real}): reel seride anlamlı "
            "yakınsama kalmıyor, yani nominal yakınsama büyük ölçüde göreli fiyatlardan geliyor."
        ),
        "price_real_stronger": (
            "{period} için nominal β = {nom}, reel β = {real}: reel yakınsama en az nominal kadar "
            "güçlü, göreli fiyatlar yakınsamayı büyütmemiş."
        ),
        "price_limits": (
            "Sınırlar: reel seri TÜİK'in bölgesel fiyat ve hacim tahminlerine dayanıyor; dönem "
            "yalnızca üç yıl ve 2023 depremini içeriyor."
        ),
        # nominal / real switch
        "series_label": "Seri",
        "series_nominal": "Nominal (cari fiyatlar)",
        "series_real": "Reel (zincirlenmiş hacim, 2009 fiyatları)",
        "series_note": "Seçim, aşağıdaki sigma ve beta bölümlerini değiştirir. Harita nominal seriyi gösterir.",
        # nominal vs real section
        "nr_heading": "Nominal ve reel: neden farklı?",
        "nr_explain": (
            "Nominal endeks iki nedenle değişir: ilin üretim hacmi Türkiye'ye göre değişir, ya da "
            "ilin fiyatları (GSYH deflatörü) Türkiye'ye göre değişir. Reel endeks yalnızca birincisini "
            "gösterir; aradaki fark göreli fiyat etkisidir. 2009 referans yılı olduğu için iki endeks "
            "o yıl birbirine eşittir."
        ),
        "nr_sigma": (
            "Log endeksin standart sapması, {start}–{end}: nominal {nom_start} → {nom_end} "
            "({nom_change}), reel {real_start} → {real_end} ({real_change})."
        ),
        "col_beta_nominal": "β (nominal)",
        "col_p_nominal": "p (nominal)",
        "col_beta_real": "β (reel)",
        "col_p_real": "p (reel)",
        "col_lambda_nominal": "λ (nominal)",
        "col_lambda_real": "λ (reel)",
        "nr_reading_hidden": (
            "**{period}:** nominal seride yakınsama yok (β = {nom}, p = {p_nom}), reel seride var "
            "(β = {real}, p = {p_real}). Göreli fiyatlar bu dönemde düşük gelirli illerin aleyhine "
            "değişmiş ve hacimdeki yakınlaşmayı nominal rakamlarda gizlemiş."
        ),
        "nr_reading_weaker": (
            "**{period}:** yakınsama reel seride de var ama daha zayıf (β {nom} → {real}); nominal "
            "eğimin yaklaşık {kept} kadarı hacimde de görülüyor, kalanı göreli fiyatlardan geliyor."
        ),
        "nr_reading_stronger": (
            "**{period}:** reel yakınsama nominal kadar ya da daha güçlü (β {nom} → {real}); göreli "
            "fiyatlar yakınsamayı büyütmemiş."
        ),
        "nr_reading_price_only": (
            "**{period}:** nominal seride yakınsama var (β = {nom}), reel seride yok (β = {real}, "
            "p = {p_real}); nominal yakınsama büyük ölçüde göreli fiyatlardan geliyor."
        ),
        "nr_reading_none": "**{period}:** iki seride de anlamlı yakınsama yok.",
        "nr_caveats": (
            "- **Zincirlenmiş hacim toplanabilir değildir:** 81 ilin reel GSYH'lerinin toplamı "
            "Türkiye rakamını tam tutmaz (fark en fazla {chain_gap}). Reel endeks her ili, "
            "Türkiye'nin kendi zincirlenmiş rakamına böler.\n"
            "- **Nüfus türetilmiştir:** TÜİK'in kendi rakamlarından hesaplanır (toplam GSYH ÷ kişi "
            "başına GSYH); resmî bir nüfus serisi değildir. 81 ilin toplamı her yıl Türkiye rakamını "
            "tutuyor (en büyük fark {pop_gap}).\n"
            "- **Reel seri tahmine dayanır:** illerin fiyat ve hacim ayrıştırması TÜİK'in bölgesel "
            "tahminleridir; özellikle tek bir büyük sanayi kuruluşuna bağlı illerde (ör. rafineri) "
            "nominal ve reel seri çok farklılaşabilir."
        ),
        # population and migration
        "mig_heading": "Nüfus ve göç: kişi başına yakınsamanın ne kadarı nüfustan?",
        "mig_explain": (
            "Kişi başına endeks = ilin GSYH payı ÷ nüfus payı. Bu yüzden aynı başlangıç düzeyine "
            "göre β(kişi başına) = β(GSYH payı) − β(nüfus payı). β(nüfus payı) pozitifse, zengin "
            "iller nüfus payı kazanmıştır; bu, tek başına kişi başına gelirleri yakınlaştırır. "
            "Nüfus payı hem göçle hem de doğum oranı farklarıyla değişir; düşük gelirli illerde "
            "doğum oranı genelde daha yüksek olduğundan, pozitif β zengin illere doğru göçe işaret "
            "eder, ama bu veri ikisini ayıramaz. Tablo reel seri içindir."
        ),
        "col_beta_pop": "β (nüfus payı)",
        "col_beta_pc": "β (kişi başına)",
        "col_beta_gdp": "β (GSYH payı)",
        "col_migration": "Nüfustan gelen pay",
        "mig_reading": (
            "**{period}:** zengin illerin nüfus payı artmış (β = {beta_pop}, p = {p}). Reel kişi "
            "başına yakınsamanın yaklaşık {part} kadarı bu nüfus kaymasından geliyor; yani "
            "yakınsamanın önemli bir kısmı, düşük gelirli illerin üretiminin daha hızlı artmasından "
            "değil, nüfusun göreli olarak zengin illerde daha hızlı artmasından kaynaklanıyor."
        ),
        "mig_reading_none": (
            "**{period}:** nüfus payının değişimi ile başlangıç düzeyi arasında anlamlı bir ilişki yok."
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
            "Data: TÜİK Bölgesel Hesaplar (2009 bazlı): GDP per capita and total GDP (current prices and chained volume). "
            "Boundaries: Natural Earth (public domain)."
        ),
        "nav_map": "Map",
        "nav_convergence": "Convergence",
        "conv_title": "Convergence across provinces",
        "conv_intro": (
            "Are provinces' GDP per capita levels, relative to the national average "
            "(Türkiye = 100), getting closer over time? Two classic measures, for both the nominal "
            "(current prices) and the real (chained volume) series."
        ),
        "sigma_heading": "Sigma convergence: is the gap between provinces shrinking?",
        "sigma_explain": (
            "The spread across the 81 provinces in each year: the standard deviation of the "
            "log index and the coefficient of variation (standard deviation ÷ mean). A falling "
            "line means provinces are getting closer; a rising line means they are drifting apart."
        ),
        "sigma_summary": (
            "Standard deviation of the log index: {sd_start} in {start}, {sd_end} in {end} "
            "({change}). Coefficient of variation: {cv_start} → {cv_end}."
        ),
        "sigma_sd_log": "Std. dev. of log index",
        "sigma_cv": "Coefficient of variation",
        "sigma_axis": "Dispersion",
        "axis_year": "Year",
        "beta_heading": "Beta convergence: did provinces that started behind grow faster?",
        "beta_explain": (
            "Each dot is a province. Horizontal axis: the index in the first year (log scale). "
            "Vertical axis: average annual growth of the index. A negative slope (β) means "
            "provinces that started lower grew faster relative to the national average."
        ),
        "beta_period_label": "Period shown in the chart",
        "beta_x": "Nominal index in {year} (Türkiye = 100, log scale)",
        "beta_x_real": "Real index in {year} (Türkiye = 100, log scale)",
        "beta_y": "Average annual growth of the index (%, log)",
        "beta_fit": "Fitted line",
        "beta_provinces": "Provinces",
        "beta_hover_start": "Index {year}",
        "beta_hover_end": "Index {year}",
        "beta_hover_growth": "Annual growth",
        "beta_table_heading": "Results",
        "col_period": "Period",
        "col_beta": "β",
        "col_ci": "95% CI",
        "col_p": "p-value",
        "col_r2": "R²",
        "col_lambda": "Convergence speed λ (per year)",
        "col_n": "Provinces",
        "beta_table_note": (
            "β: slope of the average annual log growth of the index on the log of the starting "
            "index (OLS, heteroskedasticity-robust HC3 standard errors). "
            "λ = −ln(1 + β·T) / T: share of the gap to the common path closed each year."
        ),
        "notes_heading": "Reading notes",
        "notes": (
            "- **Not weighted by population:** every province counts the same, whatever its size.\n"
            "- **Relative to Türkiye:** the nominal series is in current prices, the real series in "
            "chained volume (2009 prices); in both, each province is divided by the national value "
            "of the same year, which removes national inflation and growth.\n"
            "- **Patterns, not causes:** these measures show how gaps between provinces changed, "
            "not why they changed."
        ),
        "price_heading": "Is it a price effect?",
        "price_preliminary": (
            "**Preliminary check.** This is a simple comparison, not a conclusion: the period is "
            "short, and there is no causal claim."
        ),
        "price_intro": (
            "Is the recent convergence a real catch-up, or a reflection of price movements? The most "
            "direct test is to look at what is left in the real series, which removes relative "
            "prices entirely."
        ),
        "price_real_weaker": (
            "For {period}, nominal β = {nom}, real β = {real} (p = {p_real}). About {kept} of the "
            "nominal convergence also shows up in volume; about {price} comes from relative prices. "
            "So there is a price effect, but the convergence is not only a price effect."
        ),
        "price_real_none": (
            "For {period}, nominal β = {nom}, real β = {real} (p = {p_real}): no significant "
            "convergence is left in the real series, so the nominal convergence comes largely from "
            "relative prices."
        ),
        "price_real_stronger": (
            "For {period}, nominal β = {nom}, real β = {real}: real convergence is at least as strong "
            "as nominal, so relative prices did not inflate it."
        ),
        "price_limits": (
            "Limits: the real series rests on TÜİK's regional estimates of prices and volume; the "
            "period is only three years and includes the 2023 earthquake."
        ),
        "series_label": "Series",
        "series_nominal": "Nominal (current prices)",
        "series_real": "Real (chained volume, 2009 prices)",
        "series_note": "The choice changes the sigma and beta sections below. The map shows the nominal series.",
        "nr_heading": "Nominal vs real: why do they differ?",
        "nr_explain": (
            "The nominal index changes for two reasons: the province's output volume changes "
            "relative to Türkiye, or its prices (GDP deflator) change relative to Türkiye. The real "
            "index shows only the first; the difference is the relative price effect. Because 2009 "
            "is the reference year, the two indices are equal in that year."
        ),
        "nr_sigma": (
            "Standard deviation of the log index, {start}–{end}: nominal {nom_start} → {nom_end} "
            "({nom_change}), real {real_start} → {real_end} ({real_change})."
        ),
        "col_beta_nominal": "β (nominal)",
        "col_p_nominal": "p (nominal)",
        "col_beta_real": "β (real)",
        "col_p_real": "p (real)",
        "col_lambda_nominal": "λ (nominal)",
        "col_lambda_real": "λ (real)",
        "nr_reading_hidden": (
            "**{period}:** no convergence in the nominal series (β = {nom}, p = {p_nom}), but there "
            "is in the real series (β = {real}, p = {p_real}). Relative prices moved against the "
            "poorer provinces in this period and hid the catch-up in volume in the nominal figures."
        ),
        "nr_reading_weaker": (
            "**{period}:** convergence is also there in the real series, but weaker (β {nom} → "
            "{real}); about {kept} of the nominal slope also shows up in volume, the rest comes "
            "from relative prices."
        ),
        "nr_reading_stronger": (
            "**{period}:** real convergence is as strong as nominal or stronger (β {nom} → {real}); "
            "relative prices did not inflate the convergence."
        ),
        "nr_reading_price_only": (
            "**{period}:** convergence in the nominal series (β = {nom}) but not in the real series "
            "(β = {real}, p = {p_real}); the nominal convergence comes largely from relative prices."
        ),
        "nr_reading_none": "**{period}:** no significant convergence in either series.",
        "nr_caveats": (
            "- **Chained volumes are not additive:** the 81 provinces' real GDP does not add up "
            "exactly to the Türkiye figure (gap up to {chain_gap}). The real index divides each "
            "province by Türkiye's own chained figure.\n"
            "- **Population is derived:** it is computed from TÜİK's own figures (total GDP ÷ GDP "
            "per capita), not taken from an official population series. The 81 provinces add up to "
            "the Türkiye figure every year (largest gap {pop_gap}).\n"
            "- **The real series rests on estimates:** the split of each province's GDP into prices "
            "and volume is TÜİK's regional estimate; in provinces dominated by one large plant "
            "(e.g. a refinery) nominal and real can differ a lot."
        ),
        "mig_heading": "Population and migration: how much of per-capita convergence is population?",
        "mig_explain": (
            "The per-capita index = the province's GDP share ÷ its population share. So, for the same "
            "starting level, β(per capita) = β(GDP share) − β(population share). A positive "
            "β(population share) means richer provinces gained population share, which on its own "
            "brings per-capita incomes closer. Population share changes through both migration and "
            "differences in birth rates; since poorer provinces tend to have higher birth rates, a "
            "positive β points to migration toward richer provinces, but this data cannot separate "
            "the two. The table uses the real series."
        ),
        "col_beta_pop": "β (population share)",
        "col_beta_pc": "β (per capita)",
        "col_beta_gdp": "β (GDP share)",
        "col_migration": "Part from population",
        "mig_reading": (
            "**{period}:** richer provinces gained population share (β = {beta_pop}, p = {p}). About "
            "{part} of the real per-capita convergence comes from this shift in population; much of "
            "the convergence comes not from poorer provinces' output growing faster, but from "
            "population growing faster in richer provinces."
        ),
        "mig_reading_none": (
            "**{period}:** no significant link between population-share growth and the starting level."
        ),
    },
}


def t(lang: str, key: str, **values) -> str:
    """Return the text for `key` in `lang`, filling in {placeholders} if given."""
    text = TEXTS[lang][key]
    if not values:
        return text
    # format_p_value gives "< 0.001" for tiny p-values; "p = < 0.001" would read oddly
    return text.format(**values).replace("p = <", "p <")


def format_number(value: float, lang: str, decimals: int = 0) -> str:
    """1142649 -> '1.142.649' (tr) / '1,142,649' (en); 159.88 -> '159,9' / '159.9'."""
    english = f"{value:,.{decimals}f}"           # Python always formats the English way
    if lang == "tr":
        # swap the two separators: ',' <-> '.'
        return english.translate(str.maketrans(",.", ".,"))
    return english


def format_percent(value: float, lang: str, decimals: int = 1) -> str:
    """0.0192 -> '%1,9' (tr: sign first, as written in Turkish) / '1.9%' (en)."""
    number = format_number(abs(value) * 100, lang, decimals)
    sign = "-" if value < 0 else ""
    return f"{sign}%{number}" if lang == "tr" else f"{sign}{number}%"


def format_interval(low: float, high: float, lang: str, decimals: int = 4) -> str:
    """Confidence interval; Turkish uses ';' because ',' is its decimal mark."""
    sep = "; " if lang == "tr" else ", "
    return f"[{format_number(low, lang, decimals)}{sep}{format_number(high, lang, decimals)}]"


def format_p_value(p: float, lang: str) -> str:
    return f"< {format_number(0.001, lang, 3)}" if p < 0.001 else format_number(p, lang, 3)


if __name__ == "__main__":
    missing = set(TEXTS["tr"]) ^ set(TEXTS["en"])
    assert not missing, f"Keys missing in one language: {missing}"
    assert format_number(1142649, "tr") == "1.142.649"
    assert format_number(1142649, "en") == "1,142,649"
    assert format_number(159.88, "tr", 1) == "159,9"
    assert format_number(159.88, "en", 1) == "159.9"
    assert format_percent(0.0192, "tr", 2) == "%1,92" and format_percent(-0.274, "en") == "-27.4%"
    assert format_interval(-0.0192, -0.0123, "tr") == "[-0,0192; -0,0123]"
    assert format_p_value(0.00001, "en") == "< 0.001"
    print("i18n OK:", len(TEXTS["tr"]), "keys in each language")
