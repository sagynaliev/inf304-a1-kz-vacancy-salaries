# INF304 A1 — Is a Degree Worth It?

This INF304 final project studies how education, work experience, and English-language requirements relate to advertised pay in Kazakhstan. It combines vacancy listings with official regional wage statistics.

## Team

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

The cleaned dataset includes historical advertisements. Of the 1,076 listings, 1,004 were published in 2026 and 79 were active when collected. The official wage figure provides regional context using a fixed reference quarter.

## Run locally

From the repository root, install the dependencies, regenerate the analyses from the saved inputs, and run the tests.

```sh
python -m pip install -r requirements.txt
python prepare_vacancies.py
python regional_analysis.py
python analyze_regional_pay.py
python salary_regression.py
python -m pytest -q
```

## Results and documentation

| Resource | Contents |
|---|---|
| [Cleaned vacancy dataset](reports/preparation/rabota_kz_clean_with_wages.csv) | rabota.kz listings with official regional wages attached where available |
| [Cleaning audit](reports/preparation/cleaning_audit.csv) | Rows updated or removed at each step |
| [Salary disclosure chart](reports/regional/salary_disclosure_by_region.png) | Share of hh.kz pilot listings that advertise pay, by region |
| [Data dictionary](docs/data-dictionary.md) | Field definitions, types, units, and missing values |
| [Data preparation](docs/data-preparation.md) | Pilot checks, collection method, cleaning rules, and source workbooks |
| [Regional wage integration](docs/regional-wages.md) | City matching, wage benchmark, and disclosure methodology |
| [Requirements and regression report](docs/requirements-regression-report.md) | Zhanassyl's education, experience and English analysis, model evaluation and limitations |
| [Experience scatter plot](reports/zhanassyl-analysis/experience_pay_scatter.png) | All 918 KZT advertisements, group medians and English signals |
| [Education/experience heatmap](reports/zhanassyl-analysis/education_experience_heatmap.png) | Median advertised amounts with cell counts |
| [Shared train/test split](reports/zhanassyl-analysis/shared_split.csv) | Proposed common 734/184 ID split for regression and median baseline |
| [Model metrics](reports/zhanassyl-analysis/metrics.csv) | Train and test MAE, RMSE and R² for both models |
| [Baseline handoff](docs/baseline-handoff.md) | Independent reproduction instructions for Aibek |
| [Defense notes](docs/zhanassyl-defense-notes.md) | Short presentation script and likely questions |
| [Presentation section](docs/zhanassyl-slides.md) | Seven-slide content with figures and model results for team integration |

The regression reduces test MAE by 1.32% versus the training-median baseline,
but slightly worsens RMSE. Both test R² values are negative. These results
describe advertised KZT amounts with mixed or unknown pay periods and do not
establish a causal return to education. The shared split is proposed for team
coordination and has not yet been confirmed with Aibek.
