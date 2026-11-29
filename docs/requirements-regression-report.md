# Requirements and advertised pay

**Zhanassyl Bekmurat · INF304 A1**

## Research question and sample

This analysis examines how advertised education, experience and English-language signals relate to advertised pay in the team's rabota.kz archive. It uses Alikhan's [model_input.csv](../reports/alikhans-analysis/model_input.csv), containing 918 unique advertisements with positive, finite KZT amounts. The target, `advertised_pay_kzt`, is the midpoint of two available pay bounds or the single available bound. All 918 rows remain in the analysis, including the one without a matched region.

The target measures an advertised **amount**, not a standardized monthly salary. Listings mix monthly, daily, shift-based and unknown pay periods. These data describe job advertisements rather than workers' qualifications or realized earnings. They cannot identify the causal return to obtaining a degree.

## Descriptive findings

The following summaries use the complete 918-row analytical sample. They are descriptive and are not held-out prediction scores. The feature set and tuning grid were fixed before test evaluation.

| Signal/category | Listings | Median advertised amount, KZT |
|---|---:|---:|
| No experience required | 63 | 300,000 |
| 1–3 years | 355 | 300,000 |
| 3–6 years | 118 | 395,500 |
| More than 6 years | 20 | 437,500 |
| Experience does not matter | 362 | 272,500 |
| Higher-education signal | 61 | 400,000 |
| Education unknown | 826 | 300,000 |
| English mentioned | 41 | 362,500 |
| English unknown | 877 | 300,000 |

Source: [requirement_summary.csv](../reports/zhanassyl-analysis/requirement_summary.csv). Other education categories appear in that table and in the heatmap.

The median is higher for the 3–6 and over-6-year experience categories than for the no-experience and 1–3-year groups. The [scatter plot](../reports/zhanassyl-analysis/experience_pay_scatter.png) shows substantial overlap within these groups, with English mentions distinguished by color. The x-axis represents categories, not exact years. Horizontal jitter separates overlapping points and has no analytical meaning. The y-axis is logarithmic, and all 918 observations are retained. “Experience does not matter” is a separate category and is not treated as zero years.

The [heatmap](../reports/zhanassyl-analysis/education_experience_heatmap.png) shows median amounts within education-by-experience cells. Each cell includes its count. Asterisks identify fewer than 10 listings, and empty cells mean no observations. It is a grouped-median heatmap, not a correlation matrix. Exact values are in [education_experience_cells.csv](../reports/zhanassyl-analysis/education_experience_cells.csv).

The higher-education group has a 400,000 KZT median versus 300,000 KZT for unknown education. English-mentioned advertisements have a 362,500 KZT median versus 300,000 KZT for unknown English. These are unadjusted associations. Education is unknown for 826/918 listings (90.0%), and English is unknown for 877/918 (95.5%). Unknown means the heuristic detected no signal, not that education or English is unnecessary. An English mention may not be a requirement. Occupation mix, region, experience, pay period and selective salary disclosure can explain part of the differences.

## Regression and evaluation design

The model is ridge regression on `log(1 + advertised_pay_kzt)`. The logarithm reduces the influence of very large amounts during fitting; ridge regularization shrinks coefficients, which is useful for sparse categories. Predictions use the inverse transformation `exp(prediction) - 1`. No smearing correction is applied, so these predictions should not be interpreted as unbiased estimates of the arithmetic mean salary.

Predictors are experience category, education signal, English signal, region, and publication year. The four categorical fields use one-hot encoding with unseen test categories ignored. Missing categories become `unknown`. Publication year uses training-fitted median imputation and standardization. The fixed regional wage benchmark is omitted because region already identifies that fixed regional value. Salary bounds, salary disclosure, vacancy IDs and raw timestamps are excluded as predictors. IDs serve only to audit the split.

The default split uses Aibek's committed [baseline_split.csv](../reports/aibek-analysis/baseline_split.csv): **734 training rows and 184 test rows**. An identical, ID-sorted copy is saved as [shared_split.csv](../reports/zhanassyl-analysis/shared_split.csv). Both models below use these exact assignments.

The median baseline predicts **300,000 KZT**, calculated only from the 734 training targets. Ridge alpha is selected from 0.1, 1, 10, 100 and 1,000 using five shuffled training-only folds (seed 42), minimizing MAE in original KZT units. The full preprocessing pipeline is fitted separately inside each fold. The selected alpha is **100**, with mean validation MAE **165,367 KZT**. The chosen pipeline is refitted on the entire training set before test evaluation. Test rows do not influence imputation, scaling, category learning, the baseline median or alpha selection. See [training_cv.csv](../reports/zhanassyl-analysis/training_cv.csv).

