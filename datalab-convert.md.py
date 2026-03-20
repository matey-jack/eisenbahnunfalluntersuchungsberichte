from os import mkdir

from datalab_sdk import DatalabClient

filename = "032_Bad Lausick.pdf"
prefix = filename[:3]
targetDir = f"output/{prefix}"
mkdir(targetDir, 0o755)

client = DatalabClient()  # Uses DATALAB_API_KEY env var

# Convert PDF to markdown
result = client.convert("originals/" + filename)
print(result.markdown)

# Save output and images
result.save_output(targetDir + "/" + prefix)

