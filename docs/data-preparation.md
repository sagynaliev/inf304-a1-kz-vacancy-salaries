# Collection and data preparation

## Pilot verification

Aibek collected two source pilots on 18 November 2026. The field check covers
[50 hh.kz RSS and 50 rabota.kz ads](../reports/preparation/pilot_field_checks.csv).
Both pilots have listed cities and parseable publication dates. The rabota.kz
pilot has 50 experience fields, 50 full descriptions and 45 numeric salary
disclosures. Its structured locality leaves the city label Aksai ambiguous.
The hh.kz RSS pilot has 30 salary disclosures and 50 mapped regions. Its
experience and full-description fields are empty.

[Twenty original rabota.kz descriptions were reviewed individually](../reports/preparation/pilot_text_review.csv)
in the stored order of the [collector snapshot](https://github.com/sagynaliev/inf304-a1-kz-vacancy-salaries/tree/446b4c5e394f72d240789dffe84f49e5e0e0968c).
Three state education requirements and two mention English. The English
evidence includes one advertisement for jobs in Canada and one advertisement
requiring fluency and a bachelor's degree. The Canada ad is excluded from
the Kazakhstan analysis. The review is a small check of what can be read from
the text. Unstated fields remain unknown.

## Official wage benchmark

Use the BNS [2026-Q2 regional wage release](https://stat.gov.kz/en/industries/labor-and-income/stat-wags/publications/514654/).
It reports average monthly nominal wages in KZT per month for April–June 2026.
The [full BNS workbook](https://stat.gov.kz/api/iblock/element/514504/file/en/)
published 1 September 2026 is the backup to the chart workbook. Section `7.`,
cells A7:B26, reproduces all 20 region values after normalizing the region names.
Both workbook snapshots are in [data/regional](../data/regional).
The wage value is a fixed benchmark for a region. This dataset combines ads
from multiple dates and does not estimate a wage series at each publication date.

## Reproduction

At the repository root:

```bash
python -m pip install -r requirements/requirements.txt
python -m scripts.analysis.prepare_vacancies
python -m pytest -q
```

The preparation command reads the [saved archive CSV](../data/processed/rabota_kz_archive.csv)
and the JSON snapshots under `data/raw/rabota_kz/vacancies/`. The [saved sitemap](../data/raw/rabota_kz/sitemap/archive_jobs.xml)
and [collection log summary](../data/processed/rabota_kz_archive_stats.json)
record the inputs and run metadata. Aibek's original pilot CSV and reports
remain available at their original paths. To collect more public rabota.kz
advertisements, use the same rate-limited collector with the archival option:

```bash
python src/collect_vacancies.py --source rabota_kz --include-inactive --limit 1100
```

The archive contains publicly readable advertisements reached through the
sitemap, including expired listings. `active_at_fetch` reflects the source
visibility and expiration fields at capture time. The collector stops at the
requested total and respects access errors. The sample follows sitemap order
and may overrepresent some cities, periods and occupations.

## Cleaning and regional join

1. Trim required text, remove incomplete records and deduplicate source IDs.
2. Check that each remaining ID has its saved JSON snapshot. Exclude ads
   explicitly identified as foreign through the structured country or
   [manual review of workplace evidence](../data/regional/reviewed_foreign_ads.csv).
3. Remove exact reposts from the same source when title, employer, city and
   full description match. Keep distinct descriptions.
4. Normalize publication times to UTC and clear invalid amounts. The salary
   amounts retain the source currency and pay schedule where known. Missing
   salary amounts leave the vacancy in the sample.
5. Join city labels to official regions using the same HeadHunter directory
   as the hh.kz pilot. When a rabota.kz label lacks an exact match, try the
   name without the directory's parenthesized disambiguator if that short
   label identifies only one region. Unmatched or ambiguous labels stay in the output
   with empty regional statistics. The label is the geography supplied by the
   source, which may differ from the actual workplace.

The [data dictionary](data-dictionary.md) describes each output field. The
[cleaning audit](../reports/preparation/cleaning_audit.csv) records row counts
affected at every step. The [unmatched city table](../reports/preparation/unmatched_cities.csv)
lists the labels requiring review. The separate hh.kz disclosure plot is
documented in [Regional salary integration](regional-wages.md).

## Verified result

The archive contains **1,100 distinct advertisements** and one saved source
JSON per ID. One unavailable page returned 404 and was skipped during
collection. Cleaning retained **1,076 rows**. The pipeline removed 16 rows
without descriptions, six with evidence of work abroad and two exact
same-source reposts. Two retained rows had invalid pay amounts cleared.
**1,075 rows matched the wage benchmark across 19 regions.** One row with the
ambiguous label Aksai is listed in the unmatched report.

The [cleaned dataset](../reports/preparation/rabota_kz_clean_with_wages.csv)
contains 959 numeric salary disclosures. Of the 1,076 ads, 1,004 were
published in 2026. Publication dates range from 25 August 2018 to
20 November 2026. The source indicated 79 were active when fetched and
997 were inactive. For analysis restricted to 2026 publications, filter
`published_at` to the 2026 calendar year. For analysis of activity at capture
time, filter `active_at_fetch` separately.

Run the full current test suite with `python -m pytest -q`. Repeated runs from
the same snapshot preserve cleaned values, audit counts and unmatched-city output.

## Final analysis export

`python -m scripts.analysis.prepare_submission` produces `data/clean/vacancies.csv`, with all
1,076 rows, English-labelled analytical fields and `is_generated=False`.
It omits free-text and contact-bearing columns. Its complete field dictionary
is `data/clean/data_dictionary.csv`. Raw and intermediate source evidence still
contains original text and must remain private. This export does not anonymize
source IDs or remove historical files from Git.
