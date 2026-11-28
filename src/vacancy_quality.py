"""Data-quality checks for the cleaned rabota.kz vacancy archive.

The module keeps the checks explicit and reusable:

* identity is ``(source, vacancy_id)``;
* a numeric salary counts as disclosed even when its currency or pay period
  is unknown;
* only KZT amounts are used for pay-level analysis;
* an empty education or English field means *unknown*, never "not required".
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Tuple

import pandas as pd

IDENTITY = ["source", "vacancy_id"]
TEXT_FIELDS = ["title", "city", "url", "description"]
DATE_FIELD = "published_at"

# Order matters: a text such as "300 000 в месяц, смены" describes a monthly
# salary, so the monthly cue is checked before the shift cue.
PAY_PERIOD_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("monthly", re.compile(r"(?:в|за)\s+месяц|ежемесячн|per\s+month|monthly", re.I)),
    ("weekly", re.compile(r"(?:в|за)\s+недел|per\s+week|weekly", re.I)),
    ("shift", re.compile(r"(?:в|за)\s+смен|per\s+shift", re.I)),
    ("daily", re.compile(r"(?:в|за)\s+(?:день|сутки)(?!\s+рождения)|per\s+day|daily", re.I)),
    ("hourly", re.compile(r"(?:в|за)\s+час|/\s*час|per\s+hour|hourly", re.I)),
)


def load_clean_vacancies(path: str | Path) -> pd.DataFrame:
    """Read the cleaned CSV while preserving source identifiers as text."""
    return pd.read_csv(path, dtype={"vacancy_id": "string", "source": "string"})


def _text(value: Any) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return str(value)


def _sentence_with_match(text: str, pattern: re.Pattern[str]) -> Optional[str]:
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        if pattern.search(sentence):
            return re.sub(r"\s+", " ", sentence).strip()[:240]
    return None


def infer_pay_period(text: Optional[str]) -> Tuple[str, Optional[str]]:
    """Infer a pay-period cue from free text.

    The source does not provide a structured pay-period field. This helper is
    therefore a *heuristic audit aid*, not a conversion rule. It returns
    ``("unknown", None)`` when no cue is present.
    """
    cleaned = _text(text)
    if not cleaned.strip():
        return "unknown", None
    for label, pattern in PAY_PERIOD_PATTERNS:
        evidence = _sentence_with_match(cleaned, pattern)
        if evidence is not None:
            return label, evidence
    return "unknown", None


def duplicate_rows(df: pd.DataFrame) -> int:
    """Number of extra rows that repeat an existing ``(source, vacancy_id)``."""
    missing = [column for column in IDENTITY if column not in df.columns]
    if missing:
        raise ValueError(f"Missing identity columns: {', '.join(missing)}")
    return int(df.duplicated(IDENTITY).sum())


def missing_summary(df: pd.DataFrame, fields: Iterable[str]) -> pd.DataFrame:
    """Count blank and missing values for the requested fields."""
    rows = []
    total = len(df)
    for field in fields:
        if field not in df.columns:
            raise ValueError(f"Missing column: {field}")
        series = df[field]
        blank = series.isna()
        if series.dtype == object or pd.api.types.is_string_dtype(series):
            blank = blank | series.astype("string").str.strip().eq("").fillna(False)
        count = int(blank.sum())
        rows.append({
            "field": field,
            "missing": count,
            "total": total,
            "missing_share": count / total if total else 0.0,
        })
    return pd.DataFrame(rows)


def numeric_salary_mask(df: pd.DataFrame) -> pd.Series:
    """True when at least one salary bound is a positive finite number."""
    amount = df[["salary_from", "salary_to"]].apply(pd.to_numeric, errors="coerce")
    positive = amount.gt(0) & amount.lt(float("inf"))
    return positive.any(axis=1).fillna(False).astype(bool)


def currency_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Count disclosed salaries by source currency."""
    disclosed = numeric_salary_mask(df)
    currency = df.loc[disclosed, "currency"].fillna("(blank)").astype(str).str.upper()
    currency = currency.replace({"NAN": "(blank)", "": "(blank)"})
    counts = currency.value_counts(dropna=False)
    table = counts.rename_axis("currency").reset_index(name="vacancies")
    table["share_of_disclosed"] = table.vacancies / int(disclosed.sum())
    return table.sort_values(["vacancies", "currency"], ascending=[False, True]).reset_index(drop=True)


