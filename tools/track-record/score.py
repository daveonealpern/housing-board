"""Guidance Track Record scoring, written to move into fetch.py unchanged.

Score = 40 x hit rate + 20 x volume accuracy + 20 x margin accuracy + 20 x full-year accuracy
  hit rate          share of quarterly promises met or beaten
  volume accuracy   1 - (avg |actual - guide mid| / mid) / 10%, floored at 0
  margin accuracy   1 - (avg |actual - guide mid| in points) / 1.0 pt, floored at 0
  full-year acc.    1 - (avg |final - first full-year mid| / first mid) / 10%, finished years only
A beat counts as a gap in the accuracy terms; the signed average ("lean") is reported apart.
"""
import json, sys


def outcome(lo, hi, act):
    if act > hi: return "beat"
    if act < lo: return "short"
    return "on"


def score_company(led, tk):
    q = [r for r in led["quarters"] if r["co"] == tk and r["actual"] is not None]
    res = {"co": tk, "promises": len(q), "beat": 0, "on": 0, "short": 0}
    gaps = {"volume": [], "margin": []}
    signed = {"volume": [], "margin": []}
    cells = []
    for r in q:
        o = outcome(r["lo"], r["hi"], r["actual"])
        res[o] += 1
        mid = (r["lo"] + r["hi"]) / 2
        if r["metric"] == "volume":
            g = (r["actual"] - mid) / mid * 100           # percent
        else:
            g = r["actual"] - mid                          # points
        gaps[r["metric"]].append(abs(g)); signed[r["metric"]].append(g)
        cells.append({"fq": r["fq"], "metric": r["metric"], "outcome": o, "lo": r["lo"], "hi": r["hi"],
                      "actual": r["actual"], "gap": round(g, 2),
                      "verified": r["guide_verified"] and r["act_verified"]})
    avg = lambda xs: sum(xs) / len(xs) if xs else 0.0
    hit = (res["beat"] + res["on"]) / res["promises"]
    vol_gap, gm_gap = avg(gaps["volume"]), avg(gaps["margin"])
    fy = []
    for a in led["annual_actuals"]:
        if a["co"] != tk: continue
        guides = sorted([g for g in led["annual_guides"] if g["co"] == tk and g["fy"] == a["fy"]], key=lambda g: g["date"])
        if not guides: continue
        first = (guides[0]["lo"] + guides[0]["hi"]) / 2
        path = [round(((g["lo"] + g["hi"]) / 2 - first) / first * 100, 2) for g in guides]
        row = {"fy": a["fy"], "first_mid": first, "final": a["actual"], "path": path, "open": a["actual"] is None}
        if a["actual"] is not None:
            row["gap"] = round((a["actual"] - first) / first * 100, 2)
        fy.append(row)
    done = [r["gap"] for r in fy if not r["open"]]
    fy_gap = avg([abs(x) for x in done])
    parts = {
        "kept": 40 * hit,
        "volume": 20 * max(0.0, 1 - vol_gap / 10),
        "margin": 20 * max(0.0, 1 - gm_gap / 1.0),
        "full_year": 20 * max(0.0, 1 - fy_gap / 10),
    }
    res.update({
        "score": round(sum(parts.values()), 1),
        "parts": {k: round(v, 1) for k, v in parts.items()},
        "hit_rate": round(hit, 3),
        "avg_volume_gap_pct": round(vol_gap, 2), "avg_margin_gap_pts": round(gm_gap, 2),
        "lean_volume_pct": round(avg(signed["volume"]), 2), "lean_margin_pts": round(avg(signed["margin"]), 2),
        "full_year": fy, "cells": cells,
    })
    miss_share = res["short"] / res["promises"]
    if miss_share >= 0.30: res["lean_label"] = "Misses often"
    elif res["beat"] / res["promises"] >= 0.5 and res["lean_volume_pct"] > 0 and res["lean_margin_pts"] > 0:
        res["lean_label"] = "Guides conservatively"
    else: res["lean_label"] = "Close to the line"
    return res


def score_all(led):
    out = [score_company(led, tk) for tk in led["companies"]]
    out.sort(key=lambda r: -r["score"])
    return out


if __name__ == "__main__":
    led = json.load(open(sys.argv[1]))
    for r in score_all(led):
        p = r["parts"]
        print(f"{r['co']:4} score {r['score']:5.1f}  parts {p['kept']:.1f}/{p['volume']:.1f}/{p['margin']:.1f}/{p['full_year']:.1f}"
              f"  met {r['beat']+r['on']}/{r['promises']}  b/o/s {r['beat']}/{r['on']}/{r['short']}"
              f"  gaps {r['avg_volume_gap_pct']}% {r['avg_margin_gap_pts']}pt  lean {r['lean_volume_pct']:+}% {r['lean_margin_pts']:+}pt"
              f"  FY {[ (f['fy'], f.get('gap')) for f in r['full_year']]}  [{r['lean_label']}]")
