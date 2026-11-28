"""Build the sample PDFs used in the demo and tests (dev-only, needs fpdf2)."""
from pathlib import Path

from fpdf import FPDF

root = Path(__file__).resolve().parents[1] / "samples"

# 1) long text PDF for the demanding case
pdf = FPDF()
pdf.set_auto_page_break(True, margin=18)
pdf.add_page()
pdf.set_font("Helvetica", size=11)
for para in (root / "networking_long.md").read_text(encoding="utf-8").split("\n\n"):
    bold = para.startswith(("Chapter", "Computer Networks"))
    pdf.set_font("Helvetica", "B" if bold else "", 13 if bold else 11)
    pdf.multi_cell(0, 6, para.strip())
    pdf.ln(3)
pdf.output(str(root / "networking_long.pdf"))

# 2) "scanned" PDF: only a drawn image-like shape, no extractable text
pdf = FPDF()
pdf.add_page()
pdf.set_fill_color(230, 230, 230)
for y in range(20, 260, 12):
    pdf.rect(15, y, 180, 6, style="F")   # grey bars imitating scanned lines
pdf.output(str(root / "scanned_no_text.pdf"))

# 3) corrupted PDF
(root / "corrupted.pdf").write_bytes(b"%PDF-1.4\n this is not a real pdf \x00\x01\x02")
print("samples written to", root)
