"""Write output/index.html, listing every report with links to its HTML and Markdown version."""

import re
from html import escape
from pathlib import Path


def display_name(pdf: Path) -> str:
    """'028_Bad_Endorf_-_Landl.pdf' -> '028 Bad Endorf - Landl'"""
    name = pdf.stem.replace("_", " ")
    name = re.sub(r"\s*-\s+-?\s*|\s+-\s*", " - ", name)  # '- -', ' -', '- ' -> ' - '
    return re.sub(r"\s+", " ", name).strip()


items = []
for pdf in sorted(Path("originals").glob("*.pdf")):
    n = pdf.name[:3]
    if not Path(f"output/{n}/{n}.html").exists():
        print(f"no output for {pdf.name}, skipping")
        continue
    items.append(
        f'  <li><a href="{n}/{n}.html">{escape(display_name(pdf))}</a>'
        f' (<a href="{n}/{n}.md">Markdown</a>)</li>'
    )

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
