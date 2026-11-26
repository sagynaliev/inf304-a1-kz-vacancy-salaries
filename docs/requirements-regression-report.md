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

The default split sorts unique vacancy IDs and applies an 80/20 random split with seed 42: **734 training rows and 184 test rows**. The exact assignments are committed in [shared_split.csv](../reports/zhanassyl-analysis/shared_split.csv). This is a proposed team split prepared for Aibek; it has not been confirmed as his existing split. Both models below use these exact assignments.

The median baseline predicts **306,250 KZT**, calculated only from the 734 training targets. Ridge alpha is selected from 0.1, 1, 10, 100 and 1,000 using five shuffled training-only folds (seed 42), minimizing MAE in original KZT units. The full preprocessing pipeline is fitted separately inside each fold. The selected alpha is **100**, with mean validation MAE **175,944 KZT**. The chosen pipeline is refitted on the entire training set before test evaluation. Test rows do not influence imputation, scaling, category learning, the baseline median or alpha selection. See [training_cv.csv](../reports/zhanassyl-analysis/training_cv.csv).

This implementation follows scikit-learn's [pipeline/data-leakage guidance](https://scikit-learn.org/stable/common_pitfalls.html) and uses [TransformedTargetRegressor](https://scikit-learn.org/stable/modules/generated/sklearn.compose.TransformedTargetRegressor.html) to invert the target transformation before scoring.

## Results

| Model | Split | Rows | MAE, KZT | RMSE, KZT | R² |
|---|---|---:|---:|---:|---:|
| Training-median baseline | Train | 734 | 180,814 | 312,469 | −0.0680 |
| Log-target ridge | Train | 734 | 174,071 | 311,990 | −0.0648 |
| Training-median baseline | Test | 184 | 138,102 | 194,146 | −0.0274 |
| Log-target ridge | Test | 184 | 136,279 | 194,614 | −0.0324 |

Source: [metrics.csv](../reports/zhanassyl-analysis/metrics.csv). MAE is average absolute prediction error. RMSE gives greater weight to large errors. Lower is better for both; higher is better for R². All errors use the original KZT amounts, not logarithms. Train scores are in-sample diagnostics, not cross-validation estimates.

The regression lowers test MAE by **1,823 KZT (1.32%)**, but increases RMSE by **468 KZT (0.24%)**. Both test R² values are below zero, meaning both produce greater squared error than a constant equal to the test-set mean. That test mean is only the R² reference, not a deployable baseline fitted on training data. The requested deployable baseline remains the training median.

The result is mixed and provides little evidence of useful predictive improvement. It does not justify claiming that the model reliably predicts salaries or that a degree raises pay by a particular percentage. Lower test than training error is possible because a random split can place more extreme amounts in training. No model or split was changed to improve the observed test result.

## Limitations and conclusion

The archive is a non-random sample from one platform, includes expired and historical advertisements, and is concentrated in Almaty and Astana. Only vacancies disclosing usable KZT pay enter this model, so salary-disclosure selection may bias the relationships. Sparse heuristic signals, mixed pay periods and unobserved job characteristics limit both interpretation and prediction. The random split is not a test of forecasting future vacancies or generalizing to entirely new employers; similar roles or employers may occur on both sides. A single held-out split does not establish statistical significance or performance stability.

Experience, higher-education signals and English mentions show descriptive associations with advertised amounts, but the available features barely improve MAE over the median baseline and worsen RMSE. The defensible answer to “Is a degree worth it?” is that this dataset cannot estimate the causal financial return to a degree. A stronger study would validate requirements manually, standardize pay periods, add occupation and employer information, and evaluate a newly specified model on fresh held-out data.

## Reproduction

From the repository root:

```sh
python -m pip install -r requirements.txt
python salary_regression.py
python -m pytest -q
```

The script reuses the saved ID split and fails if IDs no longer match. To evaluate both models on Aibek's existing split later, use `python salary_regression.py --split path/to/aibek_split.csv --output reports/aibek-split-comparison`. That CSV must contain exactly `vacancy_id,split`, all 918 IDs once, and labels `train`/`test`. Report any alternative split as a separate analysis; do not choose splits based on favorable test scores.

[predictions.csv](../reports/zhanassyl-analysis/predictions.csv) contains both models' row-level predictions. [run_manifest.json](../reports/zhanassyl-analysis/run_manifest.json) records inputs, file hashes, package versions and split parameters. [ridge_coefficients.csv](../reports/zhanassyl-analysis/ridge_coefficients.csv) records fitted log-target coefficients for inspection; these are penalized associations, not causal estimates or simple reference-category premiums. File-byte hashes can differ across Git newline settings even when CSV values are identical.
