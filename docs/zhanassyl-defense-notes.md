# Zhanassyl's presentation and defense notes

## Suggested two-minute explanation

“I used the 918 cleaned advertisements with usable KZT amounts that Alikhan prepared. My part examines education, experience and English signals, then compares a regression model with a median baseline.

“The scatter plot shows large differences within every experience category. The median rises from 300,000 KZT in the no-experience and 1–3-year groups to 395,500 KZT for 3–6 years and 437,500 KZT above six years. The heatmap shows education and experience together, with counts so small groups are visible.

“Higher-education signals and English mentions have higher sample medians than unknown signals. However, 90% of education signals and 95.5% of English signals are unknown. A missing mention does not prove that the requirement is absent.

“For prediction, I saved a common split of 734 training and 184 test rows. The baseline always predicts the training median, 306,250 KZT. My model uses ridge regression on log pay, with categorical encoding and publication year. I chose its regularization using only five-fold cross-validation within training.

“On the same test rows, regression MAE is 136,279 KZT versus 138,102 for the baseline, only 1.32% better. RMSE is slightly worse and R² is negative. Therefore, the model adds little predictive value. The main limitations are mixed pay periods, sparse signals and sampling bias. Our results show associations in advertisements, but cannot establish the causal return to a degree.”

## Likely questions

**Why a median baseline?** It is simple, uses no vacancy features and minimizes absolute error among constant predictions on training data. A useful model should improve on it on unseen rows.

**Why ridge and log pay?** Ridge limits unstable coefficients for sparse categories. Log pay reduces the influence of very large amounts during fitting. I transformed predictions back to KZT before calculating all evaluation metrics.

**What is alpha?** It controls coefficient shrinkage. I tested five values within training folds and selected 100 by mean validation MAE. I did not tune on test scores.

**Why exactly the same test rows?** Otherwise different amounts and difficulty could explain differences between models. Sharing ID assignments also avoids differences caused by row ordering.

**What does negative R² mean?** On this test set, squared error exceeds that of a constant equal to the test mean. It does not mean “negative accuracy.” MAE remains a separate measure, and the requested median baseline is trained only on training data.

**Did the model beat the baseline?** Slightly on MAE, but not on RMSE or R². The result is mixed. We have not established that the small MAE difference is statistically reliable.

**Does a 400,000 versus 300,000 median prove a degree is worth 100,000 KZT?** No. These are different vacancy groups, not comparable people randomly assigned education. Jobs, regions, experience and pay periods may differ. Unknown education is not a “no degree” group.

**Why is training error higher than test error?** The subsets contain different observations and extremes. Training error need not be lower in every random split. I kept the original split rather than searching for a favorable result.

**What would you improve next?** Validate text labels, recover pay periods, add occupation and employer features, and test the next model on fresh data or an employer/time-based holdout.

**Who created the baseline?** The median baseline is Aibek's assigned comparison. I reproduced it here on a saved proposed split so both models are directly comparable; Aibek can independently verify it using the handoff script.
