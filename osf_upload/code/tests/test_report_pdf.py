from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from cipher_test.report.pdf import markdown_to_html, markdown_to_pdf, pdf_image_count


def test_markdown_to_html_tables_and_headings():
    out = markdown_to_html("# T\n\n| a | b |\n|---|---|\n| 1 | **2** |\n\n- x\n- `y`\n")
    assert "<h1>T</h1>" in out
    assert "<th>a</th>" in out and "<td><b>2</b></td>" in out
    assert "<li><code>y</code></li>" in out


def test_pdf_embeds_every_figure(tmp_path: Path):
    figdir = tmp_path / "figures"
    figdir.mkdir()
    for name in ("a", "b", "c"):
        fig, ax = plt.subplots(figsize=(2, 2))
        ax.plot([0, 1], [0, 1])
        fig.savefig(figdir / f"{name}.png")
        plt.close(fig)
    md = tmp_path / "report.md"
    md.write_text("# R\n\nText.\n\n![first](figures/a.png)\n", encoding="utf-8")
    pdf = markdown_to_pdf(md, figures=[{"src": "figures/b.png", "alt": "second"}])
    assert pdf.exists() and pdf.suffix == ".pdf"
    assert pdf_image_count(pdf) == 3  # referenced + listed + unlisted file in figures/
