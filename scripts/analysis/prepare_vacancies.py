"""Clean the rabota.kz snapshot and attach official regional wages."""

import argparse
import json
from pathlib import Path

import pandas as pd

from scripts.analysis.regional_analysis import DATA, DATA_ROOT, integrate
from src.storage import CSV_FIELDS

INPUT = DATA_ROOT / "processed" / "rabota_kz_archive.csv"
OUTPUT = Path("reports/preparation")
RAW_PAGES = DATA_ROOT / "raw" / "rabota_kz" / "vacancies"
FOREIGN_AD_REVIEW = DATA / "reviewed_foreign_ads.csv"
IDENTITY = ["source", "vacancy_id"]
REQUIRED_VALUES = [*IDENTITY, "title", "city", "url", "description"]


def prepare(raw, areas, wages, page_metadata):
    audit = []

    def record(step, before, after, updated=0):
        audit.append({
            "step": step,
            "rows_before": before,
            "rows_after": after,
            "rows_removed": before - after,
            "rows_updated": updated,
        })

    fields = list(CSV_FIELDS)
    clean = raw[fields].copy()
    trimmed = clean[REQUIRED_VALUES].apply(lambda column: column.str.strip())
    changed = trimmed.fillna("").ne(clean[REQUIRED_VALUES].fillna("")).any(axis=1)
    clean[REQUIRED_VALUES] = trimmed.replace("", pd.NA)
    record("Trim required text fields", len(raw), len(clean), int(changed.sum()))

    before = len(clean)
    clean = clean.dropna(subset=REQUIRED_VALUES)
    record("Remove rows missing required fields", before, len(clean))

    before = len(clean)
    clean = clean.drop_duplicates(subset=IDENTITY).copy()
    record("Remove repeated source and vacancy IDs", before, len(clean))

    before = len(clean)
    clean = clean.merge(page_metadata, on="vacancy_id", how="left", validate="one_to_one")
    if clean.active_at_fetch.isna().any():
        raise ValueError("A vacancy has no matching source JSON snapshot")
    foreign = ~clean.advertised_country.isin(["", "KZ"])
    reviewed_foreign_ids = pd.read_csv(FOREIGN_AD_REVIEW, dtype="string").vacancy_id
    foreign |= clean.vacancy_id.isin(reviewed_foreign_ids)
    clean = clean.loc[~foreign].copy()
    record("Check snapshot and exclude explicitly foreign jobs", before, len(clean), len(clean))

    before = len(clean)
    same_listing = ["source", "title", "employer", "city", "description"]
    duplicates = clean.duplicated(same_listing) & clean.employer.notna()
    clean = clean.loc[~duplicates].copy()
    record("Remove exact same-source reposts with employer", before, len(clean))

    before = len(clean)
    original_dates = clean.published_at
    date = pd.to_datetime(original_dates, format="mixed", utc=True, errors="coerce")
    clean = clean.loc[date.notna()].copy()
    clean["published_at"] = date.loc[clean.index].map(
        lambda timestamp: timestamp.isoformat().replace("+00:00", "Z")
    )
    changed = clean.published_at.ne(original_dates.loc[clean.index])
    record("Validate and normalize publication date to UTC", before, len(clean), int(changed.sum()))

    before = len(clean)
    salary_fields = ["salary_from", "salary_to"]
    original = clean[salary_fields]
    amounts = original.apply(pd.to_numeric, errors="coerce")
    invalid = original.notna() & ~(amounts.gt(0) & amounts.lt(float("inf")))
    amounts = amounts.mask(invalid)
    reversed_bounds = amounts.salary_from.gt(amounts.salary_to).fillna(False)
    amounts = amounts.mask(reversed_bounds, axis=0)
    clean[salary_fields] = amounts
    changed = invalid.any(axis=1) | reversed_bounds
    record("Clear invalid or reversed salary amounts", before, len(clean), int(changed.sum()))

    merged = integrate(clean, areas, wages, allow_unqualified_cities=True)
    record("Append region, official wage and disclosure flag", len(clean), len(merged), len(merged))
    return merged, pd.DataFrame(audit)


def read_page_metadata(vacancy_ids, directory):
    records = []
    for vacancy_id in vacancy_ids.dropna().unique():
        if len(vacancy_id) != 24 or any(char not in "0123456789abcdef" for char in vacancy_id):
            raise ValueError(f"Invalid rabota.kz ID: {vacancy_id}")
        snapshot = json.loads((directory / f"{vacancy_id}.json").read_text(encoding="utf-8"))
        structured = snapshot["json_ld"]
        job = snapshot["job"]
        location = structured.get("jobLocation") or {}
        address = location.get("address") if isinstance(location, dict) else {}
        country = address.get("addressCountry") if isinstance(address, dict) else None
        if isinstance(country, dict):
            country = country.get("name")
        country_code = str(country or "").strip().upper()
        if country_code in {"KAZ", "KAZAKHSTAN", "КАЗАХСТАН", "ҚАЗАҚСТАН"}:
            country_code = "KZ"
        fetched = pd.to_datetime(snapshot["fetched_at"], utc=True)
        expirations = pd.to_datetime(
            [job.get("expiredAt"), structured.get("validThrough")], utc=True,
            format="mixed", errors="coerce",
        )
        active = job.get("jobVisibility") in (None, "", "published") and not (expirations < fetched).any()
        records.append({
            "vacancy_id": vacancy_id,
            "advertised_country": country_code,
            "active_at_fetch": bool(active),
        })
    return pd.DataFrame(records, columns=["vacancy_id", "advertised_country", "active_at_fetch"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=INPUT)
    parser.add_argument("--raw-pages", type=Path, default=RAW_PAGES)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()

    raw = pd.read_csv(args.input, dtype="string", keep_default_na=False, na_values=[""])
    if not raw.source.eq("rabota_kz").all() or raw.source.isna().any():
        parser.error("Input must be a rabota.kz collector CSV")
    areas = pd.read_csv(DATA / "hh_city_regions.csv", dtype={"area_id": "string"})
    wages = pd.read_csv(DATA / "regional_wages.csv")
    metadata = read_page_metadata(raw.vacancy_id.str.strip(), args.raw_pages)
    merged, audit = prepare(raw, areas, wages, metadata)
    unmatched = (
        merged.loc[merged.region.isna(), "city"]
        .value_counts()
        .rename_axis("city")
        .reset_index(name="vacancies")
    )

    args.output.mkdir(parents=True, exist_ok=True)
    merged.to_csv(args.output / "rabota_kz_clean_with_wages.csv", index=False)
    audit.to_csv(args.output / "cleaning_audit.csv", index=False)
    unmatched.to_csv(args.output / "unmatched_cities.csv", index=False)
    print(audit.to_string(index=False))
    print(f"{len(merged)} clean vacancies, {merged.region.notna().sum()} with a regional wage")


if __name__ == "__main__":
    main()
