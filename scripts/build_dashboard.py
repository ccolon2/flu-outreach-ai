"""Step 4 - inject results into the dashboard template -> output/dashboard.html"""
import csv, json
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"
j = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
raw = {}
for f in sorted((ROOT / "data" / "raw").glob("*.csv")):
    with open(f, encoding="utf-8") as fh:
        raw[f.name] = [r for _, r in zip(range(8), csv.reader(fh))]
html = (ROOT / "dashboard" / "template.html").read_text()
html = (html.replace("__RESULTS__", j(json.loads((OUT / "results.json").read_text())))
            .replace("__MEMBERS__", j(json.loads((OUT / "members_compact.json").read_text())))
            .replace("__RAW__", j(raw)))
(OUT / "dashboard.html").write_text(html)
(ROOT / "index.html").write_text(html)  # copy served by GitHub Pages
print("wrote output/dashboard.html", len(html) // 1024, "KB")
