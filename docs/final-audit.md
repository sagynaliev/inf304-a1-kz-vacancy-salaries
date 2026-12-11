# Final integration audit

Audit date: 29 November 2026. Base: merged main commit `02f955d`.

## Verdict

The three analytical components work together. The full saved-data pipeline
completed successfully, all 194 tests passed, and all 13 code cells in
`analysis.ipynb` executed without errors. The notebook independently verifies
the common split and recalculates all four train/test metric rows.

Both models use Aibek's committed 734 training and 184 test IDs. The training
median is 300,000 KZT. Test MAE is 187,512 KZT for the median and 179,867 KZT
for log ridge, a 4.08% reduction. Both test R-squared values remain negative.
No new split was chosen to improve the result.

## Requirement coverage

| Requirement | Evidence |
|---|---|
| At least 1,000 cleaned observations | 1,076 rows in `data/clean/vacancies.csv` |
| Original collection, no invented rows | 1,100 archived IDs with saved JSON evidence; all is_generated values false |
| Two methods and second source | Public page/sitemap scraping, official workbook ingestion; regional merge |
| Cleaning audit | `reports/preparation/cleaning_audit.csv`; 1,075 regional matches |
| Aggregation, reshape, transform | Executed notebook groupby aggregates, pivot and group transform |
| Time operations | UTC parsing, monthly resample and trailing three-month average |
| Six chart types | Bar, line, histogram, boxplot, scatter and heatmap in notebook and report |
| Regression and baseline | Identical held-out IDs, training-only tuning and independently checked metrics |
| Report | `report.pdf`: 12 main pages, two data-dictionary appendices, and AI disclosure Appendix B (15 pages total) |
| Slides | `slides.pdf`: 12 slides, with a ten-minute team speaking guide |
| Reproduction | Executed notebook, scripts and requirements/requirements-submission.txt |
| Ethics and AI disclosure | One concise AI Assistance Disclosure in report Appendix B; privacy and limitations remain documented across the report and notebook |

## Corrections made

Added the missing combined notebook, report and presentation. Added a minimized
English analysis table, its dictionary and export audit. Replaced monthly
counting with explicit resampling and fixed English month labels. Corrected
privacy claims: 9 descriptions contain email-like strings and 78 contain
phone-like strings. Pattern matches are an audit signal, not verified identities.
Raw evidence and Git history have not been anonymized. Floating-point output
differences after regeneration do not change reported rounded metrics.

All authored submission text and analytical labels are English. Original source
text and extraction patterns remain in their original language for provenance.
Earlier individual presentation drafts are superseded by the combined slides.

## Remaining team actions

The contribution table is on report page 12. Retain any historical permission evidence:
the 29 November robots snapshot postdates original collection and historical
permission remains unverified. Recheck current access rules before a live collection
demonstration. Keep contact-bearing raw/intermediate evidence private and use
the restricted course submission channel. Rehearse the defense and verify instructor access to the private GitHub repository.
The [submission checklist](submission-checklist.md) links to the recorded source decision.

The project is an exploratory analysis, not evidence that earning a diploma
causes higher pay. Missing requirement signals, selective disclosure and mixed
pay periods materially limit the answer. These limitations are disclosed across
the final deliverables.

The official INF304 Final Project handout and any separate AI-use policy were
not present in the repository or available in the connected course files during
this cleanup. Confirm whether the instructor requires disclosure outside the
report appendix before submission.
