from pathlib import Path

REPORT = Path("reports/aibek-analysis/aibek-report.md")
SLIDES = Path("reports/aibek-analysis/aibek-slides.md")
SPEECH = Path("reports/aibek-analysis/aibek-speech-en.md")


def test_report_contains_all_required_sections():
    text = REPORT.read_text(encoding="utf-8")
    headings = [
        "## 1. Data Collection",
        "## 2. Collection Methods",
        "## 3. Data Quality",
        "## 4. Salary Visibility",
        "## 5. Time Analysis",
        "## 6. Baseline Comparison",
        "## 7. Ethics and Limitations",
    ]
    positions = [text.index(heading) for heading in headings]
    assert positions == sorted(positions)
    assert "89.1%" in text
    assert "187,512" in text
    assert "179,867" in text
    assert "model_comparison.csv" in text


def test_report_figures_exist():
    text = REPORT.read_text(encoding="utf-8")
    for name in ("salary_visibility.png", "publication_trend.png"):
        assert f"]({name})" in text
        assert (REPORT.parent / name).stat().st_size > 1000


def test_slides_cover_three_parts_and_speech_fits_time():
    slides = SLIDES.read_text(encoding="utf-8")
    assert slides.count("## Slide ") == 3
    speech_words = len(SPEECH.read_text(encoding="utf-8").split())
    assert 350 <= speech_words <= 500
