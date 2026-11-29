"""Build the English final report from the current saved analysis outputs."""
from pathlib import Path
from html import escape
import json

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak

ROOT = Path(__file__).resolve().parent
WIDTH = A4[0] - 88
STYLES = {
    "title": ParagraphStyle("Title", fontName="Helvetica-Bold", fontSize=24, leading=29, spaceAfter=18, textColor=colors.black),
    "h": ParagraphStyle("Heading", fontName="Helvetica-Bold", fontSize=18, leading=22, spaceAfter=14, textColor=colors.black),
    "sub": ParagraphStyle("Subheading", fontName="Helvetica-Bold", fontSize=12, leading=16, spaceBefore=11, spaceAfter=6),
    "body": ParagraphStyle("Body", fontName="Helvetica", fontSize=10.6, leading=15.3, spaceAfter=10, alignment=TA_LEFT),
    "small": ParagraphStyle("Small", fontName="Helvetica", fontSize=9, leading=12.5, spaceAfter=8),
    "cell": ParagraphStyle("Cell", fontName="Helvetica", fontSize=9, leading=12),
}


def p(text, style="body"):
    return Paragraph(text, STYLES[style])


def table(rows, widths=None):
    data = [[p(escape(str(cell)), "cell") for cell in row] for row in rows]
    obj = Table(data, colWidths=widths or [WIDTH / len(rows[0])] * len(rows[0]), repeatRows=1, hAlign="LEFT")
    obj.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E4EDF2")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F5F7F8")]),
        ("GRID", (0, 0), (-1, -1), .4, colors.HexColor("#D9D9D9")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LEFTPADDING", (0, 0), (-1, -1), 7), ("RIGHTPADDING", (0, 0), (-1, -1), 7),
    ]))
    return obj


def figure(path):
    obj = Image(str(ROOT / path))
    ratio = obj.imageHeight / obj.imageWidth
    obj.drawWidth, obj.drawHeight = WIDTH, WIDTH * ratio
    return obj


def footer(canvas, doc):
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#596573"))
    canvas.drawString(44, 25, "INF304 A1 | Is a degree worth it? | 29 November 2026")
    canvas.drawRightString(A4[0] - 44, 25, str(doc.page))


