"""Steps 2-3 - clean each source with its Claude mapping, join by member, compute results.
Writes output/clean_*.csv and output/results.json (what the dashboard reads)."""
import csv, json, re, datetime as dt
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW, MAPS, OUT = ROOT / "data" / "raw", ROOT / "mappings", ROOT / "output"
OUT.mkdir(exist_ok=True)
INR_PER_USD = 84.0            # assumed fixed rate for the demo
CAMPAIGN_START, CAMPAIGN_END = dt.date(2026, 10, 1), dt.date(2026, 11, 30)

def parse_date(v, formats):
    v = v.strip()
    for f in formats:
        try:
            d = dt.datetime.strptime(v, f).date()
            if f.endswith("%y") and d.year > 2026: d = d.replace(year=d.year - 100)
            return d
        except ValueError: pass
    return None

def apply(spec, row):
    src, t, p = spec.get("from"), spec["transform"], spec.get("params", {})
    v = row.get(src, "") if src else p.get("value", "")
    if t == "member_id_digits":
        digits = re.sub(r"\D", "", v); return int(digits) if digits else None
    if t == "date": return parse_date(v, p["formats"])
    if t == "trim_title": return v.strip().title()
    if t == "channel_normalize": return p["map"].get(v.strip())
    if t == "delivered_flag": return v.strip() in p["delivered_values"]
    if t == "number": return float(re.sub(r"[^\d.]", "", v) or 0)
    if t == "money": return float(re.sub(r"[^\d.]", "", v) or 0)
    if t == "city_from_location": return v.split(",")[0].strip().title()
    v = v.strip()
    return v or p.get("fill_blank", "")

def load(stem):
    m = json.loads((MAPS / f"{stem}.json").read_text())
    with open(RAW / f"{stem}.csv", encoding="utf-8") as f:
        lines = f.readlines()[m["skip_lines"]:]
    rows, dropped = [], 0
    for r in csv.DictReader(lines):
        if m["drop_rows_where"] and all(r.get(k) == v for k, v in m["drop_rows_where"].items()):
            dropped += 1; continue
        rows.append({c: apply(s, r) for c, s in m["columns"].items()})
    return m, rows, dropped

def age_group(dob):
    a = (CAMPAIGN_START - dob).days // 365
    return "18-34" if a < 35 else "35-49" if a < 50 else "50-64" if a < 65 else "65+"

mem_map, members, _ = load("crm_member_export")
out_map, outreach, _ = load("outreach_log_FLU26")
clm_map, claims, _ = load("claims_extract_q4")
ads_map, ads, ads_dropped = load("agency_google_ads_report")

flu_codes = set(clm_map["columns"]["procedure_code"]["params"]["flu_vaccine_codes"])
first_shot = {}
for c in claims:
    if c["procedure_code"] in flu_codes and CAMPAIGN_START <= c["service_date"] <= CAMPAIGN_END:
        first_shot[c["member_id"]] = min(c["service_date"], first_shot.get(c["member_id"], dt.date.max))
send = {o["member_id"]: o for o in outreach}

joined = []
for m in members:
    o = send.get(m["member_id"])
    shot = first_shot.get(m["member_id"])
    if o and shot and shot < o["sent_date"]: shot_after = False   # shot came before the message
    else: shot_after = shot is not None
    group = "Not contacted" if not o else ("Reached" if o["delivered"] else "Not reached")
    joined.append(dict(member_id=m["member_id"], region=m["region"], age_group=age_group(m["dob"]),
                       language=m["language"] or "Unknown", channel=o["channel"] if o else "None",
                       group=group, got_flu_shot=shot_after, shot_date=shot.isoformat() if shot else ""))

