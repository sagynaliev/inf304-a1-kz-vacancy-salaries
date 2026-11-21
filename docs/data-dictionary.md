# Vacancy data dictionary

The preparation pipeline uses the rabota.kz collector snapshot. Empty fields
mean the attribute was unavailable or could not be validated. Every output row
represents one advertisement. The identity key is `source` plus `vacancy_id`.

| Field | Type | Definition |
|---|---|---|
| `vacancy_id` | text | Source listing ID. |
| `source` | category | `rabota_kz` for this analysis. |
| `title` | text | Advertised role. |
| `employer` | text | Employer label supplied by the site. |
| `city` | text | Site's advertised location label. |
| `area_id` | text | HeadHunter area ID. Empty for rabota.kz. |
| `salary_from`, `salary_to` | number | Published lower and upper pay bounds. Invalid or inverted bounds are cleared. Values retain original currency and pay period. |
| `currency` | text | Source currency code when supplied. |
| `salary_gross` | boolean | Gross versus net if the source supplies it. Usually empty. |
| `salary_text` | text | Source free-text pay field when available. |
| `experience`, `experience_id` | text | Advertised experience label and the collector category. `noMatter` means the source says it does not matter. |
| `employment` | text | Advertised employment type. |
| `schedule` | text | Work schedule, where supplied. |
| `work_format` | text | Work format, such as remote, where supplied. |
| `professional_roles`, `key_skills` | text | Source role and skill tags, if available. Multiple tags use a semicolon separator. |
| `published_at` | UTC timestamp | Advertised publication time. Date-only values are stored as midnight UTC. |
| `created_at` | source date or time | Original date supplied by the collector. |
| `description` | text | Full source advertisement text. |
| `description_snippet` | text | Short RSS description field, empty in this dataset. |
| `education_level`, `education_evidence` | text | Heuristic education category and supporting excerpt. Empty means the heuristic found no signal. |
| `english_mentioned`, `english_level`, `english_evidence` | text | Heuristic mention flag, recognized proficiency level and supporting excerpt. An empty signal leaves the requirement unknown. |
| `url` | URL | Public source listing URL, which can expire. |
| `source_query` | text | Discovery method, `rabota_kz_sitemap`. |
| `collected_at` | UTC timestamp | Time recorded by the collector. |
| `advertised_country` | text | Country code or name in the source JSON-LD, when present. |
| `active_at_fetch` | boolean | Source visibility and expiration fields allowed the listing to be treated as active at the saved fetch time. Missing expiration gives no evidence of expiration. |
| `region` | text | BNS region attached via a unique location, with empty values for unmatched labels. |
| `avg_monthly_wage_kzt` | number | BNS regional average monthly nominal employee wage. |
| `wage_period`, `wage_unit` | text | Reference period `2026-Q2` and unit `KZT/month` when matched. |
| `salary_disclosed` | boolean | At least one valid numerical amount remains. Any currency and pay period count. |

The cleaning audit uses `rows_before`, `rows_after`, `rows_removed` and
`rows_updated` for each `step`. Updated rows are surviving rows whose values
or attached fields changed. A row can appear in more than one update count.