def add_quality_flags(df: pd.DataFrame) -> pd.DataFrame:
    """Return one row per vacancy with transparent analysis flags.

    The flags are additive: the input frame is not modified and no rows are
    removed. This makes the downstream sample sizes auditable.
    """
    amount = df[["salary_from", "salary_to"]].apply(pd.to_numeric, errors="coerce")
    has_salary = numeric_salary_mask(df)
    currency = df["currency"].fillna("").astype(str).str.upper().str.strip()
    dates = pd.to_datetime(df[DATE_FIELD], format="mixed", utc=True, errors="coerce")

    description = df["description"].fillna("").astype(str).str.strip()
    title = df["title"].fillna("").astype(str).str.strip()
    city = df["city"].fillna("").astype(str).str.strip()
    url = df["url"].fillna("").astype(str).str.strip()

    education = df["education_level"].fillna("").astype(str).str.strip()
    english = df["english_mentioned"]
    english_known = english.notna()
    if english.dtype == object:
        english_known = english_known & english.astype("string").str.strip().ne("").fillna(False)
        english_known = english_known.astype(bool)

    periods = df["description"].map(infer_pay_period)
    flags = pd.DataFrame(index=df.index)
    flags["vacancy_id"] = df["vacancy_id"].astype("string")
    flags["source"] = df["source"].astype("string")
    flags["has_salary_amount"] = has_salary
    flags["salary_currency_kzt"] = currency.eq("KZT")
    flags["salary_level_eligible"] = has_salary & flags["salary_currency_kzt"]
    flags["date_valid"] = dates.notna()
    flags["description_present"] = description.ne("")
    flags["title_present"] = title.ne("")
    flags["city_present"] = city.ne("")
    flags["url_present"] = url.ne("")
    flags["region_matched"] = df["region"].notna()
    flags["education_signal_known"] = education.ne("")
    flags["english_signal_known"] = english_known
    flags["pay_period_cue"] = periods.map(lambda item: item[0])
    flags["pay_period_known"] = flags["pay_period_cue"].ne("unknown")
    flags["active_at_fetch"] = df["active_at_fetch"].astype("boolean").fillna(False).astype(bool)
    flags["both_salary_bounds"] = amount.notna().all(axis=1)
    flags["lower_bound_only"] = amount["salary_from"].notna() & amount["salary_to"].isna()
    flags["upper_bound_only"] = amount["salary_from"].isna() & amount["salary_to"].notna()
    return flags


def _share(count: int, total: int) -> float:
    return count / total if total else 0.0


