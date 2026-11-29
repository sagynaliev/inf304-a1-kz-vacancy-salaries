# Collection evidence and demonstration

The implementation lives in `src/collect_vacancies.py`, `src/rabota_kz.py`, `src/hh_api.py`, `src/hh_rss.py`, `src/requirements.py` and `src/storage.py`. `collection/collect.py` delegates to that same implementation.

Run from the repository root:

```sh
python collection/collect.py --help
```

The submitted notebook reproduces analysis offline from saved evidence. The original main archive has 1,100 distinct source IDs, with JSON snapshots under `data/raw/rabota_kz/vacancies/` and its saved sitemap under `data/raw/rabota_kz/sitemap/`. The second collection method is reading official BNS workbook files from `data/regional/`. The separate hh.kz RSS pilot is additional source evidence.

Before any live network demonstration, the team must recheck the current site's terms and robots.txt and retain that dated evidence. A current automated robots.txt fetch was unavailable during the final audit, and the repository has no historical policy snapshot. Do not describe this audit as verification of historical permission. The HTTP client enforces a default interval of one second, identifies itself, and stops on access errors.

If access is permitted, a small demonstration can be run into a new directory so it cannot change the submitted archive:

```sh
python collection/collect.py --source rabota_kz --include-inactive --limit 2 --data-dir demo-data
```

Do not commit demo data or credentials. Original snapshots and intermediate descriptions can contain contact details. Keep those files private and share source evidence only through the course's restricted submission channel. Use `data/clean/vacancies.csv` for the analysis table; it excludes free text and contact-bearing columns but retains source IDs for reproducibility.
