"""Write output/index.html, listing every report with links to its HTML and Markdown version and the original PDF.

Reports come from originals/ (local PDFs) and original-urls.txt (written by extract-urls.py).
Reports that are only in original-urls.txt (not downloaded/converted yet) are listed with the PDF link only.
"""

import re
from html import escape
from pathlib import Path
from urllib.parse import unquote, urlsplit


def display_name(filename: str) -> str:
    """'028_Bad_Endorf_-_Landl.pdf' -> '028 Bad Endorf - Landl'"""
    name = filename.removesuffix(".pdf").replace("_", " ")
    name = re.sub(r"\s*-\s+-?\s*|\s+-\s*", " - ", name)  # '- -', ' -', '- ' -> ' - '
    return re.sub(r"\s+", " ", name).strip()


# report number -> file name; local names have proper umlauts, so they win over the URL names
names = {}
pdf_urls = {}
for url in Path("original-urls.txt").read_text(encoding="utf-8").split():
    filename = unquote(urlsplit(url).path.rsplit("/", 1)[1])
    pdf_urls[filename[:3]] = url
    names[filename[:3]] = filename
for pdf in Path("originals").glob("*.pdf"):
    names[pdf.name[:3]] = pdf.name

items = []
for n in sorted(names):
    title = escape(display_name(names[n]))
    links = []
    if Path(f"output/{n}/{n}.html").exists():
        title = f'<a href="{n}/{n}.html">{title}</a>'
        links.append(f'<a href="{n}/{n}.md">Markdown</a>')
    if n in pdf_urls:
        links.append(f'<a href="{escape(pdf_urls[n])}">PDF der BEU</a>')
    else:
        print(f"no PDF URL for {names[n]}")
    items.append(f"  <li>{title} ({', '.join(links)})</li>")

Path("output/index.html").write_text(f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Eisenbahnunfalluntersuchungsberichte</title>
<style>
  body {{ font-family: sans-serif; max-width: 50em; margin: 2em auto; padding: 0 1em; line-height: 1.5; }}
  ol {{ list-style: none; padding: 0; }}
</style>
</head>
<body>
<h1>Eisenbahnunfalluntersuchungsberichte</h1>
<ol>
{chr(10).join(items)}
</ol>
</body>
</html>
""", encoding="utf-8")

print(f"wrote output/index.html with {len(items)} reports")
