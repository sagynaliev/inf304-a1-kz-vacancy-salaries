# Shared evaluation handoff for Aibek

The proposed split is `reports/zhanassyl-analysis/shared_split.csv`: 734 train and 184 test IDs. It uses the 918-row `reports/alikhans-analysis/model_input.csv`, sorted by vacancy ID before an 80/20 split with seed 42. This was prepared while your existing split was unavailable; please adopt these IDs or supply yours and rerun both models together. A seed alone is insufficient if row ordering differs.

The saved median baseline was reproduced in Zhanassyl's pipeline for comparison. It is not a claim that Aibek has already reviewed or approved these results.

Use MAE as the primary metric and also report RMSE and R². Never calculate the baseline median from all rows or from test rows. Keep the full 1,076-row cleaned table for salary-disclosure and publication analyses; the 918-row modelling subset excludes listings without usable KZT pay.

Independent baseline check, runnable from the repository root:

```python
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

data = pd.read_csv("reports/alikhans-analysis/model_input.csv")
split = pd.read_csv("reports/zhanassyl-analysis/shared_split.csv")
assert data.vacancy_id.is_unique and split.vacancy_id.is_unique
assert set(data.vacancy_id) == set(split.vacancy_id)
assert set(split["split"]) == {"train", "test"}
data = data.merge(split, on="vacancy_id", validate="one_to_one")
train = data.loc[data["split"].eq("train"), "advertised_pay_kzt"]
test = data.loc[data["split"].eq("test"), "advertised_pay_kzt"]
prediction = np.full(len(test), train.median())
print("Train/test:", len(train), len(test))
print("Median:", train.median())
print("MAE:", mean_absolute_error(test, prediction))
print("RMSE:", np.sqrt(mean_squared_error(test, prediction)))
print("R2:", r2_score(test, prediction))
```

Expected values: median **306,250**, test MAE **138,101.698370**, RMSE **194,146.046151**, R² **−0.027400**. The regression predictions for the same rows are in `reports/zhanassyl-analysis/predictions.csv`. Values may differ in the final decimals across numerical-library versions.
