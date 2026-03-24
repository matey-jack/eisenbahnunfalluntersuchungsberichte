import time
from os import mkdir
from pathlib import Path

from datalab_sdk import DatalabClient
from datalab_sdk.models import ConvertOptions

client = DatalabClient()  # Uses DATALAB_API_KEY env var

for pdf in sorted(Path("originals").glob("*.pdf"))[:20]:
    filename = pdf.name
    prefix = filename[:3]
    targetDir = f"output/{prefix}"

    if Path(targetDir).exists():
        print(f"skipping {filename}")
        continue

    mkdir(targetDir, 0o755)
    print(f"processing {filename}")
    start = time.time()

    result = client.convert(pdf, options=ConvertOptions(output_format="markdown,html"))
    result.save_output(f"{targetDir}/{prefix}")

    print(f"  done in {time.time() - start:.1f}s")

