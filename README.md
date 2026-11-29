# INF304 A1 — Is a Degree Worth It?

This INF304 final project studies how education, work experience, and English-language requirements relate to advertised pay in Kazakhstan. It combines vacancy listings with official regional wage statistics.

## Final submission

The combined submission uses the merged team's shared 734/184 split and the same
918 KZT targets throughout. All authored deliverables are in English. Original
source records remain in their original language as collection evidence.

| File | Purpose |
|---|---|
| [report.pdf](report.pdf) | 12 report pages plus a two-page data dictionary appendix |
| [slides.pdf](slides.pdf) | 12-slide combined team defense |
| [analysis.ipynb](analysis.ipynb) | Executed notebook with six charts and independent metric checks |
| [Analysis table](data/clean/vacancies.csv) | 1,076 rows with free text and contact-bearing fields omitted |
| [Collection entry point](collection/README.md) | Evidence locations and a separate, policy-dependent live demonstration |
| [Final integration audit](docs/final-audit.md) | Requirement coverage, verification and remaining team actions |
| [Team defense guide](docs/team-defense.md) | Speaker allocation, timing and questions |

Before submission, each team member must review the report and personally sign
the contribution table on page 12. Keep the repository and original source
evidence private. The minimized table retains linkable source IDs. The repository retains a [29 November robots snapshot](docs/collection-policy/README.md).
Historical rules and permission remain unverified. See the
[submission checklist](docs/submission-checklist.md) for instructor confirmation and upload details.

For the complete notebook and report environment:

```sh
python -m pip install -r requirements-submission.txt
python execute_notebook.py
python evaluate_employer_holdout.py
python build_report.py
python -m pytest -q
```

Run these commands from the repository root with a registered Python kernel using
that environment. Alternatively, open `analysis.ipynb` in Jupyter or VS Code,
select the environment, and run all cells. `execute_notebook.py --kernel NAME`
selects an existing named kernel. `build_notebook.py` resets the notebook to its
source cells; execute it afterward to restore outputs. Slides are a reviewed
presentation snapshot; after changes to data or models, update the deck and export
`slides.pdf` again before submission.

## Team members

- Alikhan Sagyn
- Aibek Zharylkassyn
- Zhanassyl Bekmurat

## Data sources

