"""Build the Guidance Track Record layout preview from the board's own stylesheet.

Usage: python3 make_preview.py <board index.html> <guidance.json> <out.html>
The section markup and the GTR_* render functions are written to move into the
board (index.html + summary.js) unchanged once a layout is chosen.
"""
import json, re, sys
sys.path.insert(0, ".")
import score

board_html, ledger_path, out_path = sys.argv[1:4]
board = open(board_html).read()
styles = re.findall(r"<style[^>]*>(.*?)</style>", board, re.S)
fonts = re.search(r'<link href="https://fonts\.googleapis\.com/css2[^"]+" rel="stylesheet">', board).group(0)
L = json.load(open(ledger_path))
results = score.score_all(L)

COLS = [f"FY{y} Q{q}" for y in (24, 25, 26) for q in (1, 2, 3, 4)]


def fmt(v, unit):
    if v is None: return ""
    if unit == "homes": return f"{v:,.0f}"
    if unit == "usd_b": return f"${v:.3f}".rstrip("0").rstrip(".") + "B" if round(v, 2) != v else f"${v:.2f}B"
    return f"{v:.2f}".rstrip("0").rstrip(".") + "%"


def rng(lo, hi, unit):
    return fmt(lo, unit) if lo == hi else f"{fmt(lo, unit)} to {fmt(hi, unit)}"


builders = []
for r in results:
    co = L["companies"][r["co"]]
    rows = {"volume": [None] * 12, "margin": [None] * 12}
    for q in L["quarters"]:
        if q["co"] != r["co"] or q["fq"] not in COLS: continue
        unit = co[q["metric"]]["unit"]
        out = "pending" if q["actual"] is None else score.outcome(q["lo"], q["hi"], q["actual"])
        mid = (q["lo"] + q["hi"]) / 2
        gap = None
        if q["actual"] is not None:
            gap = round((q["actual"] - mid) / mid * 100, 1) if q["metric"] == "volume" else round(q["actual"] - mid, 2)
        rows[q["metric"]][COLS.index(q["fq"])] = {
            "fq": q["fq"], "lo": q["lo"], "hi": q["hi"], "act": q["actual"], "out": out, "gap": gap,
            "promised": rng(q["lo"], q["hi"], unit), "reported": fmt(q["actual"], unit) if q["actual"] is not None else "not reported yet",
            "src_g": q["guide_src"], "src_a": q["act_src"],
            "ver": bool(q["guide_verified"] and (q["actual"] is None or q["act_verified"])), "note": q.get("note", "")}
    fy = []
    aunit = co["annual"]["unit"]
    for a in sorted([a for a in L["annual_actuals"] if a["co"] == r["co"]], key=lambda a: a["fy"]):
        gs = sorted([g for g in L["annual_guides"] if g["co"] == r["co"] and g["fy"] == a["fy"]], key=lambda g: g["date"])
        if not gs: continue
        first = (gs[0]["lo"] + gs[0]["hi"]) / 2
        last = (gs[-1]["lo"] + gs[-1]["hi"]) / 2
        fy.append({"fy": a["fy"], "open": a["actual"] is None, "first": rng(gs[0]["lo"], gs[0]["hi"], aunit),
                   "first_mid": first, "final": fmt(a["actual"], aunit) if a["actual"] is not None else None,
                   "latest": rng(gs[-1]["lo"], gs[-1]["hi"], aunit),
                   "gap": round(((a["actual"] if a["actual"] is not None else last) - first) / first * 100, 1),
                   "path": [{"date": g["date"], "pct": round(((g["lo"] + g["hi"]) / 2 - first) / first * 100, 2),
                             "range": rng(g["lo"], g["hi"], aunit), "src": g["src"]} for g in gs]})
    vol_cells = [c for c in r["cells"] if c["metric"] == "volume"]
    gm_cells = [c for c in r["cells"] if c["metric"] == "margin"]
    cnt = lambda cs, o: sum(c["outcome"] == o for c in cs)
    done = [f for f in fy if not f["open"]]
    worst = max(done, key=lambda f: abs(f["gap"])) if done else None
    # Plain-English finding, templated from the numbers
    if r["short"] == 0:
        finding = (f"Never fell short. Beat its margin promise in {cnt(gm_cells, 'beat')} of {len(gm_cells)} quarters, "
                   f"by {abs(r['lean_margin_pts']):.1f} points on average: a reliable floor, a conservative number.")
    elif r["lean_label"] == "Misses often":
        finding = (f"Fell short on {r['short']} of {r['promises']} promises, {cnt(vol_cells, 'short')} on "
                   f"{co['volume']['label'].lower()} and {cnt(gm_cells, 'short')} on margin. Its margin calls average out "
                   f"almost exactly ({r['lean_margin_pts']:+.2f} points).".replace("(-", "(\u2212"))
    else:
        w = worst
        a = next(x for x in L["annual_actuals"] if x["co"] == r["co"] and x["fy"] == w["fy"])
        pr = (lambda v: f"${v:.2f}B") if aunit == "usd_b" else (lambda v: f"{v:,.0f}")
        finding = (f"Closest on the next quarter (off {r['avg_volume_gap_pct']:.1f}% on {co['volume']['label'].lower()}, "
                   f"{r['avg_margin_gap_pts']:.1f} points on margin), but its full-year forecast slid: "
                   f"{w['fy']} started at a {pr(w['first_mid'])} midpoint and ended at {pr(a['actual'])}, "
                   f"{abs(w['gap']):.0f}% {'lower' if w['gap'] < 0 else 'higher'}.")
    builders.append({
        "co": r["co"], "name": co["name"], "fye": co["fye"], "vol_label": co["volume"]["label"],
        "gm_label": co["margin"]["label"], "vol_unit": co["volume"]["unit"], "score": r["score"], "parts": r["parts"],
        "promises": r["promises"], "beat": r["beat"], "on": r["on"], "short": r["short"],
        "vol_gap": r["avg_volume_gap_pct"], "gm_gap": r["avg_margin_gap_pts"], "lean_vol": r["lean_volume_pct"],
        "lean_gm": r["lean_margin_pts"], "label": r["lean_label"], "finding": finding, "rows": rows, "fy": fy,
        "kept": r["beat"] + r["on"],
        "fy_avg_gap": round(sum(abs(f2["gap"]) for f2 in r["full_year"] if not f2["open"]) /
                            len([f2 for f2 in r["full_year"] if not f2["open"]]), 1) if done else None})