def main():
    metrics = pd.read_csv(ROOT / "reports/zhanassyl-analysis/metrics.csv")
    comparison = pd.read_csv(ROOT / "reports/aibek-analysis/model_comparison.csv").iloc[0]
    employer_holdout = pd.read_csv(ROOT / "reports/zhanassyl-analysis/employer_holdout_metrics.csv").set_index("model")
    grouped_baseline = employer_holdout.loc["median_baseline"]
    grouped_ridge = employer_holdout.loc["log_ridge"]
    audit = pd.read_csv(ROOT / "reports/preparation/cleaning_audit.csv")
    manifest = json.loads((ROOT / "reports/zhanassyl-analysis/run_manifest.json").read_text())
    export = json.loads((ROOT / "data/clean/export_audit.json").read_text())
    dictionary = pd.read_csv(ROOT / "data/clean/data_dictionary.csv")
    story = []
    def page(title, items, first=False):
        if story:
            story.append(PageBreak())
        story.append(p(title, "title" if first else "h"))
        for item in items:
            story.append(p(item) if isinstance(item, str) else item)

    abstract = (
        "This project examines how education, experience and English signals relate to advertised pay in Kazakhstan. "
        "We analyse 1,076 cleaned advertisements collected from rabota.kz and join 1,075 to official regional wage statistics. "
        "Six visualisations describe disclosure, publication timing, pay distributions, regional differences and requirement signals. "
        "Numerical pay appears in 959 advertisements, including 918 with usable KZT amounts. "
        "Higher education and English mentions have higher sample medians than unknown signals, but sparse labels and occupational differences limit interpretation. "
        "A ridge regression uses the same 734 training and 184 test rows as a training-median baseline. "
        "Regression reduces test mean absolute error from 187,512 to 179,867 KZT, an improvement of 4.08%, while both R-squared values remain negative. "
        "Mixed pay periods, selective disclosure and convenience sampling restrict comparability and prediction. "
        "The study supports cautious descriptions of advertisements rather than a causal estimate of the financial return to obtaining a degree or learning English for workers."
    )
    page("Is a degree worth it?", [
        p("Education, experience and English signals in Kazakhstan vacancy advertisements", "sub"),
        "Alikhan Sagyn, Aibek Zharylkassyn and Zhanassyl Bekmurat<br/>INF304 Final Project | Topic A1 | 29 November 2026",
        p("Summary", "sub"), abstract,
        p("Problem and audience", "sub"),
        "Students and job seekers need to understand what employers advertise for different requirements. Our question is whether education, experience and English signals relate to advertised KZT amounts and whether those signals improve prediction beyond a simple median. The answer can inform questions to ask employers and identify gaps in vacancy information; it cannot determine an individual's return on tuition or training.",
        "We distinguish three populations throughout the report: 1,076 cleaned ads for disclosure and timing; 918 positive KZT targets for amount analysis and modelling; and 184 held-out ads for prediction evaluation. A separate 50-ad hh.kz RSS pilot is not pooled with the main archive.",
    ], first=True)
    page("1. Data collection and provenance", [
        "The team collected the main dataset using its own scripts, rather than adopting a ready-made dataset. Public rabota.kz sitemap entries led to publicly readable vacancy pages. Saved JSON records retain the extracted JobPosting and page information. The archive includes expired advertisements, because only active listings were insufficient for the intended sample.",
        table([["Source", "Method and role", "Evidence"],
            ["rabota.kz", "Sitemap/page scraping; main sample", "1,100 unique saved ads and source JSON snapshots"],
            ["BNS", "Official workbook files; merged second source", "20 regional wage values, 2026-Q2"],
            ["hh.kz RSS", "Public feed; separate pilot", "50 advertisements; 30 numeric pay disclosures"]], [85,205,WIDTH-290]),
        Spacer(1,12),
        "The two required collection methods are web scraping and reading official-source files. The BNS source supplies average monthly nominal employee wages for April-June 2026, measured in KZT per month [1]. The saved HH city directory maps city labels to regional names. This benchmark is fixed regional context and is not treated as a vacancy-specific monthly salary.",
        "The pilots were recorded on 18 November 2026; main archival collection occurred on 20 November. The cleaned ads' publication dates span 25 August 2018 to 20 November 2026. Publication date is not collection date. The archive has 79 ads marked active at fetch and 997 marked inactive.",
        "The hh.kz API implementation is available, but team notes report an authorization limitation during collection. The RSS fallback lacks full descriptions and experience fields, which motivated the rabota.kz main sample. A single unavailable page returned 404 and was skipped. No generated observations supplement the sample.",
        "Evidence: data/processed/rabota_kz_archive.csv, data/raw/rabota_kz/, data/regional/ and collection/README.md. The collection wrapper exposes the original implementation and supports a small live demonstration into a separate directory after the team's policy check.",
    ])
    cleaning_rows = [["Cleaning operation", "Removed", "Updated"]] + [[row.step, row.rows_removed, row.rows_updated] for row in audit.itertuples()]
    page("2. Cleaning and integration", [
        "Each row represents one advertisement. The identity key is source plus vacancy_id. The workflow trims required text, checks completeness, removes repeated identities and exact reposts, normalizes dates, clears invalid pay values, and attaches regional wages. It retains missing salaries for disclosure and time analyses.",
        table(cleaning_rows, [WIDTH-116,58,58]), Spacer(1,10),
        "The pipeline retains 1,076 of the 1,100 ads. The removed rows comprise 16 without descriptions, six documented foreign jobs and two exact same-source reposts. Two surviving ads have invalid amounts cleared. Row-update counts can overlap across steps and therefore must not be added as if they were distinct people or ads.",
        "The regional join matches 1,075 rows across 19 regions. One Aksai label remains unmatched because the city name is ambiguous. Keeping that row avoids silently changing the main population. Missing regional information is represented explicitly rather than assigned to a guessed location.",
        "The final data/clean/vacancies.csv has 1,076 rows and 17 English-labelled fields. It omits free text and contact-bearing columns after requirements have been extracted. Every row is marked is_generated=False. Source IDs remain linkable, so this is a minimized analytical table rather than an anonymous dataset.",
    ])
    page("3. Salary disclosure", [
        figure("reports/aibek-analysis/salary_visibility.png"),
        p("Figure 1. Bar chart of numeric salary disclosure in the full cleaned sample. Source: Aibek's salary_visibility.csv; n = 1,076.", "small"),
        "Finding: 959 of 1,076 advertisements (89.1%) disclose at least one valid numerical amount. The remaining 117 (10.9%) are retained in the main table. Disclosure means a positive finite lower or upper bound in any currency, regardless of whether the period is known.",
        "The disclosed sample contains 918 KZT ads, 34 USD ads, four EUR ads and three RUB ads. We do not convert the 41 non-KZT amounts because a suitable exchange-rate date and validated conversion source are not available. They still contribute to the disclosure numerator.",
        "The hh.kz RSS pilot has 30 disclosures among 50 ads (60%). This separate pilot differs in source, sample and available fields. Comparing 60% with 89.1% is a comparison of collected samples, not evidence of a change in Kazakhstan's labour market.",
        "Selective disclosure can affect the modelling subset: employers that publish pay may differ from those that withhold it. Consequently, results for the 918 KZT targets should not be generalized to the 117 ads without amounts or to the entire vacancy market.",
    ])
    page("4. Publication timing", [
        figure("reports/aibek-analysis/publication_trend.png"),
        p("Figure 2. Monthly publication counts for the 2026 portion of the archive. November is incomplete. Source: publication_dates_2026.csv; n = 1,004.", "small"),
        "Finding: 1,004 of 1,076 advertisements (93.3%) were published in 2026. June has 132 observations and August 130. The remaining 72 ads include 41 from 2025 and 31 from 2018-2024. Sparse historical observations reflect archive availability and selection, not the number of vacancies that existed in those years.",
        "Publication timestamps are parsed in UTC. The code resamples observations to calendar-month starts and includes months with zero observations. The notebook also calculates a trailing three-month average. These operations make the time-series treatment reproducible and avoid interpreting missing months as missing rows in a table.",
        "The November count is 56, but collection ended on 20 November. A lower partial-month count is not evidence of falling labour demand. Sitemap order, retention of expired ads and uneven historical reach further limit trend interpretation. The rolling mean smooths archive coverage only; it does not solve those sampling limitations.",
    ])
    page("5. Distribution of advertised pay", [
        figure("reports/alikhans-analysis/pay_histogram.png"),
        p("Figure 3. Histogram with logarithmic amount bins. Source: model_input.csv; n = 918 positive KZT targets.", "small"),
        "Finding: the sample median is 300,000 KZT, and the middle half ranges from 215,000 to 450,000 KZT. The long spread includes both very small and very large amounts. The histogram retains the full KZT sample instead of removing observations simply because they are inconvenient for the model.",
        "When both salary bounds exist, the target is their arithmetic midpoint; when one bound exists, it is the available bound. This produces a consistent numerical summary of what the advertisement states, but an open-ended lower bound is not a verified expected salary. Gross/net status is generally unavailable.",
        "Fourteen targets are below 10,000 KZT and 34 below 50,000 KZT. Such values may describe hourly, daily or quota payments. Text heuristics find period cues in only 203 of the 1,076 cleaned descriptions; a cue itself is not a validated conversion rule. We therefore use the term advertised amount and do not annualize or convert all observations to monthly wages.",
    ])
    page("6. Regional variation", [
        figure("reports/alikhans-analysis/regional_pay_boxplot.png"),
        p("Figure 4. Regional boxplot for groups with at least 15 KZT observations. Boxes show the middle half, with 1.5-IQR whiskers. Source: regional_pay_summary.csv.", "small"),
        "Finding: among the displayed groups, Almaty city has the highest median (327,500 KZT; 436 ads), and Mangystau has the lowest (200,000 KZT; 25 ads). Astana's median is 325,000 KZT across 164 ads. Almaty and Astana together supply 600 of the 918 targets, so the sample is geographically concentrated.",
        "The 15-observation threshold applies only to the figure. The saved summary table retains smaller regional groups, and the regression keeps all eligible observations. This prevents a display choice from silently becoming a modelling filter.",
        "Regional differences combine occupations, employers, experience, disclosure choices and pay periods. They are not estimates of an intrinsic regional wage premium. Official monthly regional wages support the geographic join and provide context, but a direct ratio between mixed-period advertised amounts and monthly employee earnings would compare incompatible measurements.",
    ])
    page("7. Experience and English signals", [
        figure("reports/zhanassyl-analysis/experience_pay_scatter.png"),
        p("Figure 5. Experience-category scatter with English mentions and group medians. All 918 targets appear on a logarithmic y-axis. Horizontal jitter separates overlapping points.", "small"),
        "Finding: the no-experience group (63 ads) and the 1-3-year group (355 ads) each have median 300,000 KZT. The median is 395,500 KZT for 3-6 years (118 ads) and 437,500 KZT above six years (20 ads). The experience-does-not-matter group has median 272,500 KZT across 362 ads.",
        "These are source categories, not exact measured years. Experience does not matter is not coded as zero years. The broad overlap visible in the scatter shows why category medians alone cannot accurately predict an individual advertisement's amount.",
        "The 41 KZT ads with an English mention have median 362,500 KZT, compared with 300,000 KZT for 877 unknown signals. A detected mention can describe duties or a preferred skill rather than a strict requirement. Unknown means the extraction heuristic found no signal; it does not show that English is unnecessary.",
    ])
    page("8. Education and experience together", [
        figure("reports/zhanassyl-analysis/education_experience_heatmap.png"),
        p("Figure 6. Median amounts by education signal and experience, with cell counts. Asterisks identify fewer than ten observations; empty cells mean no data. Source: education_experience_cells.csv.", "small"),
        "Finding: the 61 ads with a higher-education signal have a median of 400,000 KZT, compared with 300,000 KZT for 826 unknown-education ads. The remaining categories contain 16 specialized, ten vocational, three explicitly optional, one secondary and one incomplete-higher signal. Many combinations are too sparse for stable comparisons.",
        "The heatmap is a reshape of grouped median amounts, not a correlation matrix. It makes the small cell counts visible rather than treating every colored cell as equally reliable. The notebook also demonstrates a group transform by dividing each amount by the median of its observed region.",
        "Education is unknown in 90.0% of KZT rows and English in 95.5%. These missing signals are a central measurement limitation of the topic. We cannot interpret the 100,000 KZT difference between higher and unknown education as a causal return to a degree. The groups can differ in occupation, experience, location, selection and pay period.",
    ])
    metric_rows = [["Model", "Split", "MAE KZT", "RMSE KZT", "R2"]] + [["Median" if r.model == "median_baseline" else "Log ridge", r.split, f"{r.mae_kzt:,.0f}", f"{r.rmse_kzt:,.0f}", f"{r.r2:.4f}"] for r in metrics.itertuples()]
    page("9. Regression and baseline evaluation", [
        "A ridge regression fits log(1 + advertised_pay_kzt). Experience, education, English and region use one-hot encoding; publication year uses training-fitted imputation and standardization. Unknown categories remain explicit. The fixed regional wage is omitted because region already identifies that fixed value. IDs, salary bounds and disclosure flags are not predictors.",
        "Both models use Aibek's committed split: 734 training and 184 test IDs. Five shuffled training-only folds select alpha from 0.1, 1, 10, 100 and 1000 by MAE after conversion back to KZT. Alpha 100 is selected, with mean validation MAE 165,367 KZT. Preprocessing is fitted inside each fold, then the selected pipeline is refitted on all training rows [4].",
        "The baseline predicts the training median, 300,000 KZT, for each test row. Predictions are aligned by vacancy ID, and missing, duplicate or extra test predictions are rejected. The notebook independently recomputes every score. Train metrics below are in-sample diagnostics, not cross-validation estimates.",
        table(metric_rows, [110,58,110,120,WIDTH-398]), Spacer(1,12),
        f"Finding: test MAE falls by {comparison.mae_improvement_kzt:,.0f} KZT ({comparison.mae_improvement_share:.2%}), from 187,512 to 179,867 KZT. RMSE falls from 306,218 to 302,791 KZT. MAE averages absolute errors; RMSE gives larger errors more weight. All errors use original KZT amounts, not logarithms.",
        "Both test R2 values are negative. Their squared errors exceed the reference formed by the test-set mean; that reference is part of the metric, not a deployable baseline trained on test data. The improvement is modest, and a single held-out split does not establish significance or stability. No split was chosen to obtain a favorable score.",
        f"Employer holdout: one pair with identical employer, title and description crosses the original split. A supplementary split grouped by normalized employer name, with employer-grouped training folds, uses {int(grouped_ridge.n_test)} test ads. Ridge MAE is {grouped_ridge.mae_kzt:,.0f} KZT versus {grouped_baseline.mae_kzt:,.0f} KZT for the median. Ridge RMSE is {grouped_ridge.rmse_kzt:,.0f} KZT versus {grouped_baseline.rmse_kzt:,.0f} KZT, and both R2 values remain negative. Two ads have no employer label and are grouped by vacancy ID.",
        "Inverse log transformation has no smearing correction, so predictions are not claimed to be unbiased arithmetic mean salaries. This is a simple exploratory regression on advertised amounts, not a reliable wage-pricing system.",
    ])
    page("10. Ethics, limitations and conclusion", [
        p("Collection and privacy", "sub"),
        "The collector uses public listings, a project User-Agent and a one-second default request interval, and stops on access errors. It does not bypass login or CAPTCHA. The repository retains a 29 November 2026 robots.txt response under docs/collection-policy/. This snapshot postdates collection. Historical rules and permission remain unverified. Recheck current rules and applicable terms before any live demo.",
        f"Public text can contain contacts without a dedicated contact endpoint. The audit detected email-like strings in {export['working_description_rows_with_email_pattern']} cleaned descriptions and phone-like strings in {export['working_description_rows_with_phone_pattern']}. The minimized analysis table excludes free text, employer, city, URLs and evidence excerpts. Raw and intermediate evidence remains private, and source IDs remain linkable. No claim of complete repository anonymization is made.",
        p("Limits of the answer", "sub"),
        "This is a single-platform convenience archive with expired ads and uneven coverage. Selective salary disclosure changes the model population. Heuristic labels can miss or misclassify requirements. Mixed pay periods, uncertain gross/net status and unmeasured occupations reduce comparability. A random row split does not test forecasting future ads or performance for new employers; related roles may occur on both sides.",
        p("Conclusion and recommendations", "sub"),
        "Experience and detected education/English signals are associated with different advertised amounts in this sample. The model adds modest predictive value over the median, but the data cannot establish the causal financial return to a degree. Job seekers should verify pay period and requirement context with employers. A stronger study would manually validate signals, standardize pay periods, collect occupation/employer features and evaluate the next model on fresh or time/employer-separated data.",
        p("AI assistance disclosure", "sub"),
        "OpenAI Codex assisted with code, tests, regression implementation, language editing, integration checks, and preparation of the notebook, report and slides. Figures and results were computed from saved collection evidence; no synthetic observations or invented results were added. All three students must review the final files, verify the contribution table and understand the code before submission and defense.",
    ])
    page("11. Contributions and references", [
        "The table describes the assigned work reflected in the merged repository. The final integration and submission packaging used the AI assistance disclosed on the preceding page. Each member must confirm their contribution and sign personally; the fields below intentionally remain blank.",
        table([["Member", "Contribution", "Signature / date"],
            ["Aibek Zharylkassyn", "Collection and quality checks; disclosure and publication analyses; median baseline and comparison interface.", "________________\n________________"],
            ["Alikhan Sagyn", "Cleaning and regional join; histogram and boxplot; model-input export and regional interpretation.", "________________\n________________"],
            ["Zhanassyl Bekmurat", "Requirements analysis; scatter and heatmap; regression, shared-split evaluation and interpretation.", "________________\n________________"]], [112,WIDTH-236,124]),
        Spacer(1,15), p("References", "sub"),
        p('[1] Bureau of National Statistics. <i>Number and wages of employees in the Republic of Kazakhstan, II quarter of 2026.</i> Saved workbooks in data/regional/. <link href="https://stat.gov.kz/en/industries/labor-and-income/stat-wags/publications/514654/" color="#155A7C">Official release</link>. Checked 29 November 2026.', "small"),
        p('[2] rabota.kz. Public vacancy pages and sitemap, team collection of 20 November 2026. Primary evidence: data/raw/rabota_kz/ and data/processed/rabota_kz_archive_stats.json. <link href="https://rabota.kz/" color="#155A7C">Source platform</link>. Raw evidence is restricted.', "small"),
        p('[3] HeadHunter. Public hh.kz RSS pilot and saved city-region directory. Evidence: data/regional/hh_city_regions.csv, pilot CSV and raw RSS records. <link href="https://hh.kz/" color="#155A7C">Source platform</link>. Pilot collection: 18 November 2026.', "small"),
        p('[4] scikit-learn. <i>Common pitfalls and recommended practices</i>, and <i>TransformedTargetRegressor</i> documentation. <link href="https://scikit-learn.org/stable/common_pitfalls.html" color="#155A7C">Pipeline and leakage guidance</link>; <link href="https://scikit-learn.org/stable/modules/generated/sklearn.compose.TransformedTargetRegressor.html" color="#155A7C">target transformation</link>. Checked 29 November 2026.', "small"),
        p('[5] INF304 Final Project assignment supplied by the instructor. Requirements include 1,000 clean rows, two collection methods, a second source, six chart types, an executed notebook, report and defense slides.', "small"),
        "Reproduction: install requirements-submission.txt, run analysis.ipynb from top to bottom, then run build_report.py. Exact package versions, feature names and input/split fingerprints are recorded in reports/zhanassyl-analysis/run_manifest.json. The required raw evidence is retained separately from data/clean/vacancies.csv.",
    ])
    for number, frame in enumerate([dictionary.iloc[:9], dictionary.iloc[9:]], 1):
        rows = [["Field / type / unit", "Definition and source"]]
        for row in frame.itertuples():
            rows.append([f"{row.field}\n{row.type}; {row.unit}", f"{row.definition}\nSource: {row.source}"])
        page(f"Appendix A{number}. Analysis data dictionary", [
            "File: data/clean/vacancies.csv. One row per advertisement; 1,076 rows. Blank numeric values mean unavailable, and unknown text signals mean no detected requirement. The complete machine-readable dictionary accompanies the CSV.",
            table(rows, [170, WIDTH-170]), Spacer(1,12),
            "Units are part of the variable definitions. Advertised amounts retain mixed or unknown pay periods, while the official benchmark is monthly. No automatic currency or period conversion is applied. Original extraction fields are documented in docs/data-dictionary.md and remain part of restricted source evidence.",
        ])
    doc = SimpleDocTemplate(str(ROOT / "report.pdf"), pagesize=A4, leftMargin=44, rightMargin=44, topMargin=44, bottomMargin=44,
                            title="Is a degree worth it? INF304 final report", author="Alikhan Sagyn; Aibek Zharylkassyn; Zhanassyl Bekmurat")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print(f"Built report.pdf. Summary word count: {len(abstract.split())}. Signature fields remain unsigned.")


if __name__ == "__main__":
    main()
