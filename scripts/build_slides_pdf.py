"""Package the reviewed presentation previews into the required 16:9 PDF.

The editable source is the combined Spaces deck documented in docs/team-defense.md.
Replace the PNG previews after editing the deck, then rerun this script.
"""
from pathlib import Path

from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]


def main():
    pages = [ROOT / "reports/final-slides" / f"slide-{i}.png" for i in range(1, 13)]
    missing = [str(path) for path in pages if not path.is_file()]
    if missing:
        raise FileNotFoundError(f"Missing reviewed slide previews: {missing}")
    output = ROOT / "submission/slides.pdf"
    pdf = canvas.Canvas(str(output), pagesize=(960, 540))
    pdf.setTitle("INF304 A1: Is a Degree Worth It? Final Team Defense")
    pdf.setAuthor("Aibek Zharylkassyn; Alikhan Sagyn; Zhanassyl Bekmurat")
    for page in pages:
        pdf.drawImage(str(page), 0, 0, width=960, height=540)
        pdf.showPage()
    pdf.save()
    print(f"Saved {output.name}: {len(pages)} slides")


if __name__ == "__main__":
    main()
