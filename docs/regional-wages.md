## Regional salary integration

```sh
python -m pip install -r requirements/requirements.txt
python -m scripts.analysis.regional_analysis
python -m pytest -q
```

Run from the repository root. The default input is Aibek's committed hh.kz RSS pilot.
The run writes the [merged pilot](../reports/regional/vacancies_with_regional_wages.csv),
[disclosure counts and shares](../reports/regional/salary_disclosure_by_region.csv) and
[chart](../reports/regional/salary_disclosure_by_region.png) to `reports/regional/`.

To use a different pilot, pass `--pilot path/to/pilot.csv --output path/to/results`.
The hh.kz CSV needs one row per vacancy with `vacancy_id`, `area_id`,
`salary_from` and `salary_to`. Leave unspecified amounts blank. For rows with
blank area IDs, include the published `city` label. Extra vacancy columns are
carried through the merge.

### Sources and methods

- **Official wages.** Kazakhstan's Bureau of National Statistics publishes
  average monthly nominal employee wages in tenge. The reference is **April–June
  2026 (2026-Q2), KZT per month**, from the release *Number and wages of
  employees in the Republic of Kazakhstan (II quarter of 2026)*. It excludes
  small enterprises engaged in entrepreneurial activity as described in the
  release methodology. The downloaded workbook is archived in
  `data/regional/bns_wages_2026_q2.xlsx`. The CSV copies columns A and B from
  rows 4–23 of the first worksheet, normalizing whitespace in region names and
  adding the period and unit. It covers 17 oblasts and three cities of republican
  significance. This fixed historical benchmark accompanies the November
  vacancies as context. [BNS release](https://stat.gov.kz/en/industries/labor-and-income/stat-wags/publications/514654/)
  · [Regional workbook](https://stat.gov.kz/upload/iblock/704/b46oj71c4x39qcn54hkzw0ulmduonkf7/%D0%A0%D0%B8%D1%81%D1%83%D0%BD%D0%BE%D0%BA%20%E2%84%962%20%D0%B0%D0%BD%D0%B3%D0%BB.xlsx)
- **City mapping.** `data/regional/hh_city_regions.csv` flattens Kazakhstan's
  hh.kz area directory as retrieved on 21 November 2026 (Almaty time).
  Each area's top-level ancestor supplies its region. Top-level oblasts and
  Almaty, Astana and Shymkent also have their own rows. The `city` label is the
  published HeadHunter area name. The 20 top-level IDs are matched to the BNS
  workbook names. The join first uses the listed hh.kz area ID. For blank
  IDs it uses an exact city-label match after trimming surrounding whitespace
  and ignoring case. Labels linked to multiple regions stay unmatched, as do
  unrecognized nonblank IDs. Almaty city and Almaty oblast are separate.
  [HeadHunter area directory](https://api.hh.ru/areas/40?host=hh.kz)
- **Pilot.** Aibek's collector archived 50 hh.kz RSS vacancies on
  **18 November 2026**. The ads were posted 16–18 November and sampled from 15
  search queries. The RSS input has city names and blank area IDs throughout.
  The collector also includes a separate rabota.kz pilot. The regional chart
  reports the hh.kz RSS sample. The earlier `hh_public_pilot.csv` snapshot remains
  available through `--pilot`. [Collector snapshot](https://github.com/sagynaliev/inf304-a1-kz-vacancy-salaries/blob/446b4c5e394f72d240789dffe84f49e5e0e0968c/data/processed/vacancies.csv)
- **Analysis.** A left join keeps each vacancy, with official wage, period and
  unit attached by region. Unmapped rows remain in the merged CSV and are
  counted separately. A vacancy discloses salary if either bound is present,
  regardless of currency or pay period. Each plotted denominator is the total
  number of mapped pilot vacancies in that region. Regions with no sampled
  vacancies are absent. Small denominators and the concentration of listings
  in Almaty and Astana limit comparisons across the country.

### Pilot validation

- All 50 unique vacancy IDs and their original row order are preserved.
  All 50 match an official wage across 12 regions. There are zero unmatched locations.
- 30 of 50 vacancies disclose salary (60%), matching the collector's statistics.
  Almaty city has 12 of 24, Astana city 6 of 10 and Shymkent city 3 of 4.
- The joins enforce unique lookup keys. The tests check the archived official
  workbook against all 20 wage values and verify the real pilot counts.
