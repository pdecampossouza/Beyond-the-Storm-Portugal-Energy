# Supplementary Data 1

**Renewable generation and power system resilience during storms Kristin, Bruna and Charles in Portugal**

The files cover municipal consumption, daily generation estimates, hourly generation changes and evidence on electricity service. The three Python scripts check the supplied results at full precision up to numerical tolerances. The figures and tables in the article use rounded values.

## Municipal electricity consumption in mainland Portugal

Monthly billed active energy by municipality and voltage category, November 2020 through July 2026. The observations support the municipal consumption analysis of Storm Kristin. They do not cover the November storms. The data contain no individual customer records.

## Source and reuse

E-REDES – Distribuição de Eletricidade, E-REDES Open Data Portal, [Monthly consumption by municipality](https://e-redes.opendatasoft.com/explore/dataset/3-consumos-faturados-por-municipio-ultimos-10-anos/information/), accessed 14 November 2026. The source and derived municipal energy table are available under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). Please retain the attribution, link to the licence and indicate further changes.

The geographical grouping comes from paragraph 2 of the [Portuguese Council of Ministers Resolution 15-B/2026 of 30 January](https://diariodarepublica.pt/dr/detalhe/resolucao-conselho-ministros/15-b-2026-1031784677). We applied the original list of 59 municipalities across all dates. A value of zero does not establish an absence of storm effects.

We excluded 1,730 district-only records from 310,745 observations, retained signed corrections, summed parish observations by month, municipality and voltage, harmonised identifiers and translated column labels. Of 38,364 possible cells, 38,225 have observations. No missing entry was set to zero. The balanced analysis retains 38,157 observations across 278 low-voltage and 275 higher-voltage municipalities. Individual group membership remains fixed.

## Data dictionary

| Column in municipal_electricity.csv | Interpretation |
| --- | --- |
| month | Calendar month in YYYY-MM format |
| municipality_id | Four-digit administrative identifier. Read as text to preserve leading zeroes. |
| municipality | Municipality name |
| district_id | First two digits of the administrative identifier |
| designated | 1 for an originally designated municipality, 0 otherwise |
| voltage | LV for low voltage, MV_HV_EHV for the combined medium, high and extra-high voltages |
| energy_kwh | Signed monthly sum of billed active electricity in kWh |

## Calculations

The analysis uses Python, pandas and NumPy. Run `python municipal_analysis.py` from this directory to recompute the results and compare with the four included CSV tables. To write results to a new directory, run `python municipal_analysis.py --output computed`.

- **monthly_contrasts.csv** contains the 57 year-on-year comparisons per voltage group. Each rate compares mean daily energy in one month with the same month of the previous year. The gap is the declared-area rate minus the rate elsewhere. The historical adjustment subtracts the median gap for that calendar month before 2026. Earlier rows use the same fixed historical reference for descriptive comparisons.
- **district_omissions.csv** recalculates both growth rates after excluding one district at a time in February 2026.
- **four_omissions.csv** excludes the four designated municipalities with the largest declines in daily mean kWh at higher voltages. The four identifiers are stored as a space-separated field.
- **municipal_growth_2026.csv** gives each municipality's growth and deviation from its own historical same-month median. These values underlie the maps.

The suffix pct denotes per cent. The suffix pp denotes percentage points. The median contrast is the difference of the two groups' medians. Monthly billing cannot identify individual outage duration or unserved energy.

## Daily generation and model interpretation

The generation files contain study estimates derived from the [Fraunhofer ISE Energy-Charts public generation series](https://api.energy-charts.info/), [ERA5 weather data via Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api), [REN](https://datahub.ren.pt/) monthly capacities and [DGEG](https://www.dgeg.gov.pt/) municipal capacity weights. The article identifies the data series, aggregation, dates and model definitions. Inputs were integrated, weighted geographically, normalised by capacity and used for statistical estimation. The attribution to E-REDES above applies to the municipal energy data. Each provider retains the terms applicable to its own data.

Run `python generation/generation_analysis.py` from the directory containing this file. This recalculates the comparisons from the daily fitted values and errors. It requires pandas and NumPy. Add `--output generation_results` to write the five tables to a new folder. The script starts from model outputs and does not train the underlying models.

| File in generation | Fields and interpretation |
| --- | --- |
| daily_estimates.csv | The key is date, technology and model. The nine rows per technology per date correspond to the calendar reference and eight weather models. prediction_h is the predicted equivalent full-load hours. residual_h is observed minus predicted hours. The 5,940 rows cover 241 historical evaluation dates and 89 dates in 2026. The two dates with provisional capacity used for plotting are excluded. |
| group_contributions.csv | The key also includes background. The background is the same month or the two-month season, and background_n is its size in days. base_gwh is the mean model prediction over that background at the capacity of the date being explained. resource_gwh, secondary_gwh and calendar_gwh are additive contributions. pred_gwh equals the base plus these terms. residual_gwh is observed minus fitted energy. There are 712 decompositions. |
| tables/scores.csv | Period, count and errors in hours per day. Bias is predicted minus observed, opposite to the residual. |
| tables/events.csv | Six-day generation by technology, model and first date of the period. Reference change equals estimated minus calendar energy. The residual percentage divides by the model estimate. A row for Monthly mean uses the calendar reference as its estimate. |
| tables/historical_ranks.csv | Counts of overlapping six-day windows and of historical sums at or below the event sum. The historical minimum is scaled to the event capacity. |
| tables/recent_bias.csv | Six-day residual corrected for the mean daily error over the stated number of preceding days. |
| tables/historical_ranges.csv | The 2.5th and 97.5th percentiles of block-resampled six-day historical error sums in GWh. These ranges describe reference errors. They cannot establish a causal effect. |

For wind, the first two predictor groups are mean wind speed and the pair of gust and spatial wind dispersion. For PV, they are radiation and air temperature. The calendar group always contains the sine and cosine of day of year. The 2024 and 2025 validation predictions use only earlier years for training. The 2026 predictions use 2023–2025. All sets use January–February and November–December observations only.

## Hourly balancing and national consumption

Run `python system/system_analysis.py` to verify the two tables under system/tables. Add `--output system_results` to write new copies. Inputs are analytical changes and deviations derived from balances published by [REN](https://datahub.ren.pt/). For the underlying national series, obtain the source data directly from the provider.

| File in system | Fields and interpretation |
| --- | --- |
| hourly_changes.csv | Each focal date has 24 UTC hours and three same-hour references. The date, hour and reference identify each row. wind_pv_reduction_gwh, hydro_increase_gwh and domestic_increase_gwh are nonnegative changes. The domestic response combines signed hydro, gas and other generation changes before taking the positive part. balance_increase_gwh includes exchanges, charging and consumption. abs_imbalance_change_gwh is the absolute change in hourly closure error. The last two columns are populated only for the preceding-day reference. |
| tables/overlap.csv | For each date, reference, response and block size, total_reduction_gwh is the sum of positive hourly reductions. matched_gwh is the sum of within-block minima, coverage_pct its percentage of the total reduction. Only the one-hour measure preserves simultaneity within the available resolution. |
| national_deviations.csv | Each episode includes days 0–21. A dev_ field is the percentage deviation from a weekday reference. A shortfall_ field is the positive part of reference minus observed consumption in GWh. The two_weeks, first_week and last_week fields refer to the 14-day reference interval or to one of its two weeks. |
| tables/runs.csv | For the tolerance and required run length, start_day and confirmation_day describe the first complete run. Empty fields denote no such run during follow-up. days_in_band and total_shortfall_gwh cover the full 22 days. The latter is not a measure of unserved energy. |

## Service reports

The file service_reports.csv indexes 18 dated records for Figure 5 and Supplementary Section S5. Each row gives the storm, reporting date and time when known, geographical scope, qualification and URL. Times refer to mainland Portugal. Two rows can refer to the same notice when it describes both a regional and a wider total. Reported counts may overlap. The notices do not identify individual customers or their interruption durations.

## File conventions

All CSV files use UTF-8, a header, commas as delimiters and decimal points. Empty cells mean unavailable or inapplicable. Run each script from an extracted copy of the directory. All three scripts work offline. To check file integrity, compare the SHA-256 values with SHA256SUMS.txt.