with open(OUT / "joined_members.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(joined[0])); w.writeheader(); w.writerows(joined)

def rate(rows):
    n = len(rows); k = sum(r["got_flu_shot"] for r in rows)
    return {"n": n, "shots": k, "rate": round(k / n, 4) if n else None}

def by(rows, key):
    g = defaultdict(list)
    for r in rows: g[r[key]].append(r)
    return {k: rate(v) for k, v in sorted(g.items())}

reached = [r for r in joined if r["group"] == "Reached"]
control = [r for r in joined if r["group"] == "Not contacted"]

ads_by_region = defaultdict(lambda: {"impressions": 0, "clicks": 0, "cost_usd": 0.0, "conversions": 0})
for a in ads:
    d = ads_by_region[a["region"]]
    d["impressions"] += a["impressions"]; d["clicks"] += a["clicks"]
    d["cost_usd"] += a["cost"] / INR_PER_USD; d["conversions"] += a["conversions"]
for d in ads_by_region.values(): d["cost_usd"] = round(d["cost_usd"], 2)

ids = lambda rows: {r["member_id"] for r in rows}
claim_ids = ids(claims)
results = {
    "generated": dt.date.today().isoformat(),
    "campaign": {"id": "FLU26-A", "window": [CAMPAIGN_START.isoformat(), CAMPAIGN_END.isoformat()], "inr_per_usd": INR_PER_USD},
    "intake": {k: {"rows": len(rows), **{x: mp[x] for x in ("source_type", "summary", "issues", "generated_by", "skip_lines", "drop_rows_where")},
                   "columns": {c: {"from": s["from"], "transform": s["transform"]} for c, s in mp["columns"].items()}}
               for k, mp, rows in [("crm_member_export.csv", mem_map, members), ("outreach_log_FLU26.csv", out_map, outreach),
                                   ("claims_extract_q4.csv", clm_map, claims), ("agency_google_ads_report.csv", ads_map, ads)]},
    "join": {"members": len(members), "outreach_matched": len(ids(outreach) & ids(members)), "outreach_rows": len(outreach),
             "claims_members_matched": len(claim_ids & ids(members)), "claims_members": len(claim_ids),
             "flu_shot_claims": sum(c["procedure_code"] in flu_codes for c in claims), "claims_rows": len(claims),
             "ads_total_rows_dropped": ads_dropped},
    "headline": {"reached": rate(reached), "not_contacted": rate(control), "not_reached": rate([r for r in joined if r["group"] == "Not reached"]),
                 "overall": rate(joined)},
    "by_channel_reached": by(reached, "channel"),
    "by_region": {reg: {"reached": rate([r for r in reached if r["region"] == reg]),
                        "not_contacted": rate([r for r in control if r["region"] == reg])} for reg in sorted({r["region"] for r in joined})},
    "by_age_group": {a: {"reached": rate([r for r in reached if r["age_group"] == a]),
                         "not_contacted": rate([r for r in control if r["age_group"] == a])} for a in ["18-34", "35-49", "50-64", "65+"]},
    "letter_by_language": {lang: {"letter_reached": rate([r for r in reached if r["channel"] == "Letter" and r["language"] == lang]),
                                  "not_contacted": rate([r for r in control if r["language"] == lang])}
                           for lang in ["English", "Spanish", "Somali"]},
    "ads_by_region": dict(sorted(ads_by_region.items())),
    "region_rate_all": by(joined, "region"),
}
(OUT / "results.json").write_text(json.dumps(results, indent=2))
compact = [[r["member_id"], r["region"], r["age_group"], r["language"], r["channel"], r["group"], int(r["got_flu_shot"])] for r in joined]
(OUT / "members_compact.json").write_text(json.dumps({"fields": ["id", "region", "age_group", "language", "channel", "group", "flu_shot"], "rows": compact}, separators=(",", ":")))
h = results["headline"]
print("reached", h["reached"], "\nnot contacted", h["not_contacted"], "\nnot reached", h["not_reached"])
print("channel", results["by_channel_reached"]); print("letter_by_language", json.dumps(results["letter_by_language"]))
print("join", results["join"]); print("ads", json.dumps(results["ads_by_region"]))
