# Aibek's defence slides — 3 slides

## Slide 1 — How we collected the vacancies

**Title:** From public job pages to a 1,076-row dataset

- **rabota.kz** was the main source: public sitemap → 7,459 candidate URLs → **1,100 saved advertisements**.
- Cleaning kept **1,076** advertisements after removing missing descriptions, foreign jobs and exact reposts.
- **hh.kz RSS** supplied a separate **50-advertisement pilot**; rabota.kz supplied another **50-advertisement pilot**.
- Collection was rate-limited, identified itself, used only public pages, and did not bypass login, CAPTCHA or résumés.
- Enbek.kz was rejected because its terms and `robots.txt` prohibit automatic access.

**Speaker notes (30–40 seconds):** “My part started with collection. I used the public rabota.kz sitemap and public vacancy pages, saved the source pages, and kept 1,100 distinct advertisements. After cleaning we have 1,076 rows. I also checked two 50-advertisement pilots: one from hh.kz RSS and one from rabota.kz. I did not scrape Enbek because its rules do not allow it.”

---

## Slide 2 — What the data shows

**Title:** Salary visibility and publication dates

- **89.1%** of cleaned vacancies show a salary: **959 of 1,076**. **117 (10.9%)** do not.
- **918 of 959** disclosed salaries are in KZT (**95.7%**). The other 41 are USD, EUR or RUB and are not converted.
- **93.3%** of advertisements were published in 2026. Monthly counts peak in **June (132)** and **August (130)**.
- The monthly line describes **archive coverage**, not market demand: older and expired ads are unevenly represented.
- Education is known for **11.3%** of rows and English for **6.9%**. Missing text is **unknown**, not “not required”.

**Visuals:** `reports/aibek-analysis/salary_visibility.png` and `reports/aibek-analysis/publication_trend.png`.

**Speaker notes (40–50 seconds):** “Almost nine out of ten ads show some salary, but only 918 are in KZT and can be compared. The date chart looks like a trend, but it is not a market trend: it shows what the sitemap archive contains, and November is incomplete. Also, most ads do not state education or English requirements. We must treat that as unknown, not as proof that those requirements do not matter.”

---

## Slide 3 — How we checked the data and the model

**Title:** Quality checks and a fair baseline

- **1,076 unique** `(source, vacancy_id)` keys, **0 duplicates**, **0 missing dates**, **0 missing descriptions**.
- Currency is consistent inside the KZT subset, but **pay period is not normalized**: 873 of 1,076 ads have no period cue, and 14 model targets are below 10,000 KZT.
- Median baseline: predicts **300,000 KZT**; test **MAE = 187,512 KZT**, RMSE = 306,218 KZT, R² = −0.069.
- Leakage checks passed: the fixed split has **0 overlapping IDs**, and the baseline uses the training target only.
- Regression comparison is **blocked** until Zhanassyl exports predictions for the same 184 test IDs; the comparison script is ready.

**Speaker notes (40–50 seconds):** “I checked identity, missing values, currencies and dates. The main limitation is pay period: the source does not give us a monthly period for every ad, so the model predicts advertised amounts, not monthly salaries. I built a median baseline on a fixed train/test split. It has an MAE of about 187,500 tenge. Any regression must beat that number on the same test rows. We could not compare yet because the regression predictions are not in the repository. The interface is ready, so this is the next step.”

---

## One-sentence takeaway

The dataset is large enough for descriptive analysis and a baseline, but it is a convenience sample of public advertisements, and pay-period differences must be fixed before we interpret the regression as a monthly salary model.
