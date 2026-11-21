# INF304 A1 — Is a Degree Worth It?

This INF304 final project studies how education, work experience, and English-language requirements relate to advertised pay in Kazakhstan. It combines vacancy listings with official regional wage statistics.

## Team

- Alikhan Sagyn
- Aibek Zharylkassyn
- Zhanassyl Bekmurat

## Data sources

- **rabota.kz** supplies the main vacancy dataset. The saved archive contains 1,100 distinct advertisements with source snapshots.
- **hh.kz** supplies a 50-listing RSS pilot used to compare salary disclosure across regions.
- **Kazakhstan Bureau of National Statistics** supplies average monthly nominal wages for April–June 2026, measured in KZT per month. The reference workbook and its backup cover 20 regions. [Official release](https://stat.gov.kz/en/industries/labor-and-income/stat-wags/publications/514654/)

## Completed stages

| Stage | Result |
|---|---|
| **17–18 November** | Checked two 50-listing pilots and manually reviewed 20 descriptions for education and English-language requirements. Verified the regional wage figures against the backup workbook. |
| **19–20 November** | Collected 1,100 distinct rabota.kz listings and saved their source records, sitemap, and collection statistics. |
| **21–22 November** | Retained 1,076 rows after cleaning. Joined 1,075 to official wages across 19 regions. One listing labeled Aksai remains unmatched because the city name is ambiguous. |

The cleaned dataset includes historical advertisements. Of the 1,076 listings, 1,004 were published in 2026 and 79 were active when collected. The official wage figure provides regional context using a fixed reference quarter.

## Run locally

From the repository root, install the dependencies, regenerate both analyses from the saved inputs, and run the tests.

```sh
python -m pip install -r requirements.txt
python prepare_vacancies.py
python regional_analysis.py
python -m pytest -q
```

## Results and documentation

| Resource | Contents |
|---|---|
| [Cleaned vacancy dataset](reports/preparation/rabota_kz_clean_with_wages.csv) | rabota.kz listings with official regional wages attached where available |
| [Cleaning audit](reports/preparation/cleaning_audit.csv) | Rows updated or removed at each step |
| [Salary disclosure chart](reports/regional/salary_disclosure_by_region.png) | Share of hh.kz pilot listings that advertise pay, by region |
| [Data dictionary](docs/data-dictionary.md) | Field definitions, types, units, and missing values |
| [Data preparation](docs/data-preparation.md) | Pilot checks, collection method, cleaning rules, and source workbooks |
| [Regional wage integration](docs/regional-wages.md) | City matching, wage benchmark, and disclosure methodology |
