# Beyond the Storm — E1: Historical energy characterization

**Project:** Extreme weather and power system resilience: a spatiotemporal assessment of renewable energy complementarity and recovery in Portugal. Target: Applied Energy. Research snapshot: 14 December 2026. Scope: mainland Portugal. Exploratory results only.

## Reproduction

Run `python analyze.py` in this directory (requires Python 3, pandas, numpy and matplotlib). The script reads the manually transcribed published data, checks uniqueness and arithmetic closure, writes derived CSVs, and regenerates four figures in PNG and SVG. The script does not download the data. The full REN API and geospatial inputs were inaccessible in this execution environment. This snapshot must be retained even if the official data are subsequently revised.

## Data and definitions

`data/ren_monthly.csv` contains 18 **month-level** observations: January-March 2023-2026; April and November 2025-2026; December 2024-2025. All energy fields are in GWh. `period` is the observation month; `source_date` is the monthly REN page date used for transcription. Earlier years come from the comparison columns of the 2024 and 2026 pages. No rows were interpolated. The November 2026 current page was used; other retrieved copies displayed small revisions (e.g. total generation 4042 vs 4043 GWh). The stored snapshot uses 4043 GWh consistently with the retrieved full table. Monthly rounded totals need not match independently rounded cumulative totals.

- `total_generation` includes storage discharge.
- `renewable` includes natural-inflow hydro, wind, solar and biomass; zero wave generation is not a separate column.
- `nonrenewable` includes gas and other thermal generation; gas is a subset, not an additional generation category.
- `storage_discharge` includes production from pumped storage and battery injection. `storage_charge` is electricity used by pumping and battery charging. Neither is equivalent to change in stored water energy.
- `net_import` is the published signed saldo importador. Positive = net imports; negative = net exports. Do not silently substitute rounded gross commercial exchanges or physical transmission flows for this field.
- `consumption` uses the REN national energy balance definition, not the sum of billed customer consumption. Losses reported in the separate transmission-network balance must not be added again without reconciling system boundaries.
- `balance_residual = total_generation + net_import - storage_charge - consumption`. The exact accounting decomposition is `delta(net_import) = delta(consumption) - delta(total_generation) + delta(storage_charge) + delta(balance_residual)`.
- `net_import_share_pct = 100 * net_import / consumption` is signed net exchange normalized by consumption, not a measure of energy adequacy or gross import dependence. Gross renewable generation / consumption is not the fraction of consumption supplied by renewables: pumping, exports and dispatch matter.

## Preliminary observations

- All 18 balance, generation hierarchy and renewable hierarchy residuals have absolute value <= 1 GWh. This is a consistency check, not independent validation; published consumption may be derived from the same balance.
- Q1 gas generation in 2026 was 2373 GWh versus 1668 GWh in 2025 (+42.3%), but below 2552 GWh in 2023. Q1 net imports decreased from 1070 to 493 GWh (-53.9%) between 2025 and 2026.
- Net import changed from -250 GWh in February 2026 to +1070 GWh in April. Relative to April 2025, the +988 GWh net import change comprises +85 GWh consumption, +829 GWh lower total generation, +75 GWh charging and -1 GWh reporting residual.
- Monthly observations are descriptive; they cannot identify the effect of a storm, operating restrictions, or protective action. The 2024 February has an extra day. For intensity comparisons, use daily averages and capacity normalization as appropriate. Do not treat 18 observations as sufficient for a predictive benchmark or inferential tests.

## Planned next stage: territorial exposure

DGEG publishes historical installed capacity by municipality through 2025. Use end-2025 capacity as a pre-Kristin exposure baseline and seek event-date additions/retirements for Charles. Match official administrative codes to CAOP 2025 polygons; reconcile geographical and technology scopes. Build meteorology-only clusters first (wind/gust, precipitation and solar radiation anomalies), without using impacts or recovery as clustering features in tests of their association with exposure. Compare several standardized feature sets, numbers of clusters, spatial autocorrelation, and stability across resampling. Overlay capacity and independently observed outages/impacts. Missing outage data are unknown, not zero. Exposure is not actual capacity failure or generation loss.

For source s and cluster k, exposure = sum of source-s installed MW in k / total source-s installed MW in the same geographical and temporal scope. Report numerator, denominator, unallocated capacity, and sensitivity to cluster definition. No cluster or exposure estimate has been computed in this snapshot: the original capacity and geographic files could not be retrieved.

## Evidence and sources

See `data/source_registry.csv`. REN pages may be updated. IPMA's final January 2026 release (4 February 2026) reports 233.4 mm and 105.0 mm as the 1991-2020 normal; this supersedes the earlier approximate 235 mm in the research note for the purposes of this snapshot. IPMA's November release reports 211.6 mm (186% of the climatological normal). The event comparison concerns mainland Portugal; exclude Madeira and Azores unless separately analysed.

## Open tasks

Acquire the complete hourly or 15-minute REN/ENTSO-E generation/load/exchange and forecast series, weather observations/reanalysis, installed capacity histories, reservoir and spill data, grid outage and restoration records, market prices, and regional consumption by activity where available. Separate forecast-based operational evaluation from retrospective weather-conditioned diagnosis. Predefine event/antecedent/recovery windows and comparison periods. Use blocked/rolling validation, uncertainty intervals, and sensitivity analysis. No statistical causal claim, overload diagnosis, turbine failure claim, original-method claim, or readiness for journal submission has been established.
