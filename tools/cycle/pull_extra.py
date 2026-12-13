#!/usr/bin/env python3
"""Free data for the review page's newer sections: economy, credit, lock-in, resale listings, Western metros, NAHB.

Sources: FRED (BLS, Census, Fed, Treasury, U. of Michigan, Realtor.com, FHFA, Freddie Mac), FHFA National
Mortgage Database aggregate statistics, NAHB/Wells Fargo HMI special-question reports. Writes cycle/extra.json,
cycle/nmdb_outstanding_national.csv and cycle/nahb_splq.txt. Needs FRED_API_KEY. Free; no paid APIs.
"""
import csv, io, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request, zipfile

KEY = os.environ.get("FRED_API_KEY", "").strip()
UA = {"User-Agent": "Mozilla/5.0 (compatible; HousingSignalBoard/1.0; public-data research)"}
START = "2000-01-01"
LOG = []

def get(url, timeout=90, binary=False):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                b = r.read()
                return b if binary else b.decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code in (400, 403, 404, 410) or i == 3:
                raise
            time.sleep(5 * (i + 1))
        except Exception:
            if i == 3:
                raise
            time.sleep(5 * (i + 1))

def fred(path, **p):
    p.update({"api_key": KEY, "file_type": "json"})
    time.sleep(0.6)
    return json.loads(get("https://api.stlouisfed.org/fred" + path + "?" + urllib.parse.urlencode(p)))

def obs(sid, monthly=True, start=START):
    q = {"frequency": "m", "aggregation_method": "avg"} if monthly else {}
    o = fred("/series/observations", series_id=sid, observation_start=start, **q)["observations"]
    return [[x["date"][:7], float(x["value"])] for x in o if x["value"] not in (".", "")]

# National series: id -> (label, monthly-aggregate?, start)
NATIONAL = {
    "UNRATE": ("Unemployment rate", True, START),
    "PAYEMS": ("Nonfarm payrolls, thousands", True, START),
    "ICSA": ("Initial jobless claims, weekly, monthly average", True, START),
    "T10Y3M": ("10-year minus 3-month Treasury yield, monthly average", True, START),
    "DGS10": ("10-year Treasury yield, monthly average", True, START),
    "FEDFUNDS": ("Federal funds rate", True, START),
    "UMCSENT": ("University of Michigan consumer sentiment", True, START),
    "CPILFESL": ("Core consumer price index", True, START),
    "DRSFRMACBS": ("Delinquency rate on single-family residential mortgages, commercial banks (quarterly)", False, START),
    "ACTLISCOUUS": ("Realtor.com active listings, US", False, "2016-07-01"),
    "PRIREDCOUUS": ("Realtor.com listings with price reductions, US", False, "2016-07-01"),
    "MEDDAYONMARUS": ("Realtor.com median days on market, US", False, "2016-07-01"),
    "HSN1FW": ("New single-family homes sold, West (annual rate, thousands)", True, START),
    "HNFSUSNSAW": ("New homes for sale, West (thousands, NSA)", True, START),
}

METROS = [  # name, CBSA, FHFA division override, short search name
    ("Phoenix", "38060", None, "Phoenix-Mesa"),
    ("Las Vegas", "29820", None, "Las Vegas"),
    ("Los Angeles", "31080", "31084", "Los Angeles-Long Beach"),
    ("Inland Empire", "40140", None, "Riverside-San Bernardino"),
    ("San Diego", "41740", None, "San Diego"),
    ("Sacramento", "40900", None, "Sacramento"),
    ("Ventura County", "37100", None, "Oxnard-Thousand Oaks"),
    ("Denver", "19740", None, "Denver"),
    ("Salt Lake City", "41620", None, "Salt Lake City"),
]

