# Combined team defense

Use the [combined slide deck](../submission/slides.pdf) for the final defense. It supersedes the earlier
individual decks. The PDF contains reviewed slide previews; editable native
charts, tables and speaker notes remain in the Spaces presentation
**INF304 A1 — Final Team Defense** (page `page_dfc72c331f6481918d91039501a2d067`).
The PDF is an image-based presentation export, not an editable PowerPoint file.
Download PowerPoint from the editable presentation viewer if needed.

The preview source is `reports/final-slides/slide-1.png` through `slide-12.png`.
Run `python scripts/build_slides_pdf.py` to package those same reviewed previews. After
editing the deck, replace affected previews and regenerate the PDF. The report
contains all six original analytical figures and exact source paths. Slide 8
uses the same experience-pay scatter source as the report.

## Ten-minute speaking plan

| Slide | Speaker | Seconds | Main point |
|---|---|---:|---|
| 1 | Alikhan | 20 | Question and team |
| 2 | Aibek | 55 | Public-page scraping, official workbook ingestion and separate pilot |
| 3 | Alikhan | 50 | 1,100 raw, 1,076 clean, 1,075 joined |
| 4 | Aibek | 50 | 959 disclosed amounts, 117 missing, 918 KZT targets |
| 5 | Aibek | 55 | Monthly archive coverage and incomplete November |
| 6 | Alikhan | 45 | Median 300,000 KZT and mixed pay periods |
| 7 | Alikhan | 45 | Selected regional distributions and geographic concentration |
| 8 | Zhanassyl | 55 | Experience groups overlap; English detection is sparse |
| 9 | Zhanassyl | 60 | Cell counts, unknown education and confounding |
| 10 | Zhanassyl | 55 | Shared split and training-only preprocessing/tuning |
| 11 | Zhanassyl | 60 | 4.08% lower test MAE, negative R-squared |
| 12 | All three | 50 | Bounded answer, limitations and next study |

Total: 600 seconds. Rehearse transitions and leave the additional five minutes
for questions. Each member should be able to explain the common split and the
distinction between the full dataset and the KZT model sample.

## Questions to rehearse

- **Is a degree worth it?** The sample shows associations in advertised amounts.
  It cannot establish the causal return to obtaining a degree. Unknown education
  is not a comparison group of workers without degrees.
- **Why only 918 model rows when the requirement says 1,000?** The cleaned main
  dataset has 1,076 rows. The model uses the subset with positive KZT amounts;
  missing and foreign-currency salaries remain in the full disclosure analysis.
- **Why not compare with BNS monthly wages directly?** Advertisement periods
  vary or are unknown. BNS is a fixed monthly regional benchmark and supports
  the required join; the units are not comparable to every advertised amount.
- **How are models comparable?** Both predict the exact same 184 test IDs. The
  median comes from 734 training rows, and ridge tuning uses training folds only.
- **Could related ads affect the comparison?** The supplementary employer holdout gives 1.01% lower MAE for ridge, slightly higher RMSE, and negative test R² for both models. The original and supplementary scores describe different held-out sets.
- **Does negative R-squared mean the code failed?** No. The model has weak
  predictive performance. The baseline and ridge metrics are independently
  recomputed in the notebook; the held-out errors remain large.
- **Where are collection and privacy evidence?** See `collection/README.md` and
  the raw snapshots. Raw text can contain contacts and stays private. The
  minimized table removes free text; source IDs remain linkable. The saved 29 November robots snapshot postdates collection. Historical rules and permission remain unverified.
- **Was AI used?** Yes. The report appendix contains the disclosure. Members
  should review the outputs, understand the code, and sign personally.

## Figure details

Slides use native editable evidence in the Spaces source. The histogram uses
fixed half-unit log10 bins, whereas the report uses finer logarithmic amount
bins; both retain all 918 amounts. The slide boxplot selects Almaty, Astana and
Mangystau to fit a projector; the report shows all regions with at least 15
observations. Slide 8 and the report scatter both use a logarithmic KZT axis
and retain all 918 observations. Heatmap
medians on the slide retain half-thousand precision where applicable.
