#!/usr/bin/env python3
"""Count Unicode characters (codepoint > 0x7F) in output/*.md files."""

import glob
from collections import Counter

files = sorted(glob.glob("aws-textract-output/*.md"))
if not files:
    print("No files found in output/*.md")
    exit(1)

# Per-file character counts and file sizes
file_counts: dict[str, Counter] = {}
file_sizes: dict[str, int] = {}

IGNORE = set("äöüÄÖÜß§€")
ESCAPES = {'\r': '\\r', '\n': '\\n'}

def fmt_ch(ch):
    return ESCAPES.get(ch, ch)

for path in files:
    text = open(path, encoding="utf-8", errors="replace").read()
    file_sizes[path] = len(text)
    file_counts[path] = Counter(ch for ch in text if (ord(ch) > 0x7F or ch in '\r\n') and ch not in IGNORE)

# Global totals
global_counts: Counter = Counter()
for c in file_counts.values():
    global_counts.update(c)

total_chars = sum(global_counts.values())

# Print global frequency table
print(f"{'Char':<6} {'Codepoint':<12} {'Count':>10} {'Freq%':>8}")
print("-" * 40)
for ch, count in global_counts.most_common():
    cp = f"U+{ord(ch):04X}"
    freq = count / total_chars * 100
    print(f"{fmt_ch(ch):<6} {cp:<12} {count:>10,} {freq:>7.3f}%")

# Global proportion per character (normalized by total size of all files)
total_size = sum(file_sizes.values())
global_prop = {ch: count / total_size for ch, count in global_counts.items()}

# Per-file deviation analysis
print("\n--- Deviations > 30% from global proportion (by file) ---\n")

deviations = []
for path in files:
    counts = file_counts[path]
    fsize = file_sizes[path]
    if fsize == 0:
        continue
    for ch, global_p in global_prop.items():
        file_p = counts.get(ch, 0) / fsize
        if global_p == 0 or global_counts[ch] < 25:
            continue
        deviation = (file_p - global_p) / global_p  # relative deviation
        if deviation > 0.30:
            deviations.append((path, ch, global_p, file_p, deviation))

# Sort by abs deviation descending
deviations.sort(key=lambda x: -abs(x[4]))

if not deviations:
    print("No deviations > 30% found.")
else:
    print(f"{'File':<40} {'Ch':<5} {'Codepoint':<12} {'Global%':>8} {'File%':>8} {'Dev%':>8}")
    print("-" * 87)
    for path, ch, gp, fp, dev in deviations:
        short = path.replace("output/", "")
        cp = f"U+{ord(ch):04X}"
        print(f"{short:<40} {fmt_ch(ch):<5} {cp:<12} {gp*100:>7.3f}% {fp*100:>7.3f}% {dev*100:>+7.1f}%")
