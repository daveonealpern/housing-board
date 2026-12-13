#!/usr/bin/env python3
"""Long-run housing cycle series, monthly from January 2000, for the board's cycle charts.

All public U.S. government data (Census and HUD New Residential Sales and Construction, BLS CPI
and earnings, Census household income, NBER recession dates), retrieved from FRED. Writes cycle/series.json. Needs FRED_API_KEY.
"""
import json, os, sys, time, urllib.parse, urllib.request

KEY = os.environ.get("FRED_API_KEY", "").strip()
START = "2000-01-01"
SERIES = {
    "HSN1F":      "New single-family homes sold (annual rate, thousands)",
    "MSPNHSUS":   "Median price of new homes sold (dollars)",
    "CPIAUCSL":   "Consumer price index (for inflation adjustment)",
    "MSACSR":     "Months' supply of new homes for sale",
    "HNFSEPUSSA": "New homes for sale, total (thousands)",
    "NHFSEPCS":   "New homes for sale: completed (thousands)",
    "NHFSEPUCS":  "New homes for sale: under construction (thousands)",
    "NHFSEPNTS":  "New homes for sale: not started (thousands)",
    "PERMIT1":    "Single-family permits (annual rate, thousands)",
    "HOUST1F":    "Single-family starts (annual rate, thousands)",
    "UNDCON1USA": "Single-family homes under construction (thousands)",
    "COMPU1USA":  "Single-family completions (annual rate, thousands)",
    "NHSDPNSS":   "New homes sold before construction started (annual rate, thousands)",
    "NHSDPUCS":   "New homes sold while under construction (annual rate, thousands)",
    "NHSDPCS":    "New homes sold after completion (annual rate, thousands)",
    "MORTGAGE30US": "30-year fixed mortgage rate (percent)",
    "USREC":      "NBER recession indicator",
    # Native frequency (FRED cannot turn annual or quarterly data into monthly)
    "MEHOINUSA646N":  "Median household income, current dollars (annual)",
    "LES1252881500Q": "Median usual weekly earnings, full-time workers, current dollars (quarterly)",
}
NATIVE = {"MEHOINUSA646N", "LES1252881500Q"}

def fred(path, **p):
    p.update({"api_key": KEY, "file_type": "json"})
    url = "https://api.stlouisfed.org/fred" + path + "?" + urllib.parse.urlencode(p)
    for i in range(4):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return json.load(r)
        except Exception as e:
            if i == 3:
                raise
            time.sleep(5 * (i + 1))

def main():
    if not KEY:
        sys.exit("FRED_API_KEY is not set")
    out = {"start": START, "pulled": time.strftime("%Y-%m-%d"), "series": {}, "missing": []}
    for sid, label in SERIES.items():
        try:
            meta = fred("/series", series_id=sid)["seriess"][0]
            q = {} if sid in NATIVE else {"frequency": "m", "aggregation_method": "avg"}
            obs = fred("/series/observations", series_id=sid, observation_start=START, **q)["observations"]
            pts = [[o["date"][:7], float(o["value"])] for o in obs if o["value"] not in (".", "")]
            out["series"][sid] = {"label": label, "title": meta.get("title"), "units": meta.get("units_short"),
                                  "sa": meta.get("seasonal_adjustment_short"), "last_updated": meta.get("last_updated", "")[:10],
                                  "obs": pts}
            print("%-12s %4d points, %s to %s" % (sid, len(pts), pts[0][0] if pts else "-", pts[-1][0] if pts else "-"))
        except Exception as e:
            out["missing"].append(sid); print("%-12s FAILED: %s" % (sid, e))
        time.sleep(0.7)
    os.makedirs("cycle", exist_ok=True)
    with open("cycle/series.json", "w") as fh:
        json.dump(out, fh, separators=(",", ":"))
    print("wrote cycle/series.json; missing:", out["missing"])

if __name__ == "__main__":
    main()
