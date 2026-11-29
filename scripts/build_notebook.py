"""Build the portable final notebook. Execute with Jupyter/nbclient afterward."""
from pathlib import Path
import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]


def main():
    cells = []
    def md(text):
        cells.append(nbf.v4.new_markdown_cell(text))
    def code(text):
        cells.append(nbf.v4.new_code_cell(text))

    md("""# Is a degree worth it?
## Education, experience and English signals in Kazakhstan vacancy advertisements
**Alikhan Sagyn, Aibek Zharylkassyn and Zhanassyl Bekmurat | INF304 final project**

Research question: how do advertised requirements relate to advertised KZT amounts, and can they improve prediction over a training-median baseline?

This notebook runs offline from the team's saved collection evidence. Install `requirements/requirements-submission.txt`, open `submission/analysis.ipynb`, and run all cells in order. It regenerates the analytical outputs. No synthetic rows are used. The target has mixed or unknown pay periods and is not a standardized monthly salary.

The source text is retained privately in its original language. All authored explanations, analytical labels, displays and the minimized main table are in English.""")
    code("""from pathlib import Path
import json
import subprocess
import sys
import numpy as np
import pandas as pd
from IPython.display import display, Image

ROOT = Path.cwd().resolve()
if ROOT.name == 'submission':
    ROOT = ROOT.parent
if not (ROOT / 'scripts/analysis/prepare_vacancies.py').is_file():
    raise RuntimeError('Start the notebook in the repository root or the submission folder.')
sys.path.insert(0, str(ROOT))
def run_script(name, *args):
    result = subprocess.run([sys.executable, '-m', f'scripts.analysis.{name}', *args], cwd=ROOT,
                            check=True, capture_output=True, text=True, encoding='utf-8')
    print(result.stdout)
""")
    md("""## 1. Collection evidence and the second source
The main data was collected through public rabota.kz sitemap/page scraping. Reading official BNS wage workbooks is the second collection method. The hh.kz RSS pilot provides additional source evidence, not extra rows for the main sample. `collection/collect.py --help` exposes the original collector. A live demonstration requires a fresh policy check and must use a separate output directory.

We show counts and metadata without displaying contact-bearing source descriptions.""")
    code("""raw = pd.read_csv(ROOT / 'data/processed/rabota_kz_archive.csv', dtype={'vacancy_id': 'string'})
snapshots = list((ROOT / 'data/raw/rabota_kz/vacancies').glob('*.json'))
assert len(raw) == raw.vacancy_id.nunique() == 1100
assert set(raw.vacancy_id) <= {p.stem for p in snapshots}
wages = pd.read_csv(ROOT / 'data/regional/regional_wages.csv')
display(pd.DataFrame({'Evidence': ['Main archive', 'Unique main IDs', 'Official wage regions'],
                      'Rows': [len(raw), raw.vacancy_id.nunique(), len(wages)]}))
print('Source JSON snapshots cover every main-archive ID.')
""")
    md("""## 2. Cleaning, joining and the minimized analysis table
The preparation pipeline trims required text, removes incomplete records and duplicates, excludes documented foreign jobs, validates dates and pay bounds, and joins city labels to official regions. Original descriptions are used for source verification and text extraction only. The final analysis export omits free text and contact-bearing columns and marks every row `is_generated=False`.

The working text is not anonymous: the export audit reports contact-pattern counts without printing any contact details. Retain raw and intermediate evidence privately.""")
    code("""run_script('prepare_vacancies')
run_script('analyze_regional_pay')
run_script('regional_analysis')
run_script('analyze_vacancies')
run_script('prepare_submission')
clean = pd.read_csv(ROOT / 'data/clean/vacancies.csv', dtype={'vacancy_id': 'string'})
audit = pd.read_csv(ROOT / 'reports/preparation/cleaning_audit.csv')
assert len(clean) == 1076 and clean.vacancy_id.is_unique
assert clean.region.notna().sum() == 1075
assert not clean.is_generated.any()
display(audit)
display(pd.read_csv(ROOT / 'data/clean/data_dictionary.csv'))
""")
    md("""## 3. Aggregation, reshape and group transformation
The full table supports salary-disclosure analysis. The smaller KZT sample supports amount comparisons. We demonstrate `groupby` with several aggregates, a pivot table and a group `transform`. The ratio to a sample-region median is a descriptive within-sample measure, not a comparison with official monthly earnings.""")
    code("""model = pd.read_csv(ROOT / 'reports/alikhans-analysis/model_input.csv', dtype={'vacancy_id': 'string'})
assert len(model) == 918 and np.isfinite(model.advertised_pay_kzt).all()
regional = model.groupby('region', dropna=False).advertised_pay_kzt.agg(['size', 'median', 'mean'])
group_median = model.groupby('region', dropna=False).advertised_pay_kzt.transform('median')
model['amount_to_sample_region_median'] = model.advertised_pay_kzt / group_median
pivot = model.pivot_table(index='education_signal', columns='experience_id',
                          values='advertised_pay_kzt', aggfunc='median')
display(regional)
display(pivot)
print('Median within-region amount ratio:', float(np.median(model.amount_to_sample_region_median)))
""")
    charts = [
        ("4. Salary disclosure", "reports/aibek-analysis/salary_visibility.png", "959 of 1,076 ads (89.1%) disclose a numerical amount in any currency; 117 remain missing. Only 918 have usable KZT amounts. This bar chart uses the full main table as the denominator."),
        ("5. Publication timing", "reports/aibek-analysis/publication_trend.png", "1,004 ads were published in 2026. Counts peak in June (132) and August (130). November is incomplete. These monthly counts describe archive coverage, not market-wide labour demand."),
        ("6. Distribution of advertised amounts", "reports/alikhans-analysis/pay_histogram.png", "The 918 KZT amounts have median 300,000 KZT and an interquartile range of 215,000 to 450,000 KZT. Logarithmic bins reveal the large spread. Mixed pay periods prevent a monthly-salary interpretation."),
        ("7. Regional variation", "reports/alikhans-analysis/regional_pay_boxplot.png", "Among regions with at least 15 observations, Almaty city has the highest median (327,500 KZT) and Mangystau the lowest (200,000 KZT). Almaty and Astana account for 600 of 918 KZT observations."),
        ("8. Experience and English signals", "reports/zhanassyl-analysis/experience_pay_scatter.png", "Experience-group medians rise from 300,000 KZT in the no-experience and 1-3-year groups to 395,500 KZT for 3-6 years and 437,500 KZT above six years. Points overlap widely. Horizontal jitter is for visibility only."),
        ("9. Education and experience together", "reports/zhanassyl-analysis/education_experience_heatmap.png", "The higher-education group has median 400,000 KZT, compared with 300,000 KZT for unknown education. Counts expose sparse cells. Unknown is not a no-degree group, and the heatmap does not estimate causal premiums."),
    ]
    md("""## Time-series operations
Publication timestamps are parsed as UTC, resampled to calendar-month starts, and supplemented with a trailing three-month average. The rolling average smooths sample coverage only. Zero months remain explicit.""")
    code("""dates = pd.to_datetime(clean.published_at, format='mixed', utc=True)
monthly = pd.Series(1, index=pd.DatetimeIndex(dates)).resample('MS').sum().to_frame('vacancies')
monthly['three_month_mean'] = monthly.vacancies.rolling(3, min_periods=3).mean()
assert monthly.vacancies.sum() == len(clean)
display(monthly.loc['2026-01':'2026-11'])
""")
    md("""## 10. Regression and shared baseline
The model uses experience, education, English, region and publication year. A ridge model fits `log(1 + advertised_pay_kzt)` and converts predictions back to KZT. Alpha is selected from 0.1, 1, 10, 100 and 1000 using five training-only folds scored by KZT MAE. Encoding, imputation and scaling are fitted inside those folds.

The committed Aibek split assigns 734 rows to training and 184 to test. The baseline median comes from training only. No test-based model or split selection occurs in this notebook.""")
    code("""run_script('salary_regression')
run_script('evaluate_baseline', '--model-predictions',
           'reports/zhanassyl-analysis/model_test_predictions.csv', '--model-name', 'log_ridge')
metrics = pd.read_csv(ROOT / 'reports/zhanassyl-analysis/metrics.csv')
display(metrics)
display(pd.read_csv(ROOT / 'reports/zhanassyl-analysis/training_cv.csv'))
run_script('evaluate_employer_holdout')
""")
    for title, path, finding in charts:
        md(f"## Chart {title}\n\n{finding}")
        code(f"display(Image(filename=str(ROOT / '{path}'))) ")
    md("""## 11. Independent integration checks
We join predictions by ID, verify identical split assignments, and independently recalculate every train/test metric. This catches inconsistent merges between team members, even when scripts complete without errors.""")
    code("""from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
aibek = pd.read_csv(ROOT / 'reports/aibek-analysis/baseline_split.csv')
shared = pd.read_csv(ROOT / 'reports/zhanassyl-analysis/shared_split.csv')
pd.testing.assert_frame_equal(aibek.sort_values('vacancy_id').reset_index(drop=True), shared)
joined = model.merge(aibek, on='vacancy_id', validate='one_to_one')
saved = pd.read_csv(ROOT / 'reports/zhanassyl-analysis/predictions.csv')
joined = joined.merge(saved.drop(columns='advertised_pay_kzt'), on=['vacancy_id', 'split'], validate='one_to_one')
train_median = joined.loc[joined['split'].eq('train'), 'advertised_pay_kzt'].median()
assert (joined.median_baseline_prediction_kzt == train_median).all()
assert joined['split'].value_counts().to_dict() == {'train': 734, 'test': 184}
for row in metrics.itertuples():
    part = joined[joined['split'].eq(row.split)]
    actual, predicted = part.advertised_pay_kzt, part[row.model + '_prediction_kzt']
    np.testing.assert_allclose([mean_absolute_error(actual, predicted),
        np.sqrt(mean_squared_error(actual, predicted)), r2_score(actual, predicted)],
        [row.mae_kzt, row.rmse_kzt, row.r2], rtol=1e-9)
comparison = pd.read_csv(ROOT / 'reports/aibek-analysis/model_comparison.csv')
display(comparison)
print('All four metric rows independently verified. No train/test ID overlap.')
""")
    md("""## 12. Answer, ethics and limitations
The model modestly improves MAE and RMSE over the training median on the shared split; both R-squared values remain negative. Detected higher education and English mentions have higher sample medians, but those comparisons are confounded by occupations, locations, experience and pay periods. The dataset cannot establish the causal financial return to a degree. One pair of ads on the committed split shares the same employer, title and description. The supplementary employer holdout shows a smaller MAE gain, slightly higher RMSE for ridge, and negative R-squared for both models. The two evaluations use different test sets.

The main sample is a sitemap convenience archive, not a representative labour-market survey. Missing pay and sparse requirement signals introduce selection and measurement limitations. The official BNS monthly wage is regional context, not a unit-compatible substitute for each advertisement's unknown pay period. No synthetic observations were added.

Privacy: use the minimized table for analysis and keep the raw/intermediate evidence restricted. Stable vacancy IDs remain linkable. Before live collection, the team must recheck the site's policies; a historical policy-check claim is not independently evidenced by the repository.

AI assistance: OpenAI Codex assisted with code, tests, model evaluation, language editing, integration checks and preparation of this notebook and the submission files. The numerical results were computed from the saved source data. The team should review the outputs and contribution descriptions before the defense.

## References and team contribution
- BNS, *Number and wages of employees, II quarter of 2026*: https://stat.gov.kz/en/industries/labor-and-income/stat-wags/publications/514654/
- Source collection: `collection/README.md`, saved raw evidence and `docs/data-preparation.md`.
- Model implementation: `salary_regression.py` and https://scikit-learn.org/stable/common_pitfalls.html
- Data dictionary: `data/clean/data_dictionary.csv` and `docs/data-dictionary.md`.

Aibek: collection/QA, disclosure and publication analyses, median baseline. Alikhan: cleaning, regional integration, histogram/boxplot and model-input preparation. Zhanassyl: requirement analysis, scatter/heatmap, regression and comparison. Final report preparation and integration used AI assistance and require all three members' review. The contribution table appears on page 12 of the report.""")
    nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}, "language_info": {"name": "python", "version": "3"}})
    nbf.write(nb, ROOT / "submission/analysis.ipynb")
    print(f"Built analysis.ipynb with {len(cells)} cells")


if __name__ == "__main__":
    main()
