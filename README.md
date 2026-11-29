# INF304 A1 · Is a Degree Worth It?

An exploratory study of how education, experience, and English-language requirements relate to advertised pay in Kazakhstan. The team is Alikhan Sagyn, Aibek Zharylkassyn, and Zhanassyl Bekmurat.

## Final submission

| File | Contents |
|---|---|
| [Report](submission/report.pdf) | Methods, six figures, model evaluation, limitations, and data dictionary |
| [Defense slides](submission/slides.pdf) | 12 slides for the combined presentation |
| [Executed notebook](submission/analysis.ipynb) | Data preparation, analysis, and independently checked metrics |
| [Clean data](data/clean/vacancies.csv) | 1,076 vacancies and [field definitions](data/clean/data_dictionary.csv) |
| [Defense guide](docs/team-defense.md) | Speaking order, timing, and questions |
| [Submission checklist](docs/submission-checklist.md) | Source decision, files, and repository access |

## Data and findings

- **rabota.kz** supplies the main sample. The archive contains 1,100 distinct ads. Cleaning retained 1,076, of which 959 disclose a numeric amount and 918 contain a usable KZT amount. [Data preparation](docs/data-preparation.md)
- **hh.kz RSS** supplies a separate 50-listing pilot used to compare salary disclosure across regions. [Collection and evidence](collection/README.md)
- **Kazakhstan Bureau of National Statistics** supplies average monthly nominal wages for Q2 2026. We matched 1,075 vacancies to the benchmark across 19 regions. [Regional join](docs/regional-wages.md) · [Official release](https://stat.gov.kz/en/industries/labor-and-income/stat-wags/publications/514654/)

On the same 184 held-out ads, log ridge reduced mean absolute error from **187,512** to **179,867 KZT** (4.08%). Both test R² values were negative. On the supplementary employer holdout, MAE improved by 1.01% and RMSE rose slightly. The recorded amounts have mixed or unknown pay periods. The analysis describes associations in advertised pay, and the sample cannot establish a causal return to education. [Model analysis](docs/requirements-regression-report.md) · [Metrics and figures](reports/README.md)

## Reproduce offline

Run from the repository root in a Python 3.12 environment. Register the kernel in that environment so the notebook uses the same dependencies.

```sh
python -m pip install -r requirements/requirements-submission.txt
python -m ipykernel install --sys-prefix --name inf304-a1
python scripts/execute_notebook.py --kernel inf304-a1
python scripts/build_report.py
python scripts/build_slides_pdf.py
python -m pytest -q
```

The notebook runs the analysis modules in `scripts/analysis/` against the saved data. To regenerate its source cells, run `python scripts/build_notebook.py` before executing it. The slides build packages the reviewed previews. See the [defense guide](docs/team-defense.md) for editing the deck.

## Repository layout

| Location | Purpose |
|---|---|
| [collection/](collection/) and [src/](src/) | Collection entry point and reusable Python code |
| [data/](data/) | Raw snapshots, pilot datasets, regional workbooks, and minimized final export |
| [reports/](reports/) | Cleaning audit, analysis tables and figures, predictions, and slide previews |
| [scripts/](scripts/) | Analysis commands and submission builders |
| [submission/](submission/) | Final report, slides, and executed notebook |
| [requirements/](requirements/) | Python dependency lists |
| [docs/](docs/) | Methods, audit, and defense preparation |
| [tests/](tests/) | Automated checks and fixtures |

Keep the repository private. Raw and intermediate files contain source text that can include contact details. The clean CSV excludes free text and still contains linkable source IDs. [Collection policy and privacy](collection/README.md)