def search(text, must, monthly=True, prefer_sa=None):
    res = fred("/series/search", search_text=text, limit=60, order_by="popularity", sort_order="desc").get("seriess", [])
    cands = [s for s in res if all(m.lower() in s["title"].lower() for m in must)
             and (not monthly or s["frequency_short"] == "M")]
    if prefer_sa:
        cands.sort(key=lambda s: s["seasonal_adjustment_short"] != prefer_sa)
    return cands[0] if cands else None

OVERRIDES = {"Ventura County": {"payrolls": ["SMS06371000000000001"], "permits_1unit": ["OXNA106BP1FH", "OXNA106BP1FHSA", "OXNA111BP1FH"]}}

def metro_series(name, cbsa, fhfa, short):
    out = {}
    for k, ids in OVERRIDES.get(name, {}).items():
        for sid in ids:
            try:
                out[k] = {"id": sid, "title": "override", "sa": "", "obs": obs(sid, monthly=False)}
                LOG.append("%-14s %-15s %s override ok (%d)" % (name, k, sid, len(out[k]["obs"]))); break
            except Exception as e:
                LOG.append("%-14s %-15s %s override FAILED %s" % (name, k, sid, e))
    direct = {"listings": "ACTLISCOU" + cbsa, "price_reduced": "PRIREDCOU" + cbsa, "days_on_market": "MEDDAYONMAR" + cbsa,
              "list_price": "MEDLISPRI" + cbsa, "hpi": "ATNHPIUS" + (fhfa or cbsa) + "Q"}
    for k, sid in direct.items():
        try:
            out[k] = {"id": sid, "obs": obs(sid, monthly=False, start="1990-01-01" if k == "hpi" else "2016-07-01")}
            LOG.append("%-14s %-15s %s ok (%d)" % (name, k, sid, len(out[k]["obs"])))
        except Exception as e:
            LOG.append("%-14s %-15s %s FAILED %s" % (name, k, sid, e))
    finds = {
        "permits_1unit": ("1-Unit Structures for " + short, ["1-unit", short.split("-")[0], "msa"], None),
        "unemployment": ("Unemployment Rate in " + short, ["unemployment rate in", short.split("-")[0], "msa"], "NSA"),
        "payrolls": ("All Employees: Total Nonfarm in " + short, ["total nonfarm", short.split("-")[0], "msa"], "SA"),
    }
    for k, (text, must, sa) in finds.items():
        if k in out:
            continue
        try:
            s = search(text, must, prefer_sa=sa)
            if not s:
                LOG.append("%-14s %-15s NOT FOUND for '%s'" % (name, k, text)); continue
            out[k] = {"id": s["id"], "title": s["title"], "sa": s["seasonal_adjustment_short"], "obs": obs(s["id"], monthly=False)}
            LOG.append("%-14s %-15s %s  %s [%s] (%d)" % (name, k, s["id"], s["title"], s["seasonal_adjustment_short"], len(out[k]["obs"])))
        except Exception as e:
            LOG.append("%-14s %-15s FAILED %s" % (name, k, e))
    return out

def nmdb():
    """National outstanding-mortgage interest rate shares from FHFA's NMDB aggregate statistics."""
    page = get("https://www.fhfa.gov/data/national-mortgage-database-aggregate-statistics")
    links = sorted(set(re.findall(r'href="([^"]+\.(?:zip|csv))"', page)))
    LOG.append("NMDB links: " + " | ".join(l for l in links if "outstanding" in l.lower()))
    pick = [l for l in links if "outstanding" in l.lower() and "national" in l.lower() and "wide" not in l.lower()]
    if not pick:
        LOG.append("NMDB: no national outstanding file found"); return
    url = pick[0] if pick[0].startswith("http") else "https://www.fhfa.gov" + pick[0]
    raw = get(url, binary=True, timeout=180)
    text = None
    if url.endswith(".zip"):
        z = zipfile.ZipFile(io.BytesIO(raw)); name = [n for n in z.namelist() if n.endswith(".csv")][0]
        text = z.read(name).decode("utf-8", "replace")
    else:
        text = raw.decode("utf-8", "replace")
    rows = list(csv.reader(io.StringIO(text)))
    head = rows[0]
    keep = [head] + [r for r in rows[1:] if any(c.strip().upper() in ("USA", "NATIONAL", "UNITED STATES") for c in r[:4])]
    LOG.append("NMDB: %s, %d rows total, %d national; header: %s" % (url, len(rows) - 1, len(keep) - 1, head))
    with open("cycle/nmdb_outstanding_national.csv", "w", newline="") as fh:
        csv.writer(fh).writerows(keep)

