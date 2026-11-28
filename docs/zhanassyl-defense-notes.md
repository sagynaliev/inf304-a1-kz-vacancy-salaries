# Zhanassyl's presentation and defense notes

## Suggested two-minute explanation

“I used the 918 cleaned advertisements with usable KZT amounts that Alikhan prepared. My part examines education, experience and English signals, then compares a regression model with a median baseline.

“The scatter plot shows large differences within every experience category. The median rises from 300,000 KZT in the no-experience and 1–3-year groups to 395,500 KZT for 3–6 years and 437,500 KZT above six years. The heatmap shows education and experience together, with counts so small groups are visible.

“Higher-education signals and English mentions have higher sample medians than unknown signals. However, 90% of education signals and 95.5% of English signals are unknown. A missing mention does not prove that the requirement is absent.

“For prediction, I used Aibek's saved split of 734 training and 184 test rows. The baseline always predicts the training median, 300,000 KZT. My model uses ridge regression on log pay, with categorical encoding and publication year. I chose its regularization using only five-fold cross-validation within training.

“On the same test rows, regression MAE is 179,867 KZT versus 187,512 for the baseline, 4.08% better. RMSE also improves slightly, but R² is negative. Therefore, the model adds limited predictive value. The main limitations are mixed pay periods, sparse signals and sampling bias. Our results show associations in advertisements, but cannot establish the causal return to a degree.”

## Likely questions

**Why a median baseline?** It is simple, uses no vacancy features and minimizes absolute error among constant predictions on training data. A useful model should improve on it on unseen rows.

**Why ridge and log pay?** Ridge limits unstable coefficients for sparse categories. Log pay reduces the influence of very large amounts during fitting. I transformed predictions back to KZT before calculating all evaluation metrics.

**What is alpha?** It controls coefficient shrinkage. I tested five values within training folds and selected 100 by mean validation MAE. I did not tune on test scores.

**Why exactly the same test rows?** Otherwise different amounts and difficulty could explain differences between models. Sharing ID assignments also avoids differences caused by row ordering.

**What does negative R² mean?** On this test set, squared error exceeds that of a constant equal to the test mean. It does not mean “negative accuracy.” MAE remains a separate measure, and the requested median baseline is trained only on training data.

**Did the model beat the baseline?** Modestly on MAE and RMSE, but R² remains negative. We have not established that the difference is statistically reliable.

**Does a 400,000 versus 300,000 median prove a degree is worth 100,000 KZT?** No. These are different vacancy groups, not comparable people randomly assigned education. Jobs, regions, experience and pay periods may differ. Unknown education is not a “no degree” group.

**Why do train and test errors differ?** The subsets contain different observations and extremes. I used Aibek's saved split rather than searching for a favorable result.

**What would you improve next?** Validate text labels, recover pay periods, add occupation and employer features, and test the next model on fresh data or an employer/time-based holdout.

**Who created the baseline?** Aibek created the median baseline and committed the ID split. I fitted the regression on that same split; his comparison script independently checks the model's test predictions.
