# inf304-a1-kz-vacancy-salaries
INF304 Final Project (A1) — Is a degree worth it? An analysis of advertised salaries in Kazakhstan by education, experience, and English-language requirements.

## Regional salary integration

```sh
python -m pip install -r requirements.txt
python regional_analysis.py
python -m unittest discover -s tests -v
```

The run writes the [merged pilot](reports/regional/vacancies_with_regional_wages.csv),
[disclosure counts and shares](reports/regional/salary_disclosure_by_region.csv) and
[chart](reports/regional/salary_disclosure_by_region.png) to `reports/regional/`.

To use a different pilot, pass `--pilot path/to/pilot.csv --output path/to/results`.
The CSV needs one row per vacancy with `vacancy_id`, hh.kz `area_id`,
`salary_from` and `salary_to`. Leave unspecified amounts blank. Extra vacancy
columns are carried through the merge.

### Sources and methods

- **Official wages.** Kazakhstan's Bureau of National Statistics publishes
  average monthly nominal employee wages in tenge. The reference is **April–June
  2026 (2026-Q2), KZT per month**, from the release *Number and wages of
  employees in the Republic of Kazakhstan (II quarter of 2026)*. It excludes
  small enterprises engaged in entrepreneurial activity as described in the
  release methodology. The downloaded workbook is archived in
  `data/regional/bns_wages_2026_q2.xlsx`. The CSV copies columns A and B from
  rows 4–23 of worksheet `исх`, normalizing whitespace in region names and
  adding the period and unit. It covers 17 oblasts and three cities of republican
  significance. This fixed historical benchmark accompanies the November
  vacancies as context. [BNS release](https://stat.gov.kz/en/industries/labor-and-income/stat-wags/publications/514654/)
  · [Regional workbook](https://stat.gov.kz/upload/iblock/704/b46oj71c4x39qcn54hkzw0ulmduonkf7/%D0%A0%D0%B8%D1%81%D1%83%D0%BD%D0%BE%D0%BA%20%E2%84%962%20%D0%B0%D0%BD%D0%B3%D0%BB.xlsx)
- **City mapping.** `data/regional/hh_city_regions.csv` flattens Kazakhstan's
  hh.kz area directory as retrieved on 21 November 2026 (Almaty time).
  Each area's top-level ancestor supplies its region. Top-level oblasts and
  Almaty, Astana and Shymkent also have their own rows. The `city` label is the
  published HeadHunter area name. The 20 top-level IDs are matched to the BNS
  workbook names. The merge uses the vacancy's listed area ID, which can
  differ from its street address or precise work location.
  [HeadHunter area directory](https://api.hh.ru/areas/40?host=hh.kz)
- **Pilot.** The repository branches contained only the project README at
  implementation time. `data/regional/hh_public_pilot.csv` is an independent
  convenience sample retrieved on 21 November 2026 (Almaty time) from hh.kz
  Kazakhstan search results sorted by publication time. It contains the 20
  visible cards from each of pages 0–4, with 100 unique vacancy IDs.
  Vacancy IDs from card links select corresponding records in the page's
  embedded search data. The CSV keeps only IDs, listed areas, publication
  timestamps, compensation fields and the zero-based source page. Search
  results change over time, so the committed CSV is the input for reproducing
  this run. [Public search](https://hh.kz/search/vacancy?area=40&order_by=publication_time)
- **Analysis.** A left join keeps each vacancy, with official wage, period and
  unit attached by region. Unmapped rows remain in the merged CSV and are
  counted separately. A vacancy discloses salary if either bound is present,
  regardless of currency or pay period. Each plotted denominator is the total
  number of mapped pilot vacancies in that region. Regions with no sampled
  vacancies are absent. Small denominators and the concentration of listings
  in Almaty and Astana limit comparisons across the country.
