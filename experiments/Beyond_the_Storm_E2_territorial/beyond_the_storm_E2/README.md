# Beyond the Storm - E2a: Territorial capacity overlay

Executed 2026-12-14. This is a preliminary spatial inventory, not meteorological clustering or outage estimation. The initial 59 municipalities listed in paragraph 2 of RCM 15-B/2026 (30 January 2026) are used as a transparent, dated administrative footprint. Subsequent extensions and the storm's actual meteorological footprint are not included. Other municipalities are not presumed unaffected.

## Reproduction
Place the two original files `dgeg-epc-2000-2025.xlsx` and `CAOP_Continente_2025-gpkg.zip` in an input folder. Run:

```
python -m pip install pandas numpy geopandas openpyxl matplotlib
python analyze_capacity.py --inputs /path/to/inputs --output ./results
```

The DGEG workbook is dated 30 November 2026, latest capacity year 2025, unit MW. Total capacities are aggregated over the 278 mainland municipalities; subordinate rows (decentralized PV, renewable thermal) are excluded to avoid double counting. Thermal includes renewable and nonrenewable sources; not equivalent to natural gas. The unmatched mainland PV capacity (1.30386 MW) is kept separate and shares are based on geographically allocated capacity, with bounds including unallocated capacity in the CSV. Missing technology rows are treated as no recorded capacity, rather than imputed positive values. Name normalization and the explicit Lagoa (Algarve) alias produce a one-to-one match, verified by assertions. Geometries are simplified only for visual rendering; capacity is allocated at municipal level, not by individual plant coordinates.

## Outputs
- `municipal_capacity_2025.csv`: municipal DTMN, district, NUTS, MW per source, initial calamity indicator.
- `capacity_summary.csv`: totals, capacity shares, and uncertainty due to unallocated PV.
- `capacity_map.png` / `.svg`: map panels.
- `capacity_shares.png` / `.svg`: comparative chart.
- `audit.json`: hashes and source URLs.

## Follow-up data dependency
The user's library guide `Guia_V3_Regioes_EDA_DML_PT.pdf` (14 Nov 2026) documents a municipal E-REDES snapshot including monthly consumption Nov 2020-Jul 2026, 278 mainland municipalities, 522841 audited records across datasets, 19182 municipality-month panel observations, and 50 weather locations with historical coverage through Sep 2025. Actual ZIP and raw data have not been recovered in this run. The two sampled hourly sources in that kit are not representative. Pedro's 9 Dec 2026 proposal documents hourly postal-code load (Nov 2022-Sep 2023) and weather in 19 cities; his 29 Nov institutional email mentions automated archiving since November. Actual archive contents and 2026 coverage are unverified. These materials are references for the pipeline, not evidence that sector-specific storm-window data already exist. Obtain raw files, audit schema, source provenance and sector definitions before merging. Existing research stays distinct; no causal claims or reuse of unpublished results without appropriate validation and attribution.
