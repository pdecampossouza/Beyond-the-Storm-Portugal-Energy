# Methods traceability and figure inventory

| Manuscript location | Archived source (relative within original ZIP) | Method checked |
|---|---|---|
| 4.1 and Table 2 | E1–E8 READMEs and run scripts | Distinct time windows, spatial coverage, experimental chronology. |
| 4.2 | E1 `beyond_the_storm_E1/analyze.py`; E2 `beyond_the_storm_E2/analyze_capacity.py`; E5 `beyond_the_storm_E5/analyze.py`; E7 `beyond_the_storm_E7/analyze.py` | Accounting sign and residual, mapped vs national nameplate capacity, quarter-hour conversion, rounding and provider audits. |
| 4.3 | E3 `beyond_the_storm_E3/analyze.py`, `era5_window_aggregates.csv`, `results/cluster_selection.csv`, `results/cluster_stability.csv` | Homologous medians, absolute gust/rain excess/solar deficit, standardized K-means, selection by silhouette, stability and capacity overlay after fitting. |
| 4.4 | E4 `beyond_the_storm_E4/analyze.py`; E7 `beyond_the_storm_E7/prepare.py`, `analyze.py`, `data/representatives.csv`, `results/validation_predictions.csv` | Full-load hours, E4 full-grid vs E7 reduced-grid analysis; model features, fixed settings, folds, ablation, clipping and residual convention. |
| 4.5 | E5 `beyond_the_storm_E5/analyze.py`, `data/hydraulic_weekly.csv`, `data/hydraulic_daily_weekly_reports.csv`, `results/simultaneity.csv`, `results/temporal_resolution.csv`, `results/lag_overlap.csv` | Previous-day and 3-day references; nonnegative net changes, overlap, pooled vs signed daily net matching, lag truncation, hydraulic and trade conventions. |
| 4.6 | E2 `beyond_the_storm_E2b/analyze_consumption.py`; E6 `beyond_the_storm_E6/analyze.py`, `data/outage_snapshots.csv`, `results/balanced_panel_coverage.csv`, `results/normalization_sensitivity.csv`, `results/placebo_rank.csv` | 14-day weekday references, run starts and confirmation days, 21-day horizon, balanced 69-month panel, historical median contrasts, exclusion sensitivity and outage scope. |
| 4.7 | E8 `analyze.py`, `results/block_sensitivity.csv`, `results/pre_bias_sensitivity.csv`; E7 `analyze.py`, `results/historical_event_context_all_models.csv` | Within-year, within-season contiguous residual blocks, 30,000 draws, descriptive intervals only, pre-window correction and model-family sensitivity. |

## Figure inventory
- Figures 1–3 are preserved from the previous draft and use the exact processed municipal and energy inputs, with source and limitation in captions.
- Figure 4: conceptual workflow, code generated; does not introduce new estimates.
- Figure 5: exact 123-node support and 16 representatives from archived E7 CSVs, CAOP 2025 polygons; marker area proportional to assigned capacity, not output or outage.
- Figure 6: exact year folds and 31 archived January 2024 wind isotonic predictions (training: 2023) from `validation_predictions.csv`. Not a storm-event result.
- Figure 7: explicitly synthetic example (40 + 30 - 15 = 55 GWh; four loss hours and four gain hours shifted by two hours, 16 MWh pooled vs 8 MWh simultaneous). No claims about actual storm data.
- `results_figures/04_generation_decomposition.*`: E4 actual event data; smaller historical sample, not the E7 primary reference. Reconcile/refresh using the extended reference in results.
- `results_figures/02_simultaneity.*` and `03_temporal_aggregation.*`: E5 actual hourly data.
- `results_figures/02_observed_expected_extended.*` and `05_resource_response.*`: E7 actual retrospective weather references; preserve qualification in captions.

## Verification
The original manuscript folder and the eight experiment ZIPs were hashed before preparing the new copy; `source_snapshot.py verify` confirmed 45 unchanged files/links. The archived scripts were inspected, not rerun or retrospectively changed. Mathematical checks: accounting residual sign, scaling by 1000, distinct hydro conventions, overlap equality condition and monotonicity only under nested partitions, denominators for zero loss, full-balance response identity, leap-year daily normalisation, descriptive rather than inferential interpretation of resampling. Figures were regenerated and visually inspected. Primary research conclusions and numeric tables will be written from the preserved result files in the next manuscript stage.
