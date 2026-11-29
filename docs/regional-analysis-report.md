# Data preparation and regional analysis

**Alikhan Sagyn · INF304 A1**

## Cleaning and integration

The rabota.kz archive contains 1,100 distinct advertisements. The preparation pipeline removed 16 rows without descriptions, six listings with evidence of a workplace abroad, and two exact reposts. It retained 1,076 records and cleared invalid pay values in two retained rows. The city-to-region join matched 1,075 records across 19 regions. The single unmatched Aksai record remains in the dataset with a blank region. The benchmark is the Bureau of National Statistics' regional average monthly nominal employee wage for April–June 2026, expressed in KZT per month. [Cleaning audit](../reports/preparation/cleaning_audit.csv) · [Official wage source](https://stat.gov.kz/en/industries/labor-and-income/stat-wags/publications/514654/)

## Pay distribution and regional differences

The 918 listings with usable KZT amounts have a median advertised amount of **300,000 KZT**, with the middle half between **215,000 and 450,000 KZT**. For each listing we use the midpoint when both bounds are available and the available bound otherwise. The histogram uses logarithmic bins to show the spread of amounts. [Histogram](../reports/alikhans-analysis/pay_histogram.png)

Among regions with at least 15 KZT listings, Almaty city had the highest sample median (**327,500 KZT**, 436 listings) and Mangystau had the lowest (**200,000 KZT**, 25 listings). Astana city had a median of **325,000 KZT** across 164 listings. Almaty and Astana account for 600 of the 918 KZT observations. The boxplot uses 15 listings as a display threshold and the summary table includes all matched groups. Boxes span the middle 50% and whiskers extend to the last observations within 1.5 interquartile ranges. [Boxplot](../reports/alikhans-analysis/regional_pay_boxplot.png) · [Regional summary](../reports/alikhans-analysis/regional_pay_summary.csv)

These are descriptive results from one platform archive with expired ads and uneven regional coverage. Listings can report monthly, daily, or shift-based pay, and pay periods are often unavailable. The figures compare advertised KZT amounts. The official monthly benchmark provides regional context. Sampling, pay intervals and occupation mix limit the interpretation of the regional differences.

## Regression handoff

The [model input](../reports/alikhans-analysis/model_input.csv) contains 918 unique listings with a positive finite target and no missing target values. The regression target is `advertised_pay_kzt`. Candidate predictors include the region, its fixed wage benchmark, publication year, experience category, and education and English-language signals. Missing text signals are marked `unknown`. A mention of English can require contextual review before it is interpreted as a requirement. Handle a missing region or benchmark within the training pipeline.

Use `vacancy_id` and `published_at` as metadata for joins and split auditing. The export omits the source pay bounds and disclosure flag to avoid leaking the target. Use the same held-out rows as the median baseline and fit encoding and imputation on training rows only. The regression target is an advertised amount in KZT with mixed or unknown pay periods.

Run `python -m scripts.analysis.analyze_regional_pay` from the repository root to regenerate the analytical tables and figures.
