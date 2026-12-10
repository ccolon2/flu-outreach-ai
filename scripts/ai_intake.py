"""Step 1 - AI intake (review step).
Claude read the first lines of each raw file and proposed how to map it to our standard
schema. Those proposals are saved in mappings/ (the prompt is in prompts/intake_prompt.md).
This script checks that every raw file has a mapping and that each mapping only uses the
approved, safe transforms, then prints what Claude found so a person can review it.
No API key is needed."""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW, MAPS = ROOT / "data" / "raw", ROOT / "mappings"

STANDARD_SCHEMA = {
    "members":  ["member_id", "region", "dob", "language", "preferred_contact"],
    "outreach": ["member_id", "campaign", "channel", "sent_date", "delivered", "asset_id"],
    "claims":   ["member_id", "service_date", "procedure_code"],
    "ads":      ["week_start", "region", "impressions", "clicks", "cost", "currency", "conversions"],
}
SAFE_TRANSFORMS = {"member_id_digits", "date", "trim_title", "channel_normalize", "delivered_flag",
                   "number", "money", "city_from_location", "keep"}

def check(mapping, name):
    problems = []
    st = mapping.get("source_type")
    if st not in STANDARD_SCHEMA:
        return [f"unknown source_type {st!r}"]
    missing = set(STANDARD_SCHEMA[st]) - set(mapping["columns"])
    if missing: problems.append(f"missing columns: {sorted(missing)}")
    for col, spec in mapping["columns"].items():
        if spec["transform"] not in SAFE_TRANSFORMS:
            problems.append(f"{col}: transform {spec['transform']!r} is not on the approved list")
    return problems

def main():
    ok = True
    for f in sorted(RAW.glob("*.csv")):
        path = MAPS / (f.stem + ".json")
        if not path.exists():
            print(f"!! {f.name}: no mapping yet. Use prompts/intake_prompt.md with Claude, then save the JSON to {path.name}")
            ok = False; continue
        m = json.loads(path.read_text())
        problems = check(m, f.name)
        status = "OK" if not problems else "NEEDS REVIEW"
        print(f"\n{f.name} -> {m['source_type']}  [{status}]")
        print(f"   {m['summary']}")
        for issue in m.get("issues", []):
            print(f"   - {issue}")
        for p in problems:
            print(f"   !! {p}")
        ok = ok and not problems
    if not ok:
        sys.exit("\nFix the mappings above before running the pipeline.")
    print("\nAll mappings use approved transforms. Next: python3 scripts/pipeline.py")

if __name__ == "__main__":
    main()
