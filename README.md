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
| **23–27 November** | Audited data quality, measured salary visibility (959/1,076, 89.1%), described publication dates, and added a median baseline (MAE 187,512 KZT on 184 test rows). Regression comparison is pending Zhanassyl's predictions. |

The cleaned dataset includes historical advertisements. Of the 1,076 listings, 1,004 were published in 2026 and 79 were active when collected. The official wage figure provides regional context using a fixed reference quarter.

## Run locally

From the repository root, install the dependencies, regenerate the analyses from the saved inputs, and run the tests.

```sh
python -m pip install -r requirements.txt
python prepare_vacancies.py
python analyze_regional_pay.py
python regional_analysis.py
python analyze_vacancies.py
python evaluate_baseline.py
python -m pytest -q
```

`analyze_vacancies.py` writes the quality audit, salary-visibility table, publication-date tables and both Aibek charts to `reports/aibek-analysis/`. `evaluate_baseline.py` writes the fixed train/test split and the baseline metrics. If a regression prediction file is available, pass `--model-predictions` to compare on exactly the same test rows.

```sh
python evaluate_baseline.py \
  --model-predictions reports/aibek-analysis/model_predictions.csv
```

## Aibek's final analysis

The cleaned rabota.kz archive contains **1,076 vacancies**. **959 (89.1%)** disclose a numeric salary; **918** are in KZT and can be compared without currency conversion. **1,004 (93.3%)** were published in 2026, so the monthly line is a description of archive coverage, not a market-wide trend. Education and English fields are often unknown; missing text is never treated as proof that a requirement is absent.

The median baseline predicts **300,000 KZT** and has a test **MAE of 187,512 KZT** (RMSE 306,218 KZT, R² −0.069) on 184 held-out vacancies. The train/test split has no overlapping IDs. Zhanassyl's regression predictions were not available when this work was completed, so the model-vs-baseline comparison is marked **BLOCKED** rather than filled with a placeholder result.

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
| [Defence slides](reports/aibek-analysis/aibek-slides.md) | Three slides for Aibek's part |
| [English speech](reports/aibek-analysis/aibek-speech-en.md) | Two-to-three-minute defence text |
| [Data dictionary](docs/data-dictionary.md) | Field definitions, types, units, and missing values |
| [Data preparation](docs/data-preparation.md) | Pilot checks, collection method, cleaning rules, and source workbooks |
| [Regional wage integration](docs/regional-wages.md) | City matching, wage benchmark, and disclosure methodology |
