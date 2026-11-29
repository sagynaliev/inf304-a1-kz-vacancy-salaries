"""Export a minimized English-labelled main table for analysis and submission.

Original source text remains in the private collection evidence. This export
does not claim to anonymize the repository or its Git history.
"""
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd

from scripts.analysis.analyze_regional_pay import EDUCATION

ROOT = Path(__file__).resolve().parents[2]
FIELDS = {
    "vacancy_id": ("text", "identifier", "rabota.kz", "Stable advertisement ID; linkable to the original source, not anonymous."),
    "source": ("category", "none", "collector", "Source platform, rabota_kz."),
    "published_at": ("timestamp", "UTC", "rabota.kz", "Normalized publication timestamp."),
    "publication_year": ("integer", "year", "derived", "Calendar year from the UTC publication timestamp."),
    "region": ("category", "none", "HH directory and BNS", "Matched official region; blank for ambiguous Aksai."),
    "avg_monthly_wage_kzt": ("number", "KZT/month", "BNS 2026-Q2", "Fixed regional average monthly nominal wage; not the model target."),
    "wage_period": ("category", "quarter", "BNS", "2026-Q2 where the regional join succeeds."),
    "salary_from": ("number", "source currency", "rabota.kz", "Valid lower pay bound; blank when unavailable."),
    "salary_to": ("number", "source currency", "rabota.kz", "Valid upper pay bound; blank when unavailable."),
    "currency": ("category", "currency code", "rabota.kz", "KZT, USD, EUR or RUB; blank without a known currency."),
    "salary_disclosed": ("boolean", "none", "derived", "At least one valid numerical bound in any currency."),
    "advertised_pay_kzt": ("number", "KZT amount", "derived", "Mean of available bounds for KZT only; blank otherwise. Pay periods are mixed or unknown."),
    "experience_id": ("category", "none", "rabota.kz", "Experience category; noMatter is separate from noExperience."),
    "education_signal": ("category", "none", "text heuristic", "English education label; unknown means no detected signal."),
    "english_signal": ("category", "none", "text heuristic", "mentioned, explicitly_not_required or unknown; a mention need not be a requirement."),
    "active_at_fetch": ("boolean", "none", "source snapshot", "Source visibility and expiration indicated activity at collection time."),
    "is_generated": ("boolean", "none", "collection provenance", "False for every row; no synthetic observations were added."),
}
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE = re.compile(r"(?<!\d)(?:\+7|8)[\s(.-]*\d{3}[\s).-]*\d{3}[\s.-]*\d{2}[\s.-]*\d{2}(?!\d)")


def minimized_table(data):
    table = data.copy()
    table["publication_year"] = pd.to_datetime(table.published_at, format="mixed", utc=True).dt.year
    pay = table[["salary_from", "salary_to"]].mean(axis=1)
    table["advertised_pay_kzt"] = pay.where(table.currency.eq("KZT") & pay.gt(0) & np.isfinite(pay))
    table["education_signal"] = table.education_level.map(EDUCATION).fillna("unknown")
    table["english_signal"] = table.english_mentioned.map({True: "mentioned", False: "explicitly_not_required"}).fillna("unknown")
    table["is_generated"] = False
    return table[list(FIELDS)]


def main():
    data = pd.read_csv(ROOT / "reports/preparation/rabota_kz_clean_with_wages.csv", dtype={"vacancy_id": "string"})
    table = minimized_table(data)
    destination = ROOT / "data/clean"
    destination.mkdir(parents=True, exist_ok=True)
    table.to_csv(destination / "vacancies.csv", index=False)
    dictionary = pd.DataFrame([{"field": field, "type": item[0], "unit": item[1], "source": item[2], "definition": item[3]} for field, item in FIELDS.items()])
    dictionary.to_csv(destination / "data_dictionary.csv", index=False)
    description = data.description.fillna("")
    audit = {"rows": len(table), "generated_rows": int(table.is_generated.sum()),
             "model_rows": int(table.advertised_pay_kzt.notna().sum()),
             "working_description_rows_with_email_pattern": int(description.str.contains(EMAIL).sum()),
             "working_description_rows_with_phone_pattern": int(description.str.contains(PHONE).sum()),
             "removed_columns": sorted(set(data.columns) - set(table.columns)),
             "privacy_scope": "Analysis export excludes free text, employer, city, URL and contact fields. Raw and intermediate evidence remains private and is not anonymized."}
    (destination / "export_audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    print(f"Exported {len(table)} rows, {table.advertised_pay_kzt.notna().sum()} KZT targets, no synthetic rows.")


if __name__ == "__main__":
    main()
