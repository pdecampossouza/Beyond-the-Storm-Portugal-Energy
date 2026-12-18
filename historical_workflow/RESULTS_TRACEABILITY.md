# Experimental results traceability

The new section describes the existing E1–E8 analyses. Numerical snapshots are in `data/results_source/`, with original archive-relative paths and hashes in `source_registry.csv`. No models were fitted anew. Figures 1–7 and earlier methodology retain their previous provenance.

| Manuscript location | Evidence in source snapshots | Illustration |
|---|---|---|
| 5.1 Energy accounting | E1_monthly_audit, E1_q1_summary, E1_net_import_decomposition; E5_audit_daily_vs_hourly; E6_trade_discrepancies | National energy context; no new fit |
| 5.2 Exposure | E2_capacity_summary; E3_historical_summary, E3_profile_summary, E3_cluster_selection, E3_cluster_stability, E3_february_profile_consumption | Fig. 8 copied E3 weather profiles |
| 5.3 Model families | E7_validation_scores, E7_validation_by_year, E7_holdout_scores, E7_validation_predictions, E7_holdout_predictions, E7_selected_models, E7_feature_group_ablation, E7_feature_group_ablation_by_year, E7_weather_reduction_audit, E7_cross_provider_audit | Figs. 9–10 newly generated; Fig. 11 archived E7 resource response |
| 5.4 Generation anomalies | E4_event_summary, E4_model_sensitivity; E7_event_scores_all_models, E7_selected_phase_summary, E7_primary_holdout, E7_extrapolation_audit, E7_historical_event_context_all_models, E7_historical_rolling6 | Fig. 12 archived E7 extended reference |
| 5.5 Flexibility | E5_event_day_decomposition, E5_simultaneity, E5_reference_sensitivity, E5_temporal_resolution, E5_lag_overlap, E5_duration_runs, E5_hydraulic_weekly, E5_hydraulic_with_source, E5_physical_vs_ren_daily/hourly | Figs. 13–14 archived E5 |
| 5.6 Recovery | E6_normalization_sensitivity, E6_phase_summary, E6_monthly_group_contrasts, E6_outage_snapshots, E6_placebo_rank, E6_leave_one_district_out, E6_exclude_top_four, E6_profile_historical_adjustment, E6_balanced_panel_coverage | Figs. 15–16 archived E6 |
| 5.7 Robustness | E7_event_scores_all_models, E7_historical_event_context_all_models; E8_block_sensitivity, E8_pre_bias_sensitivity; official REN documentation referenced in bibliography | Fig. 17 newly assembled |

The assembly script validates each of 18 technology/model combinations against individual prediction-level MAE, RMSE and prediction-minus-observation bias. All 4,338 historical prediction rows, 1,638 retrospective prediction rows and six-day event residuals were retained; primary scores exclude provisional capacity dates. Figure 10 uses 5th–95th percentile whiskers and omits individual beyond-whisker points explicitly. The E7 resource response figure is preserved, including the conditional solar curve at training-median covariates. The selected references use only pooled historical MAE. Year-level ranking, model range and ablation are descriptive, not proofs of causal or physical relationships.

The archive-derived CSVs are processed evidence, not original API JSON. Hydraulic report transcription, provider rights, and external editorial checks remain pending as recorded in UNRESOLVED_AUTHOR_DECISIONS.md. New literature contextualises model comparison; it does not supply the numerical findings. The five added Applied Energy references are recorded by DOI in references.bib. No new training or tuning was authorised or performed in this writing stage.
