# INF304 A1 · Is a Degree Worth It?

**Education, experience, English requirements, and advertised pay in Kazakhstan**

**Team:** Alikhan Sagyn · Aibek Zharylkassyn · Zhanassyl Bekmurat

[Final report](submission/report.pdf) · [Defense slides](submission/slides.pdf) · [Executed notebook](submission/analysis.ipynb) · [Clean dataset](data/clean/vacancies.csv) · [Defense guide](docs/team-defense.md)

## Project at a glance

We asked which education, experience, and English-language signals appear alongside higher advertised pay, and whether these signals help predict advertised amounts. We collected **1,100 vacancy ads from rabota.kz**, retained **1,076** after cleaning, and linked **1,075** to official regional wage benchmarks. The model used **918 ads with usable KZT amounts**.

Ads mentioning higher education or English had higher median advertised amounts than ads where the corresponding signal was unknown. Log ridge reduced test MAE by **4.08%** on the shared vacancy split and by **1.01%** on a separate employer holdout. Both evaluations returned negative test R² scores. The results describe this archive of job ads. They cannot estimate how much a person would earn by obtaining a degree.

[Data sources](#1-data-sources-and-collection) · [Cleaning](#2-cleaning-and-integration) · [Charts](#3-exploratory-analysis) · [Model](#4-model-and-evaluation) · [Limitations](#5-interpretation-and-limitations) · [Run the project](#7-reproduce-the-project)

## 1. Data sources and collection

| Source | Evidence | Role |
|---|---|---|
| **rabota.kz** | 1,100 distinct ads, public sitemap and one saved JSON snapshot per ID | Main dataset for cleaning, analysis, and modeling |
| **hh.kz RSS** | Separate 50-ad pilot | Comparison of salary disclosure across pilot regions |
| **Kazakhstan Bureau of National Statistics (BNS)** | Official Q2 2026 workbook covering 20 regions | Regional benchmark for average monthly nominal wages in KZT |

The team tested two 50-ad pilots before choosing the main source. The HeadHunter API required authorization, and the RSS pilot lacked full descriptions and experience fields. The rabota.kz pilot provided those fields, which were needed for extracting education and English requirements. The final collection followed public sitemap links to vacancy pages, saved the source records, and included expired listings. The collection ended on **20 November 2026**. The HH pilot remains separate from the main sample and model. [Source decision in Git history](https://github.com/sagynaliev/inf304-a1-kz-vacancy-salaries/blob/1496317/README.md) · [Collection evidence](collection/README.md) · [Official BNS release](https://stat.gov.kz/en/industries/labor-and-income/stat-wags/publications/514654/)

## 2. Cleaning and integration

| Step | Result |
|---|---:|
| Start with distinct archived vacancy IDs | 1,100 |
| Remove ads missing required content | −16 |
| Remove ads with evidence of work abroad | −6 |
| Remove exact reposts | −2 |
| **Final cleaned dataset** | **1,076** |
| Match city labels to the official wage benchmark | 1,075 ads across 19 regions |
| Keep ads with a numeric disclosed amount | 959 ads (89.1%) |
| Restrict the modeling sample to usable KZT amounts | 918 ads |

We normalized publication timestamps to UTC, cleared invalid pay amounts on two retained rows, and used source IDs and saved evidence to check records. One ad labeled **Aksai** retained a missing regional benchmark because the city label was ambiguous. Ads without a salary stayed in the dataset so the disclosure rate used the full sample. The model amount uses the midpoint when both pay bounds are present and the available bound when only one is present. Ads in other currencies were kept for disclosure analysis and excluded from the KZT model. [Cleaning audit](reports/preparation/cleaning_audit.csv) · [Preparation rules](docs/data-preparation.md) · [Field definitions](data/clean/data_dictionary.csv)

## 3. Exploratory analysis

The notebook groups and summarizes vacancies, resamples publication timestamps by month, calculates a trailing three-month average, and reshapes education and experience groups into a heatmap. It also uses a group transform to compare each advertised amount with the observed median for its region. [Notebook](submission/analysis.ipynb)

| Figure | Finding |
|---|---|
| [1. Salary disclosure](reports/aibek-analysis/salary_visibility.png) | 959 of 1,076 ads disclose a numeric amount. The other 117 remain in the denominator. |
| [2. Publication timing](reports/aibek-analysis/publication_trend.png) | 1,004 ads were published in 2026. June and August had 132 and 130 archived ads. November is incomplete because collection ended on 20 November. |
| [3. Advertised pay distribution](reports/alikhans-analysis/pay_histogram.png) | Across 918 KZT ads, the median was **300,000 KZT**, and the middle half ranged from **215,000 to 450,000 KZT**. |
| [4. Pay by region](reports/alikhans-analysis/regional_pay_boxplot.png) | Almaty city and Astana accounted for 600 of 918 KZT ads. Their medians were **327,500** and **325,000 KZT**, respectively. The boxplot displays regions with at least 15 observations. |
| [5. Experience and English](reports/zhanassyl-analysis/experience_pay_scatter.png) | The median was **300,000 KZT** for ads asking for 1–3 years and **395,500 KZT** for 3–6 years. The English-mention group had a **362,500 KZT** median across 41 ads. |
| [6. Education and experience](reports/zhanassyl-analysis/education_experience_heatmap.png) | The 61 ads with a higher-education signal had a **400,000 KZT** median. The 826 ads with an unknown education signal had a **300,000 KZT** median. Small cells limit subgroup comparisons. |

![Distribution of advertised pay across 918 ads in KZT](reports/alikhans-analysis/pay_histogram.png)

## 4. Model and evaluation

We compared a **training-median baseline** with a **ridge regression** fitted to the log-transformed advertised amount. The predictors were experience, education signal, English signal, region, and publication year. Both models used the same **734 training IDs** and **184 held-out IDs**. Ridge preprocessing and selection of the regularization parameter used five training-only folds. Metrics are reported in KZT after converting predictions back to the original scale. [Model methodology](docs/requirements-regression-report.md) · [Run settings and input fingerprints](reports/zhanassyl-analysis/run_manifest.json)

| Shared test split · 184 ads | MAE (KZT) | RMSE (KZT) | R² |
|---|---:|---:|---:|
| Training-median baseline | 187,512 | 306,218 | −0.0687 |
| Log ridge | 179,867 | 302,791 | −0.0449 |

The shared split had one train/test pair with the same employer, title, and description. We therefore ran a supplementary evaluation that grouped ads by employer in both the holdout split and tuning folds. Its **191 test ads** gave an MAE of **148,890 KZT** for the median and **147,384 KZT** for ridge. Ridge RMSE rose slightly and both R² scores stayed negative. Compare the models within each split, since the splits contain different ads. [Shared-split metrics](reports/zhanassyl-analysis/metrics.csv) · [Employer-holdout metrics](reports/zhanassyl-analysis/employer_holdout_metrics.csv)

## 5. Interpretation and limitations

- **Unknown means the extractor found no usable signal.** Education was unknown in 826 of 918 KZT ads and English in 877. The higher-education and English-mention medians describe detected groups. They cannot tell us what workers without a degree or English skills earn.
- **Advertised amounts have mixed or unknown pay periods.** The BNS reference measures monthly wages. It supplies regional context, while the vacancy amounts retain their original pay basis.
- **The archive covers one vacancy platform.** It includes expired ads, uneven regional coverage, and employers that choose whether to disclose pay. The publication chart describes the archived sample.
- **Predictive gains are modest.** The model improved MAE in both comparisons, while the negative R² values indicate considerable remaining error. The study cannot establish a causal return to education, experience, or English.

## 6. Team contributions and data handling

| Member | Contribution |
|---|---|
| Aibek Zharylkassyn | Vacancy collection, quality checks, disclosure and publication analysis, median baseline |
| Alikhan Sagyn | Data cleaning, official regional wage integration, regional analysis, model-input preparation |
| Zhanassyl Bekmurat | Requirement extraction analysis, regression, shared-split evaluation, interpretation |

The raw snapshots and working files are restricted because vacancy descriptions can include contact information. The [clean export](data/clean/vacancies.csv) excludes free text and keeps linkable vacancy IDs. The recorded robots snapshot postdates collection. The report discloses AI assistance with code, checks, writing, and packaging. [Collection policy](docs/collection-policy/README.md) · [Privacy and collection notes](collection/README.md) · [Final report](submission/report.pdf)

## 7. Reproduce the project

Run from the repository root in a Python 3.12 environment. The notebook uses saved evidence and does not need live collection.

```sh
python -m pip install -r requirements/requirements-submission.txt
python -m ipykernel install --sys-prefix --name inf304-a1
python scripts/execute_notebook.py --kernel inf304-a1
python scripts/build_report.py
python scripts/build_slides_pdf.py
python -m pytest -q
```

The final verification executed **13 notebook code cells**, rebuilt both PDFs, and passed **194 tests**. Run `python scripts/build_notebook.py` first if you want to regenerate the notebook source. The slides script packages the reviewed previews. [Verification notes](docs/final-audit.md) · [Deck and defense guide](docs/team-defense.md)

| Location | What to look for |
|---|---|
| [`submission/`](submission/) | Final report, slides, and executed notebook |
| [`data/`](data/) | Saved source evidence, official wage workbooks, and clean dataset |
| [`reports/`](reports/) | Preparation audit, figures, tables, and evaluation outputs |
| [`scripts/analysis/`](scripts/analysis/) | Cleaning, regional analysis, and modeling entry points |
| [`collection/`](collection/) and [`src/`](src/) | Collector and reusable Python code |
| [`docs/`](docs/) and [`tests/`](tests/) | Methodology, defense plan, verification, and automated tests |