This implementation follows scikit-learn's [pipeline/data-leakage guidance](https://scikit-learn.org/stable/common_pitfalls.html) and uses [TransformedTargetRegressor](https://scikit-learn.org/stable/modules/generated/sklearn.compose.TransformedTargetRegressor.html) to invert the target transformation before scoring.

## Results

| Model | Split | Rows | MAE, KZT | RMSE, KZT | R² |
|---|---|---:|---:|---:|---:|
| Training-median baseline | Train | 734 | 168,186 | 291,056 | −0.0715 |
| Log-target ridge | Train | 734 | 163,384 | 289,923 | −0.0631 |
| Training-median baseline | Test | 184 | 187,512 | 306,218 | −0.0687 |
| Log-target ridge | Test | 184 | 179,867 | 302,791 | −0.0449 |

Source: [metrics.csv](../reports/zhanassyl-analysis/metrics.csv). MAE is average absolute prediction error. RMSE gives greater weight to large errors. Lower is better for both; higher is better for R². All errors use the original KZT amounts, not logarithms. Train scores are in-sample diagnostics, not cross-validation estimates.

The regression lowers test MAE by **7,645 KZT (4.08%)** and RMSE by **3,427 KZT (1.12%)**. Both test R² values are below zero, meaning both produce greater squared error than a constant equal to the test-set mean. That test mean is only the R² reference, not a deployable baseline fitted on training data. The requested deployable baseline remains the training median.

The result shows a modest improvement over the median baseline on this split, but provides little evidence of reliable prediction. It does not justify claiming that a degree raises pay by a particular percentage. No split was selected based on test performance; the pre-existing Aibek split was used as the team contract.

## Limitations and conclusion

The archive is a non-random sample from one platform, includes expired and historical advertisements, and is concentrated in Almaty and Astana. Only vacancies disclosing usable KZT pay enter this model, so salary-disclosure selection may bias the relationships. Sparse heuristic signals, mixed pay periods and unobserved job characteristics limit both interpretation and prediction. The random split is not a test of forecasting future vacancies or generalizing to entirely new employers; similar roles or employers may occur on both sides. A single held-out split does not establish statistical significance or performance stability.

Experience, higher-education signals and English mentions show descriptive associations with advertised amounts. The available features modestly improve MAE and RMSE over the median baseline, while R² remains negative. The defensible answer to “Is a degree worth it?” is that this dataset cannot estimate the causal financial return to a degree. A stronger study would validate requirements manually, standardize pay periods, add occupation and employer information, and evaluate a newly specified model on fresh held-out data.

## Reproduction

From the repository root:

```sh
python -m pip install -r requirements/requirements.txt
python -m scripts.analysis.salary_regression
python -m scripts.analysis.evaluate_baseline --model-predictions reports/zhanassyl-analysis/model_test_predictions.csv --model-name log_ridge
python -m pytest -q
```

The script reuses Aibek's saved ID split and fails if IDs no longer match. The baseline command independently verifies exact prediction coverage and saves [model_comparison.csv](../reports/aibek-analysis/model_comparison.csv). A supplied alternative split must contain exactly `vacancy_id,split`, all 918 IDs once, and labels `train`/`test`. Report any alternative split separately; do not choose splits based on favorable test scores.

[predictions.csv](../reports/zhanassyl-analysis/predictions.csv) contains both models' row-level predictions. [run_manifest.json](../reports/zhanassyl-analysis/run_manifest.json) records inputs, file hashes, package versions and split parameters. [ridge_coefficients.csv](../reports/zhanassyl-analysis/ridge_coefficients.csv) records fitted log-target coefficients for inspection; these are penalized associations, not causal estimates or simple reference-category premiums. File-byte hashes can differ across Git newline settings even when CSV values are identical.


## Employer holdout sensitivity check

The original vacancy-ID split includes one pair with identical employer, title
and description across train and test. The supplementary evaluation groups by
employer name after normalizing case and whitespace. Two ads with missing employer
names are assigned individual groups. Employer labels are used only to form the
split and folds. Employer names can still have aliases.

Run `python -m scripts.analysis.evaluate_employer_holdout` from the repository root. Both models
use the same 727 training and 191 test ads, and ridge is tuned using five
employer-grouped training folds. MAE falls from 148,890 to 147,384 KZT (1.01%).
RMSE rises from 215,085 to 215,102 KZT, and both test R² values remain negative.
This is one supplementary split and gives weaker evidence of a predictive gain
for new employers. [Machine-readable metrics](../reports/zhanassyl-analysis/employer_holdout_metrics.csv)
