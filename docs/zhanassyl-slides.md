# Zhanassyl's slides for the team presentation

This English slide outline is saved with the repository so the team can integrate it into the final presentation. The accompanying editable seven-slide deck includes the scatter chart, heatmap table, metric table and speaker notes. The deck can be downloaded as PowerPoint from its viewer. The required report figures are also saved below.

## 1. Requirements and advertised pay

Education, experience and English signals in Kazakhstan vacancies.

Zhanassyl Bekmurat · INF304 final project.

918 advertisements with usable KZT amounts.

## 2. Experience and advertised pay

![Experience scatter](../reports/zhanassyl-analysis/experience_pay_scatter.png)

Group medians: no experience 300,000 KZT; 1–3 years 300,000; 3–6 years 395,500; over 6 years 437,500; experience does not matter 272,500. Wide overlap remains. English-mentioned listings are highlighted. The report figure uses a logarithmic amount axis; the editable slide chart uses a linear axis in thousand KZT. Both retain all 918 observations.

## 3. Education signals within experience groups

![Education and experience heatmap](../reports/zhanassyl-analysis/education_experience_heatmap.png)

Median advertised amounts with cell counts. Asterisks mark fewer than 10 listings. Unknown means no detected education signal. Empty cells mean no data. See the exact [cell values](../reports/zhanassyl-analysis/education_experience_cells.csv).

## 4. Higher medians, but sparse text signals

| Signal | Listings | Median amount, KZT |
|---|---:|---:|
| Higher education | 61 | 400,000 |
| Education unknown | 826 | 300,000 |
| English mentioned | 41 | 362,500 |
| English unknown | 877 | 300,000 |

90.0% of education signals and 95.5% of English signals are unknown. These are unadjusted associations. Unknown does not mean “not required.” Job mix and pay periods may explain part of the differences. Other education groups appear in the heatmap.

## 5. One shared test set for both models

- 734 training rows and 184 test rows, saved by vacancy ID, seed 42.
- Baseline: training median = 300,000 KZT.
- Regression: ridge on log(1 + pay), converted back to KZT.
- Predictors: experience, education, English, region and publication year.
- Five-fold training-only validation selects alpha = 100 by MAE.
- Aibek's committed ID split is used by both pipelines.

## 6. Modest improvement on the shared test set

| Model / split | MAE, KZT | RMSE, KZT | R² |
|---|---:|---:|---:|
| Median / train | 168,186 | 291,056 | −0.0715 |
| Log ridge / train | 163,384 | 289,923 | −0.0631 |
| Median / test | 187,512 | 306,218 | −0.0687 |
| Log ridge / test | 179,867 | 302,791 | −0.0449 |

Test MAE improves by 4.08% (7,645 KZT), and RMSE by 1.12% (3,427 KZT). Both test R² values are negative. Predictive improvement is limited.

## 7. What the data can support

Experience and detected requirements show descriptive associations with advertised pay. Mixed or unknown pay periods, sparse heuristic labels, salary-disclosure selection and a single-platform archive limit the conclusions. The dataset cannot establish the causal financial return to a degree.

Sources and methodology: [full report](requirements-regression-report.md), [metrics](../reports/zhanassyl-analysis/metrics.csv), [baseline handoff](baseline-handoff.md). For speaking notes and questions, use [defense notes](zhanassyl-defense-notes.md).
