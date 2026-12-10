"""Step 1 - AI intake.
For each raw file, send Claude the first few lines and ask it to identify the source
and map its columns to our standard schema, using only a fixed list of safe transforms.
If ANTHROPIC_API_KEY is not set, the saved mapping from an earlier Claude run in
mappings/ is used, so the demo runs offline."""
import json, os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW, MAPS = ROOT / "data" / "raw", ROOT / "mappings"

STANDARD_SCHEMA = {
    "members":  ["member_id", "region", "dob", "language", "preferred_contact"],
    "outreach": ["member_id", "campaign", "channel", "sent_date", "delivered", "asset_id"],
    "claims":   ["member_id", "service_date", "procedure_code"],
    "ads":      ["week_start", "region", "impressions", "clicks", "cost", "currency", "conversions"],
}
TRANSFORMS = ["member_id_digits", "date", "trim_title", "channel_normalize", "delivered_flag",
              "number", "money", "city_from_location", "keep"]

PROMPT = """You are a data intake assistant for a health plan analytics team.
Below are the first lines of a file from an unknown internal or vendor system.
1. Decide which source it is: one of {sources}.
2. Map each needed standard column to the raw column it comes from.
3. Pick ONE transform per column from this list only: {transforms}.
   For "date" give the strptime format(s). For "channel_normalize" give a map of raw value -> Letter|Text|Call.
   For "delivered_flag" list the raw values that mean delivered.
4. Say how many lines to skip before the header, and any rows to drop (e.g. totals).
5. List data quality issues a human should know about.
Standard schema: {schema}
Return JSON only: {{"source_type","skip_lines","drop_rows_where","columns":{{std_col:{{"from","transform","params"}}}},"issues":[...],"summary"}}

File name: {name}
First lines:
{sample}"""

def ask_claude(name, sample):
    import anthropic  # pip install anthropic
    msg = anthropic.Anthropic().messages.create(
        model=os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-5"), max_tokens=2000,
        messages=[{"role": "user", "content": PROMPT.format(
            sources=list(STANDARD_SCHEMA), transforms=TRANSFORMS, schema=json.dumps(STANDARD_SCHEMA),
            name=name, sample=sample)}])
    text = msg.content[0].text
    return json.loads(text[text.find("{"): text.rfind("}") + 1])

def main():
    live = bool(os.environ.get("ANTHROPIC_API_KEY"))
    for f in sorted(RAW.glob("*.csv")):
        sample = "".join(f.open(encoding="utf-8").readlines()[:8])
        out = MAPS / (f.stem + ".json")
        if live:
            mapping = ask_claude(f.name, sample)
            mapping["generated_by"] = "Claude (live run)"
            out.write_text(json.dumps(mapping, indent=2, ensure_ascii=False))
        else:
            mapping = json.loads(out.read_text())
        print(f"{f.name:32s} -> {mapping['source_type']:9s} [{mapping['generated_by']}]  {mapping['summary']}")

if __name__ == "__main__":
    main()