def summarize_quality(df: pd.DataFrame) -> Dict[str, Any]:
    """Build a JSON-serializable summary of the main quality checks."""
    total = len(df)
    flags = add_quality_flags(df)
    amounts = df[["salary_from", "salary_to"]].apply(pd.to_numeric, errors="coerce")
    currency = currency_summary(df)
    dates = pd.to_datetime(df[DATE_FIELD], format="mixed", utc=True, errors="coerce")
    years = dates.dt.year.value_counts().sort_index()
    pay_period_counts = flags["pay_period_cue"].value_counts().to_dict()
    salary_flag = df["salary_disclosed"].astype("boolean").fillna(False).astype(bool)

    missing_fields = [
        "salary_from", "salary_to", "currency", DATE_FIELD,
        "description", "title", "city", "url", "region",
        "education_level", "english_mentioned",
    ]
    missing = missing_summary(df, missing_fields).set_index("field")["missing"].to_dict()

    duplicate_count = duplicate_rows(df)
    identity_unique = int(df[IDENTITY].drop_duplicates().shape[0])
    reverse_bounds = (
        amounts["salary_from"].gt(amounts["salary_to"]).fillna(False)
    ).sum()

    summary: Dict[str, Any] = {
        "rows": {
            "total": total,
            "unique_identity": identity_unique,
            "duplicate_rows": duplicate_count,
            "missing_title": int(missing["title"]),
            "missing_city": int(missing["city"]),
            "missing_url": int(missing["url"]),
            "missing_description": int(missing["description"]),
            "missing_published_at": int(missing[DATE_FIELD]),
            "missing_region": int(missing["region"]),
        },
        "salary": {
            "disclosed": int(flags["has_salary_amount"].sum()),
            "disclosed_share": _share(int(flags["has_salary_amount"].sum()), total),
            "missing": int(total - flags["has_salary_amount"].sum()),
            "missing_share": _share(int(total - flags["has_salary_amount"].sum()), total),
            "kzt_disclosed": int(flags["salary_level_eligible"].sum()),
            "other_currency_disclosed": int(
                (flags["has_salary_amount"] & ~flags["salary_currency_kzt"]).sum()
            ),
            "both_bounds": int(flags["both_salary_bounds"].sum()),
            "lower_bound_only": int(flags["lower_bound_only"].sum()),
            "upper_bound_only": int(flags["upper_bound_only"].sum()),
            "reversed_bounds": int(reverse_bounds),
            "flag_mismatches": int((salary_flag != flags["has_salary_amount"]).sum()),
        },
        "currencies": {
            "counts": dict(zip(currency.currency, currency.vacancies.astype(int))),
            "kzt_share_of_disclosed": _share(
                int(currency.loc[currency.currency.eq("KZT"), "vacancies"].sum()),
                int(flags["has_salary_amount"].sum()),
            ),
        },
        "pay_period": {
            "structured_field_available": bool(df["salary_text"].notna().any()),
            "cue_counts": {str(key): int(value) for key, value in pay_period_counts.items()},
            "unknown_cue": int((flags["pay_period_cue"] == "unknown").sum()),
            "known_cue": int(flags["pay_period_known"].sum()),
            "known_cue_share": _share(int(flags["pay_period_known"].sum()), total),
        },
        "dates": {
            "valid": int(dates.notna().sum()),
            "missing": int(dates.isna().sum()),
            "min": dates.min().isoformat() if dates.notna().any() else None,
            "max": dates.max().isoformat() if dates.notna().any() else None,
            "year_counts": {str(int(year)): int(count) for year, count in years.items()},
            "rows_2026": int((dates.dt.year == 2026).sum()),
            "share_2026": _share(int((dates.dt.year == 2026).sum()), total),
            "active_at_fetch": int(flags["active_at_fetch"].sum()),
        },
        "requirements": {
            "education_known": int(flags["education_signal_known"].sum()),
            "education_unknown": int((~flags["education_signal_known"]).sum()),
            "education_known_share": _share(int(flags["education_signal_known"].sum()), total),
            "english_known": int(flags["english_signal_known"].sum()),
            "english_unknown": int((~flags["english_signal_known"]).sum()),
            "english_known_share": _share(int(flags["english_signal_known"].sum()), total),
        },
        "analysis_readiness": {
            "salary_visibility": int(flags["has_salary_amount"].sum()),
            "salary_level_kzt": int(flags["salary_level_eligible"].sum()),
            "date_trend": int(flags["date_valid"].sum()),
            "education_signal": int(flags["education_signal_known"].sum()),
            "english_signal": int(flags["english_signal_known"].sum()),
        },
    }
    return summary


def flatten_summary(summary: Dict[str, Any]) -> pd.DataFrame:
    """Turn the nested summary into a simple check/value CSV."""
    rows = []

    def walk(prefix: str, value: Any) -> None:
        if isinstance(value, dict):
            for key, item in value.items():
                walk(f"{prefix}.{key}" if prefix else str(key), item)
        elif isinstance(value, list):
            rows.append({"check": prefix, "value": "; ".join(map(str, value))})
        else:
            rows.append({"check": prefix, "value": value})

    walk("", summary)
    return pd.DataFrame(rows)
