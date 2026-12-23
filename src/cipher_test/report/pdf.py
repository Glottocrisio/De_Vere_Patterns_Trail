"""Export a Markdown report to PDF, with every figure embedded.

Uses PyMuPDF (``fitz.Story``), which is already a project dependency, so no extra
PDF toolchain is needed. Markdown is converted with a small in-repo converter
that covers what our reports use: headings, paragraphs, pipe tables, bullet and
numbered lists, block quotes, fenced code, inline code, bold, italics and images.

Figures: every image referenced in the Markdown is embedded where it appears.
Every other image in ``<report dir>/figures/`` is appended under a final
"Figures" heading, so the PDF always carries all graphs.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".gif")

CSS = """
body { font-family: serif; font-size: 10pt; line-height: 1.35; color: #222; }
h1 { font-size: 18pt; margin-top: 0; }
h2 { font-size: 14pt; margin-top: 14pt; }
h3 { font-size: 12pt; margin-top: 10pt; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0; font-size: 8.5pt; }
th, td { border: 0.5pt solid #999; padding: 2pt 4pt; text-align: left; }
th { background-color: #eeeae0; }
code, pre { font-family: monospace; font-size: 8.5pt; }
pre { background-color: #f4f4f4; padding: 4pt; }
blockquote { margin-left: 12pt; color: #555; }
img { width: 100%; }
.caption { font-style: italic; font-size: 9pt; }
"""

_IMG_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)\)")


def _inline(text: str) -> str:
    """Convert inline Markdown (code, bold, italics, images, links) to HTML."""
    parts = re.split(r"(`[^`]+`)", text)
    out: list[str] = []
    for part in parts:
        if part.startswith("`") and part.endswith("`") and len(part) > 1:
            out.append(f"<code>{html.escape(part[1:-1])}</code>")
            continue
        s = html.escape(part, quote=False)
        s = _IMG_RE.sub(lambda m: f'<img src="{m.group(2)}" alt="{m.group(1)}"/>', s)
        s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r"\1", s)
        s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
        s = re.sub(r"(?<![*\w])\*([^*\s][^*]*)\*(?![*\w])", r"<i>\1</i>", s)
        out.append(s)
    return "".join(out)


def _split_row(line: str) -> list[str]:
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [c.strip() for c in line.split("|")]


def markdown_to_html(md: str) -> str:
    """Convert report Markdown to an HTML fragment."""
    lines = md.splitlines()
    out: list[str] = []
    para: list[str] = []
    i = 0

    def flush_para() -> None:
        if para:
            out.append("<p>" + _inline(" ".join(para)) + "</p>")
            para.clear()

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if stripped.startswith("<!--"):
            i += 1
            continue
        if stripped.startswith("```"):
            flush_para()
            j = i + 1
            block: list[str] = []
            while j < len(lines) and not lines[j].strip().startswith("```"):
                block.append(lines[j])
                j += 1
            out.append("<pre>" + html.escape("\n".join(block)) + "</pre>")
            i = j + 1
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if m:
            flush_para()
            level = len(m.group(1))
            out.append(f"<h{level}>{_inline(m.group(2))}</h{level}>")
            i += 1
            continue
        if stripped.startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?\s*:?-{2,}", lines[i + 1]):
            flush_para()
            header = _split_row(stripped)
            rows: list[list[str]] = []
            j = i + 2
            while j < len(lines) and lines[j].strip().startswith("|"):
                rows.append(_split_row(lines[j]))
                j += 1
            t = ["<table><tr>" + "".join(f"<th>{_inline(c)}</th>" for c in header) + "</tr>"]
            for r in rows:
                t.append("<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in r) + "</tr>")
            t.append("</table>")
            out.append("".join(t))
            i = j
            continue
        if re.match(r"^\s*([-*]|\d+\.)\s+", line):
            flush_para()
            ordered = bool(re.match(r"^\s*\d+\.", line))
            tag = "ol" if ordered else "ul"
            items: list[str] = []
            j = i
            while j < len(lines) and lines[j].strip():
                lm = re.match(r"^\s*(?:[-*]|\d+\.)\s+(.*)$", lines[j])
                if lm:
                    items.append(lm.group(1))
                elif items:
                    items[-1] += " " + lines[j].strip()
                j += 1
            out.append(f"<{tag}>" + "".join(f"<li>{_inline(x)}</li>" for x in items) + f"</{tag}>")
            i = j
            continue
        if stripped.startswith(">"):
            flush_para()
            quote: list[str] = []
            j = i
            while j < len(lines) and lines[j].strip().startswith(">"):
                quote.append(lines[j].strip().lstrip(">").strip())
                j += 1
            out.append("<blockquote>" + _inline(" ".join(quote)) + "</blockquote>")
            i = j
            continue
        if not stripped:
            flush_para()
        else:
            para.append(stripped)
        i += 1
    flush_para()
    return "\n".join(out)


def referenced_images(md: str) -> list[str]:
    return [m.group(2) for m in _IMG_RE.finditer(md)]


def html_to_pdf(body_html: str, pdf_path: Path, base_dir: Path) -> Path:
    """Render an HTML fragment to an A4 PDF. Image paths resolve against base_dir."""
    import fitz  # PyMuPDF

    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    archive = fitz.Archive(str(base_dir))
    story = fitz.Story(html=f"<html><body>{body_html}</body></html>", user_css=CSS, archive=archive)
    writer = fitz.DocumentWriter(str(pdf_path))
    mediabox = fitz.paper_rect("a4")
    where = mediabox + (50, 50, -50, -50)
    more = True
    while more:
        device = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(device)
        writer.end_page()
    writer.close()
    return pdf_path


def markdown_to_pdf(
    md_path: Path,
    pdf_path: Path | None = None,
    title: str | None = None,
    figures: list[dict[str, str]] | None = None,
) -> Path:
    """Write ``md_path`` as PDF and embed all figures.

    ``figures`` is an optional list of ``{"src": ..., "alt": ...}`` (paths relative
    to the report folder). Images in ``<report dir>/figures/`` that are neither
    referenced in the Markdown nor listed are appended too.
    """
    md_path = Path(md_path)
    base = md_path.parent
    pdf_path = Path(pdf_path) if pdf_path else md_path.with_suffix(".pdf")
    md = md_path.read_text(encoding="utf-8")
    body = markdown_to_html(md)
    if title and not md.lstrip().startswith("# "):
        body = f"<h1>{html.escape(title)}</h1>\n" + body

    seen = {Path(src).as_posix() for src in referenced_images(md)}
    extra: list[dict[str, str]] = []
    for fig in figures or []:
        if Path(fig["src"]).as_posix() not in seen:
            extra.append(fig)
            seen.add(Path(fig["src"]).as_posix())
    figdir = base / "figures"
    if figdir.is_dir():
        for img in sorted(figdir.iterdir()):
            rel = img.relative_to(base).as_posix()
            if img.suffix.lower() in IMAGE_EXTS and rel not in seen:
                extra.append({"src": rel, "alt": img.stem.replace("_", " ")})
                seen.add(rel)
    if extra:
        body += "\n<h2>Figures</h2>\n"
        for fig in extra:
            alt = html.escape(fig.get("alt", ""))
            body += f'<p><img src="{fig["src"]}" alt="{alt}"/><br/><span class="caption">{alt}</span></p>\n'
    return html_to_pdf(body, pdf_path, base)


def pdf_image_count(pdf_path: Path) -> int:
    """Number of embedded images in a PDF (used by tests)."""
    import fitz

    with fitz.open(str(pdf_path)) as doc:
        return sum(len(page.get_images(full=True)) for page in doc)
