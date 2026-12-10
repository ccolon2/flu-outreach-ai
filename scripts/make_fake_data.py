"""Generate SYNTHETIC, deliberately messy source files.
Every member, name and number here is invented. No real data is used."""
import random, csv, datetime as dt
from pathlib import Path

random.seed(2026)
RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

N = 2400
REGIONS = ["Columbus", "Cleveland", "Cincinnati", "Dayton", "Toledo"]
REGION_BASE = {"Columbus": .30, "Cleveland": .24, "Cincinnati": .29, "Dayton": .27, "Toledo": .22}
AGE_GROUPS = [("18-34", .22), ("35-49", .27), ("50-64", .35), ("65+", .46)]
LANGS = [("English", .82), ("Spanish", .13), ("Somali", .05)]
FIRST = ["Ana","Ben","Carla","Dev","Elena","Femi","Grace","Hugo","Iris","Jamal","Kim","Luis","Maya","Nate","Olga","Priya","Quinn","Rosa","Sam","Tia"]
LAST = ["Alvarez","Brooks","Chen","Diaz","Evans","Fofana","Garcia","Hassan","Ito","Johnson","Khan","Lopez","Moore","Nguyen","Ortiz","Patel","Reyes","Smith","Turner","Warsame"]
CHANNEL_LIFT = {"Letter": .05, "Text": .10, "Call": .15}
SEND = dt.date(2026, 10, 1)

def pick(weighted):
    r, acc = random.random(), 0
    for v, w in weighted:
        acc += w
        if r <= acc: return v
    return weighted[-1][0]

members = []
for i in range(1, N + 1):
    age_group, age_base = random.choice(AGE_GROUPS)
    lo, hi = {"18-34": (18, 34), "35-49": (35, 49), "50-64": (50, 64), "65+": (65, 80)}[age_group]
    dob = dt.date(2026 - random.randint(lo, hi), random.randint(1, 12), random.randint(1, 28))
    m = dict(num=i, first=random.choice(FIRST), last=random.choice(LAST), dob=dob,
             region=random.choice(REGIONS), age_group=age_group, age_base=age_base,
             lang=pick(LANGS), pref=random.choice(["Phone", "Mail", "SMS", "Email"]))
    # ~25% get no outreach (comparison group); the rest get one channel
    m["channel"] = random.choices([None, "Letter", "Text", "Call"], [.25, .35, .25, .15])[0]
    m["status"] = None
    if m["channel"]:
        fail = {"Letter": .08, "Text": .06, "Call": .30}[m["channel"]]
        m["status"] = "failed" if random.random() < fail else "ok"
    p = (REGION_BASE[m["region"]] + age_base) / 2
    if m["status"] == "ok":
        lift = CHANNEL_LIFT[m["channel"]]
        if m["lang"] != "English" and m["channel"] == "Letter": lift = .01  # English-only letters barely help
        p += lift
    m["got_shot"] = random.random() < p
    m["shot_date"] = SEND + dt.timedelta(days=random.randint(3, 75)) if m["got_shot"] else None
    members.append(m)

def fmt_dob(d):
    return random.choice([d.strftime("%m/%d/%Y"), d.isoformat(), d.strftime("%d-%b-%y")])

# 1) CRM export: prefixed IDs, mixed date formats, county instead of city, blanks
with open(RAW / "crm_member_export.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Member_ID", "First Nm", "Last Nm", "DOB", "County/City", "Pref Contact", "Lang", "Phone #"])
    for m in members:
        w.writerow([f"CS-{m['num']:06d}", m["first"], m["last"].upper() if random.random() < .2 else m["last"],
                    fmt_dob(m["dob"]), m["region"] if random.random() > .1 else m["region"].lower() + " ",
                    m["pref"], m["lang"] if random.random() > .05 else "",
                    f"(555) {random.randint(100,999)}-{random.randint(1000,9999)}"])

# 2) Outreach log from the campaign tool: bare numeric IDs, inconsistent channel names
CH_ALIASES = {"Letter": ["Letter", "LTR", "mail - letter"], "Text": ["SMS", "Text", "txt"], "Call": ["Outbound Call", "CALL", "phone"]}
with open(RAW / "outreach_log_FLU26.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["mbr_id", "campaign", "chnl", "sent_dt", "delivery_status", "asset_id"])
    for m in members:
        if not m["channel"]: continue
        sent = SEND + dt.timedelta(days=random.randint(0, 6))
        status = "Delivered" if m["status"] == "ok" else {"Letter": "Returned mail", "Text": "Undeliverable", "Call": "No answer"}[m["channel"]]
        asset = {"Letter": "DAM-4471 Flu Letter EN", "Text": "DAM-4480 Flu SMS", "Call": "DAM-4482 Call Script"}[m["channel"]]
        w.writerow([str(m["num"]), "FLU26-A", random.choice(CH_ALIASES[m["channel"]]), sent.strftime("%m/%d/%Y"), status, asset])

# 3) Pharmacy/medical claims extract: different ID format, CPT codes, unrelated claims mixed in
FLU_CPT = ["90686", "90688", "90674", "90682", "90694"]
OTHER_CPT = ["99213", "99214", "80053", "85025", "J3490", "99395"]
rows = []
for m in members:
    mid = f"{m['num']:06d}-A"
    if m["got_shot"]:
        rows.append([mid, m["shot_date"].strftime("%Y%m%d"), random.choice(FLU_CPT), random.choice(["01 PHARMACY", "11 OFFICE", "50 FQHC"]), f"{random.uniform(18,45):.2f}"])
    for _ in range(random.choices([0, 1, 2], [.5, .35, .15])[0]):
        d = dt.date(2026, 9, 1) + dt.timedelta(days=random.randint(0, 100))
        rows.append([mid, d.strftime("%Y%m%d"), random.choice(OTHER_CPT), random.choice(["11 OFFICE", "22 OUTPATIENT"]), f"{random.uniform(40,300):.2f}"])
random.shuffle(rows)
with open(RAW / "claims_extract_q4.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["MEMBER_NBR", "SVC_DT", "PROC_CD", "POS", "PAID_AMT"])
    w.writerows(rows)

# 4) Outside ad agency weekly report: preamble lines, rupees, a totals row, odd headers
ADS_WEIGHT = {"Columbus": 1.4, "Cleveland": 0.6, "Cincinnati": 1.2, "Dayton": 0.9, "Toledo": 0.5}
with open(RAW / "agency_google_ads_report.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Campaign Performance Report - Client: Health Plan Flu Awareness"])
    w.writerow(["Generated by agency analytics team. Currency: INR"])
    w.writerow([])
    w.writerow(["Week", "Location (City)", "Impr.", "Clicks", "Cost (INR)", "Conv."])
    tot = [0, 0, 0, 0]
    for wk in range(8):
        start = SEND + dt.timedelta(weeks=wk)
        for r in REGIONS:
            impr = int(random.uniform(9000, 14000) * ADS_WEIGHT[r])
            clicks = int(impr * random.uniform(.011, .02))
            cost = round(clicks * random.uniform(55, 80), 2)
            conv = int(clicks * random.uniform(.03, .07))
            w.writerow([start.strftime("%d/%m/%Y"), f"{r}, Ohio, United States", f"{impr:,}", clicks, f"₹{cost:,.2f}", conv])
            tot = [tot[0]+impr, tot[1]+clicks, tot[2]+cost, tot[3]+conv]
    w.writerow(["Total", "", f"{tot[0]:,}", tot[1], f"₹{tot[2]:,.2f}", tot[3]])

print("wrote", [p.name for p in RAW.iterdir()])
