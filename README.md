# Beyond the Storm: Portugal Energy

Research collaboration repository for **Renewable generation and power system resilience during storms Kristin, Bruna and Charles in Portugal**. Target journal: Applied Energy. Working draft, 17 December 2026; not submitted. Keep this repository private until author approval and source-specific reuse review.

## Contents
- `manuscript/`: clean LaTeX source, bibliography and 22 figures. Compile `main.tex` and `supplement.tex` separately using pdfLaTeX and BibTeX, or import this directory into Overleaf.
- `study_data/`: original Supplementary Data 1, including source attribution, data dictionary, aggregate observations, model outputs, reference tables and three offline verification scripts.
- `VERIFICATION.md`: checks performed on this repository package.

## Reproduce the supplied comparisons
From the repository root, using Python 3:

```sh
python -m pip install -r requirements.txt
cd study_data
python municipal_analysis.py
python generation/generation_analysis.py
python system/system_analysis.py
```

The scripts check supplied tables from aggregate data and saved model outputs; they do not retrain the models or reconstruct all figures from raw data. Full experimental archives and internal author-review materials are intentionally excluded. See `study_data/README.md` for definitions, limitations, sources and optional output arguments.

## Data rights and publication
The municipal data attribution and CC BY 4.0 terms are documented in `study_data/README.md`. Other providers retain their own terms; no blanket repository license is granted. Before public release, confirm author consent, code licensing, source-specific reuse terms, manuscript status and persistent data deposit. Authorship and declarations remain to be agreed. Do not treat this repository as a public release or a complete independent replication.

## Full private research archive
See [EXPERIMENTS.md](EXPERIMENTS.md) for original E1-E9 workflows and entry points. `historical_workflow/` preserves auxiliary scripts, inputs and traceability from December 15; it is not guaranteed identical to the December 17 manuscript. This archive may contain third-party data: private use only pending rights review. Original workflows have not been rerun in this packaging step.
