"""Extract the original PDF URLs from the listing pages saved in EBU-listings/ and write them to original-urls.txt.

The BEU listing pages show a captcha to scripts, so they have to be saved from a browser.
The PDF downloads themselves work without captcha, so with --check every URL is tested.
"""

import re
import sys
import urllib.request
from pathlib import Path

LINK = re.compile(r'href="([^"]*/SharedDocs/Downloads/BEU/Untersuchungsberichte/[^"]*\.pdf[^"]*)"')

urls = {}
for page in sorted(Path("EBU-listings").glob("*.html")):
    for href in LINK.findall(page.read_text(encoding="utf-8")):
        while "&amp;" in href:  # the saved pages escape '&' twice
            href = href.replace("&amp;", "&")
        number = re.search(r"/(\d{3})_[^/]*\.pdf", href).group(1)
        if urls.get(number, href) != href:
            sys.exit(f"two different URLs for report {number}:\n  {urls[number]}\n  {href}")
        urls[number] = href

Path("original-urls.txt").write_text("".join(urls[n] + "\n" for n in sorted(urls)), encoding="utf-8")
print(f"wrote original-urls.txt with {len(urls)} URLs")

if "--check" in sys.argv:
    failed = 0
    for n in sorted(urls):
        # fetch only the first bytes, enough to see that a PDF is served
        request = urllib.request.Request(urls[n], headers={"Range": "bytes=0-1023", "User-Agent": "Mozilla/5.0"})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                ok = response.read(5) == b"%PDF-"
        except Exception as e:
            ok = False
            print(f"{n}: {e}")
        if not ok:
            failed += 1
            print(f"{n}: FAILED {urls[n]}")
    print(f"checked {len(urls)} URLs, {failed} failed")