- **rabota.kz** supplies the main vacancy dataset. The saved archive contains 1,100 distinct advertisements with source snapshots.
- **hh.kz** supplies a 50-listing RSS pilot used to compare salary disclosure across regions.
- **Kazakhstan Bureau of National Statistics** supplies average monthly nominal wages for April–June 2026, measured in KZT per month. The reference workbook and its backup cover 20 regions. [Official release](https://stat.gov.kz/en/industries/labor-and-income/stat-wags/publications/514654/)

## Completed stages

| Stage | Result |
|---|---|
| **17–18 November** | Checked two 50-listing pilots and manually reviewed 20 descriptions for education and English-language requirements. Verified the regional wage figures against the backup workbook. |
| **19–20 November** | Collected 1,100 distinct rabota.kz listings and saved their source records, sitemap, and collection statistics. |
| **21–22 November** | Retained 1,076 rows after cleaning. Joined 1,075 to official wages across 19 regions. One listing labeled Aksai remains unmatched because the city name is ambiguous. |
| **23–28 November** | Audited data quality, measured salary visibility (959/1,076, 89.1%), described publication dates, and compared the median baseline with Zhanassyl's regression on Aibek's 184 held-out vacancy IDs. |

The cleaned dataset includes historical advertisements. Of the 1,076 listings, 1,004 were published in 2026 and 79 were active when collected. The official wage figure provides regional context using a fixed reference quarter.

## Run locally

From the repository root, install the dependencies, regenerate the analyses from the saved inputs, and run the tests.

```sh
python -m pip install -r requirements.txt
python prepare_vacancies.py
python analyze_regional_pay.py
python regional_analysis.py
python analyze_vacancies.py
python salary_regression.py
python evaluate_employer_holdout.py
python evaluate_baseline.py --model-predictions reports/zhanassyl-analysis/model_test_predictions.csv --model-name log_ridge
python -m pytest -q
```

`analyze_vacancies.py` writes the quality audit, salary-visibility table, publication-date tables and both Aibek charts to `reports/aibek-analysis/`. `salary_regression.py` uses Aibek's committed `baseline_split.csv` and writes predictions for exactly those test IDs. `evaluate_baseline.py` checks the IDs again and writes `model_comparison.csv`. Salary amounts are KZT but have mixed or unknown pay periods; they are not normalized monthly salaries.

## Aibek's final analysis

The cleaned rabota.kz archive contains **1,076 vacancies**. **959 (89.1%)** disclose a numeric salary; **918** are in KZT and can be compared without currency conversion. **1,004 (93.3%)** were published in 2026, so the monthly line is a description of archive coverage, not a market-wide trend. Education and English fields are often unknown; missing text is never treated as proof that a requirement is absent.

The median baseline predicts **300,000 KZT** and has a test **MAE of 187,512 KZT** (RMSE 306,218 KZT, R² −0.069) on 184 held-out vacancies. On the same IDs, Zhanassyl's log-ridge model has **MAE 179,867 KZT** (RMSE 302,791 KZT, R² −0.045). The MAE reduction is **7,645 KZT (4.1%)**. Both R² values remain negative.

## Results and documentation

| Resource | Contents |
|---|---|
| [Cleaned vacancy dataset](reports/preparation/rabota_kz_clean_with_wages.csv) | rabota.kz listings with official regional wages attached where available |
| [Cleaning audit](reports/preparation/cleaning_audit.csv) | Rows updated or removed at each step |
| [Salary disclosure chart](reports/regional/salary_disclosure_by_region.png) | Share of hh.kz pilot listings that advertise pay, by region |
| [Aibek's full report](reports/aibek-analysis/aibek-report.md) | Data collection, quality, salary visibility, dates, baseline and ethics |
| [Salary visibility chart](reports/aibek-analysis/salary_visibility.png) | Share of cleaned rabota.kz vacancies with and without a salary |
| [Publication trend chart](reports/aibek-analysis/publication_trend.png) | Monthly publication counts in the 2026 archive |
| [Baseline metrics](reports/aibek-analysis/baseline_metrics.csv) | Median baseline on the fixed test split |
| [Model comparison](reports/aibek-analysis/model_comparison.csv) | Both models scored on Aibek's identical test IDs |
| [Defence slides](reports/aibek-analysis/aibek-slides.md) | Three slides for Aibek's part |
| [English speech](reports/aibek-analysis/aibek-speech-en.md) | Two-to-three-minute defence text |
| [Data dictionary](docs/data-dictionary.md) | Field definitions, types, units, and missing values |
| [Data preparation](docs/data-preparation.md) | Pilot checks, collection method, cleaning rules, and source workbooks |
| [Regional wage integration](docs/regional-wages.md) | City matching, wage benchmark, and disclosure methodology |
| [Requirements and regression report](docs/requirements-regression-report.md) | Zhanassyl's education, experience and English analysis, model evaluation and limitations |
| [Experience scatter plot](reports/zhanassyl-analysis/experience_pay_scatter.png) | All 918 KZT advertisements, group medians and English signals |
| [Education/experience heatmap](reports/zhanassyl-analysis/education_experience_heatmap.png) | Median advertised amounts with cell counts |
| [Shared train/test split](reports/zhanassyl-analysis/shared_split.csv) | Copy of Aibek's 734/184 ID assignment used by both models |
| [Model metrics](reports/zhanassyl-analysis/metrics.csv) | Train and test MAE, RMSE and R² for both models |
| [Baseline handoff](docs/baseline-handoff.md) | Independent reproduction instructions for Aibek |
| [Defense notes](docs/zhanassyl-defense-notes.md) | Short presentation script and likely questions |
| [Presentation section](docs/zhanassyl-slides.md) | Seven-slide content with figures and model results for team integration |

The regression reduces test MAE by 4.1% versus the training-median baseline and
also lowers RMSE on the same 184 IDs. Both test R² values are negative. These
results describe advertised KZT amounts with mixed or unknown pay periods and
do not establish a causal return to education.