best, worst_b = builders[0], builders[-1]
headline = (f"{best['name']} kept {'all ' if best['short'] == 0 else ''}{best['kept']} of {best['promises']} promises. "
            f"{worst_b['name']} fell short on {worst_b['short']} of {worst_b['promises']}.").replace("kept all 22 of 22", "kept all 22")
headline = re.sub(r"kept all (\d+) of \1", r"kept all \1", headline)
for i, b in enumerate(builders):
    b["rank"] = i + 1
    b["kept_pct"] = round(100 * b["kept"] / b["promises"], 1)
fyg = [b["fy_avg_gap"] for b in builders if b["fy_avg_gap"] is not None]
avg = {"score": round(sum(b["score"] for b in builders) / len(builders), 1),
       "fy_gap": round(sum(fyg) / len(fyg), 1) if fyg else None,
       "kept_pct_mean": round(sum(b["kept_pct"] for b in builders) / len(builders), 1),
       "kept_pct": round(100 * sum(b["kept"] for b in builders) / sum(b["promises"] for b in builders)),
       "vol_gap": round(sum(b["vol_gap"] for b in builders) / len(builders), 1),
       "gm_gap": round(sum(b["gm_gap"] for b in builders) / len(builders), 2)}
ledger_rows = []
for q in sorted(L["quarters"], key=lambda q: (q["co"], q["period_end"], q["metric"])):
    unit = L["companies"][q["co"]][q["metric"]]["unit"]
    ledger_rows.append([L["companies"][q["co"]]["name"], q["fq"], "Homes" if unit == "homes" else ("Revenue" if unit == "usd_b" else "Margin"),
                        rng(q["lo"], q["hi"], unit), fmt(q["actual"], unit) if q["actual"] is not None else "pending",
                        q["guide_src"] or "", q["act_src"] or "", "yes" if q["guide_verified"] and (q["actual"] is None or q["act_verified"]) else "check"])
unverified = sum(1 for r in ledger_rows if r[-1] == "check")
DATA = {"cols": COLS, "builders": builders, "avg": avg, "headline": headline, "ledger": ledger_rows,
        "unverified": unverified, "updated": L["updated"]}

css_board = "\n".join(styles)
page = open("preview_template.html").read()
page = (page.replace("/*__BOARD_CSS__*/", css_board).replace("<!--__FONTS__-->", fonts)
        .replace("__DATA__", json.dumps(DATA, ensure_ascii=False).replace("</", "<\\/")))
open(out_path, "w").write(page)
print("wrote", out_path, len(page), "bytes;", "headline:", headline)
for b in builders: print(" ", b["name"], b["score"], "|", b["finding"])
