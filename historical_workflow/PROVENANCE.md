# Beyond the Storm — provenance and publication permissions

Status: 15 December 2026. Private author-inspection archive; not a public data release.

## What is already preserved and verified

- DGEG workbook `dgeg-epc-2000-2025.xlsx`: original supplied file retained, SHA-256 and exact public URL in `provenance/source_manifest.csv`. 2025 inventory; municipality-allocated capacity, not plant-level operational availability. Redistribution terms for the workbook still require confirmation.
- DGT CAOP 2025 mainland GPKG ZIP: original file retained and hashed. Official metadata describes CC BY 4.0, with attribution to DGT and indication of changes: https://snig.dgterritorio.gov.pt/rndg/srv/api/records/198497815bf647ecaa990c34c42e932e . Maps indicate source, aggregation and processing.
- E-REDES: original municipal consumption CSV preserved inside the private collection kit. Original acquisition: 14 November 2026, 13:02:34.600089 UTC. Source version: 10 November 2026, 15:49:26 UTC. 310,745 rows; 31,531,598 bytes. SHA-256 `a33adc89a735be3c7b69272e4380adc7891adf13188c1e4697a11b3665607d3f` independently recomputed and matches original acquisition metadata. Exact request and archive member are in `provenance/eredes_snapshot.json`. Dataset catalog identifies CC BY 4.0: https://e-redes.opendatasoft.com/explore/dataset/3-consumos-faturados-por-municipio-ultimos-10-anos/information/ . A later portal version has more records; it was not substituted. The broader collaborator collection kit is private; its redistribution and contributor acknowledgement are separate questions.
- E1–E9 frozen archives: hashes recorded. Numerical inputs and outputs, code and relevant transfer logs are preserved. No new model fitting or new scientific results were introduced in this revision.

## What remains open

| Source | Evidence retained | Remaining action |
|---|---|---|
| ERA5 via Open-Meteo | Exact grid coordinates, periods, units, model, aggregation, transfer fingerprints and processed inputs | Recover raw responses in a distinct directory, validate timestamps/coordinates/units, compare numerical aggregates; confirm service usage conditions. Data CC BY 4.0 and API access terms are distinct (https://open-meteo.com/en/terms). |
| Energy-Charts | URL registry, hourly-to-daily/physical-flow aggregate inputs and fingerprints | Reacquire raw power and flow series; verify against frozen data. API general CC BY 4.0 unless otherwise stated (https://api.energy-charts.info/); preserve attribution and processing. Price data excluded. |
| REN | Official endpoints, monthly/weekly source URLs, extracted values, closure tests | Archive public reports and raw responses if permitted; compare manually transcribed values (including January hydraulic reports); clarify rights before redistributing substantial extracts. Public access is not a blanket license. |
| DGEG | Original workbook and checksum | Confirm conditions for redistributing workbook or derived datasets; cite official source. |
| IPMA / E-REDES operational notices | Cited official source links and reported observations | Archive cited versions and verify final reference-to-claim correspondence; do not reproduce protected report graphics without permission. |

REN terms: https://www.ren.pt/termos-e-condicoes and, specifically, https://datahub.ren.pt/pt/termos-legais-e-condicoes-gerais/ . The latter also states that aggregate portal data cannot characterize specific operational phenomena/constraints. The manuscript accordingly limits its use to aggregate observations and explicitly does not identify asset-level outages, dispatch constraints or causes. Seek source-owner clarification of the intended research and publication use. DGEG public source is linked in the manifest; no explicit license for the exact workbook was established. No access credentials, personal information or private institutional emails are needed for the public-source recovery.

## Recovery workflow (optional, outside this restricted network)

`provenance/reacquisition_requests.csv` lists 278 candidate requests assembled from original registries and collector parameters. E3 equivalent batches can differ from original transfer batching, while the spatial and temporal coverage is retained. E1 historical source pages may have changed, and the HTML may not embed all displayed values. Date records are retained only where documented; unknown timestamps are not invented. This is a replay plan, not an assertion that all historical raw files have been restored.

From the private archive, install `requests` in an approved Python environment. First inspect the plan:

```bash
python provenance/recover_sources.py --provider ERA5 --output recovery_era5
```

Only after checking usage rights, quotas and permitted access, add `--execute`. Use a new directory per run. Example:

```bash
python provenance/recover_sources.py --provider ERA5 --output recovery_era5 --execute --delay 5
```

Repeat with Energy-Charts or REN only where allowed. The helper records UTC retrieval timestamps, final URLs, HTTP status, SHA-256, bytes and E9 numerical fingerprints. It stops on rate limiting and never overwrites frozen inputs. Network retrieval was not end-to-end tested here (DNS unavailable); Python syntax and dry run were checked. A successful response is not proof of equivalence: compare with archived aggregates and run experiment-specific verification scripts. The E9 transfer fingerprint uses uint24 little-endian for representative nodes and uint16 little-endian for full-grid batches; the old standalone E9 replay helper used uint16 in both cases. The new helper records both checksums and checks the corresponding layout. The E9 analytical inputs/results are unchanged. Fingerprints check quantized numeric values, not complete original JSON bytes.

Any new discrepancy must be logged, not silently corrected. The original snapshots remain the study basis until authors approve a change. Reacquisition cannot recreate the precise historical response bytes if a provider has revised the data. A data availability statement may cite sources and explain conditions of access; do not promise public access to files that cannot be legally distributed.

## What Paulo needs to confirm

1. Confirm with Pedro the origin and appropriate acknowledgement/credit for the collection kit; no new E-REDES data upload is required.
2. Ask the library/source owners, as needed, whether the REN and DGEG extracts may be redistributed, and approve a source-link/controlled-access approach if needed.
3. If an internet-enabled institutional machine is available and permitted, run the recovery procedure and share only the authorized outputs/manifest for comparison. No need to delay reading the manuscript.
4. Approve authorship, affiliations, CRediT, funding, competing interests, data release and AI disclosure after independent inspection. No public repository or permission has been asserted.
