import re
from pathlib import Path

REPORT = Path("reports/aibek-analysis/aibek-report.md")
SLIDES = Path("reports/final-slides")
DEFENSE = Path("docs/team-defense.md")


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


def test_final_deck_has_twelve_previews_and_a_ten_minute_team_plan():
    assert {p.name for p in SLIDES.glob("*.png")} == {f"slide-{i}.png" for i in range(1, 13)}
    assert all(p.stat().st_size > 1000 for p in SLIDES.glob("*.png"))
    assert Path("submission/slides.pdf").read_bytes().startswith(b"%PDF-")
    rows = re.findall(r"^\| (\d+) \| (.+?) \| (\d+) \|", DEFENSE.read_text(encoding="utf-8"), re.M)
    assert [int(slide) for slide, _, _ in rows] == list(range(1, 13))
    assert sum(int(seconds) for _, _, seconds in rows) == 600
    assert {"Alikhan", "Aibek", "Zhanassyl"} <= {speaker for _, speaker, _ in rows}