def nahb():
    """HMI special-question reports: the HISTORY tables carry monthly price-cut and incentive shares."""
    txt = []
    try:
        import pdfplumber
    except ImportError:
        LOG.append("NAHB: pdfplumber missing"); return
    months = ["November", "October", "September", "August", "July", "June"]
    tried = 0
    for m_i, mon in enumerate(months):
        nxt = {"November": "2026/12", "October": "2026/11", "September": "2026/10", "August": "2026/09", "July": "2026/08", "June": "2026/07"}[mon]
        for up in (nxt,):
            url = "https://eyeonhousing.org/wp-content/uploads/%s/HMI%s2026-SplQ-Survey-Report-EXTERNAL-FINAL.pdf" % (up, mon)
            tried += 1
            try:
                raw = get(url, binary=True, timeout=60)
                if not raw.startswith(b"%PDF"):
                    continue
                with pdfplumber.open(io.BytesIO(raw)) as pdf:
                    pages = [p.extract_text() or "" for p in pdf.pages[:12]]
                txt.append("=== %s\n%s" % (url, "\n".join(pages)))
                LOG.append("NAHB: got %s" % url)
                break
            except Exception:
                continue
        if txt:
            break
    LOG.append("NAHB: tried %d URLs, got %d" % (tried, len(txt)))
    # HMI headline history
    try:
        page = get("https://www.nahb.org/news-and-economics/housing-economics/indices/housing-market-index")
        xls = sorted(set(re.findall(r'href="([^"]+\.xlsx?)"', page)))
        LOG.append("NAHB HMI files: " + " | ".join(xls[:12]))
        for x in xls:
            if "t1" in x.lower() or "hist" in x.lower():
                url = x if x.startswith("http") else "https://www.nahb.org" + x
                b = get(url, binary=True)
                os.makedirs("cycle/raw", exist_ok=True)
                fn = "cycle/raw/" + url.split("/")[-1].split("?")[0]
                open(fn, "wb").write(b); LOG.append("NAHB HMI saved " + fn)
                break
    except Exception as e:
        LOG.append("NAHB HMI page FAILED %s" % e)
    if txt:
        open("cycle/nahb_splq.txt", "w").write("\n\n".join(txt))

def main():
    if not KEY:
        sys.exit("FRED_API_KEY is not set")
    os.makedirs("cycle", exist_ok=True)
    out = {"pulled": time.strftime("%Y-%m-%d"), "national": {}, "metros": {}}
    for sid, (label, monthly, start) in NATIONAL.items():
        try:
            out["national"][sid] = {"label": label, "obs": obs(sid, monthly=monthly, start=start)}
            o = out["national"][sid]["obs"]; LOG.append("%-14s %4d points, %s to %s" % (sid, len(o), o[0][0], o[-1][0]))
        except Exception as e:
            LOG.append("%-14s FAILED %s" % (sid, e))
    for name, cbsa, fh, short in METROS:
        out["metros"][name] = {"cbsa": cbsa, "series": metro_series(name, cbsa, fh, short)}
    for fn in (nmdb, nahb):
        try:
            fn()
        except Exception as e:
            LOG.append("%s FAILED %s" % (fn.__name__, e))
    out["log"] = LOG
    with open("cycle/extra.json", "w") as fh:
        json.dump(out, fh, separators=(",", ":"))
    print("\n".join(LOG))

if __name__ == "__main__":
    main()
