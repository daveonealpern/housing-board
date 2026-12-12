"""Automatic entry of builder results into the Guidance Track Record ledger (guidance.json).

When a builder files a new earnings release (8-K Item 2.02, exhibit 99), Claude reads it
(and, for builders that guide on the call, the call transcript when one can be fetched)
and returns:
  - the reported figure for each pending promise the release covers (homes, margin, revenue),
  - the final full-year figure when a fiscal year has closed,
  - any new next-quarter and full-year guidance,
each with the exact sentence or table line it came from.

Nothing is written on Claude's word alone. Every figure must appear in its quoted line, and
the quoted line must appear in the source text, the same machine check used when the ledger
was built by hand. Rows that pass are written with "auto": true and the release accession in
the source; anything that fails is left for a person and reported as one issue on the board.
The release text is saved under tools/track-record/sources/<TICKER>/ (transcripts as short
excerpts only) so every auto entry has its audit trail.

Called from fetch.py's main() before pull_track_record(). David approved Dec 12, 2026.
Cost: one Claude call per release, about 40 a year, well under $1 a month.
"""
import datetime
import json
import os
import re
import urllib.request

LEDGER = "guidance.json"
SRC_DIR = os.path.join("tools", "track-record", "sources")
CALL_WINDOW_DAYS = 10          # keep looking for the call transcript this long after a release
EXTRA = {"HOV": "Hovnanian Enterprises", "DFH": "Dream Finders Homes"}   # not in fetch.BUILDERS

PROMPT = """You are entering one homebuilder's reported results and guidance into a ledger that scores
whether builders do what they tell investors. Read the source text and return JSON only.

Company: {name} ({ticker}). Fiscal year ends {fye}.
Volume metric: "{vol_label}" in unit {vol_unit}{vol_basis}.
Margin metric: "{gm_label}", a percent{gm_basis}.
Full-year metric: "{fy_label}" in unit {fy_unit}.
Units: "homes" = a count of homes; "pct" = a percent number such as 25.3; "usd_m" = millions of
dollars (1,450 for $1.45 billion); "usd_b" = billions of dollars (1.45 for $1.45 billion).

PENDING PROMISES (fill each one this source reports a result for):
{pending}

FISCAL YEARS AWAITING A FINAL FIGURE:
{pending_fy}

Return:
{{
 "actuals": [{{"fq": "FY26 Q4", "metric": "volume" or "margin", "value": number, "quote": "exact line"}}],
 "fy_actuals": [{{"fy": "FY26", "value": number, "quote": "exact line"}}],
 "quarter_guides": [{{"fq": "FY27 Q1", "period_end": "YYYY-MM", "metric": "volume" or "margin",
                      "lo": number, "hi": number, "quote": "exact line"}}],
 "annual_guides": [{{"fy": "FY27", "lo": number, "hi": number, "quote": "exact line"}}],
 "notes": "anything a reviewer should know, or empty"
}}

Rules:
- Use the figure the company itself compares with its guidance; follow the basis notes above
  (for example an adjusted margin when the guide was adjusted). Never compute a figure.
- quote: copy the shortest exact run of text from the source that contains the number, word for
  word, at most 300 characters. Table rows count; copy them as they appear.
- A point guide ("approximately 1,650 homes") has lo = hi.
- quarter_guides are only for the next fiscal quarter after the one just reported; annual_guides
  only for full fiscal years. period_end is the year and month the guided quarter ends.
- Leave out anything the source does not state. Empty lists are fine.

SOURCE ({src_kind}):
{text}
"""


def _norm(s):
    s = str(s or "").replace("’", "'").replace("—", "-").replace("–", "-").replace("\xa0", " ")
    return re.sub(r"\s+", " ", s).strip().lower()


def _nums(s):
    return [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*\.?\d*", str(s or ""))]


def _has(quote, value, unit):
    """True when the quoted line carries the value (allowing $ millions vs billions)."""
    if value is None:
        return False
    cands = {round(float(value), 4)}
    if unit == "usd_m":
        cands.add(round(float(value) / 1000, 4))
    if unit == "usd_b":
        cands.add(round(float(value) * 1000, 4))
    return any(abs(n - c) < 1e-6 for n in _nums(quote) for c in cands)


def _in_source(quote, text):
    q = _norm(quote)
    return len(q) >= 8 and q in _norm(text)


def _fiscal_end(fye, fy):
    """End date of fiscal year 'FY26' for a company whose fiscal year ends 'Oct 31'."""
    mon = datetime.datetime.strptime(fye.split()[0][:3], "%b").month
    y = 2000 + int(fy[2:4])
    nxt = datetime.date(y + (mon == 12), (mon % 12) + 1, 1)
    return nxt - datetime.timedelta(days=1)


def _save_source(tk, name, text):
    d = os.path.join(SRC_DIR, tk)
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, name)
    if not os.path.exists(path):
        with open(path, "w") as fh:
            fh.write(text)
    return path


def _transcript(F, tk, fq):
    """The call transcript for fiscal quarter 'FY26 Q4' from roic.ai's predictable URL, or None."""
    m = re.match(r"FY(\d\d) Q([1-4])", fq or "")
    if not m or tk == "DFH":          # roic.ai's DFH pages hold another builder's calls
        return None, None
    url = "https://www.roic.ai/quote/%s/transcripts/20%s-year/%s-quarter" % (tk, m.group(1), m.group(2))
    try:
        req = urllib.request.Request(url, headers=F.YAHOO_HEADERS)
        with urllib.request.urlopen(req, timeout=60) as r:
            text = F.strip_html(r.read(4000000).decode("utf-8", "ignore"))
        text = re.sub(r"[ \t]+", " ", text)
        if len(text) < 5000 or "operator" not in text.lower():
            return None, None
        return text, url
    except Exception:
        return None, None


def _latest_releases(F, builders, tickers):
    """{ticker: earnings_8k} for every ledger builder, looking up the two that fetch.py does not track."""
    out = {b["ticker"]: b.get("earnings_8k") for b in builders if b.get("earnings_8k")}
    missing = [t for t in tickers if t not in out]
    if missing:
        try:
            idx = F.get_json("https://www.sec.gov/files/company_tickers.json", headers={"User-Agent": F.SEC_UA})
            look = {v["ticker"]: str(v["cik_str"]).zfill(10) for v in idx.values()}
            for t in missing:
                if t in look:
                    sub = F.get_json("https://data.sec.gov/submissions/CIK%s.json" % look[t], headers=F.SEC_HEADERS)
                    e = F.latest_earnings_8k(look[t], sub.get("filings", {}).get("recent", {}))
                    if e:
                        out[t] = e
        except Exception as e:
            F.note("Track Record auto entry: SEC lookup for %s failed (%s)" % (", ".join(missing), e))
    return out


def _pending(G, tk, filed):
    """Promises this release can settle: quarters ended before it was filed, years closed before it."""
    qs = [q for q in G["quarters"] if q["co"] == tk and q.get("actual") is None
          and q.get("period_end", "9999") <= filed[:7]]
    fye = G["companies"][tk].get("fye", "Dec 31")
    fys = [a for a in G["annual_actuals"] if a["co"] == tk and a.get("actual") is None
           and _fiscal_end(fye, a["fy"]).isoformat() < filed]
    return qs, fys


def _ask(F, tk, c, qs, fys, text, kind):
    vb = (" (" + c["volume"]["basis"] + ")") if c["volume"].get("basis") else ""
    gb = (" (" + c["margin"]["basis"] + ")") if (c.get("margin") or {}).get("basis") else ""
    pend = "\n".join("- %s %s: guided %s to %s (%s)" % (q["fq"], q["metric"], q["lo"], q["hi"], q.get("note", "") or q.get("guide_src", ""))
                     for q in qs) or "- none"
    pfy = "\n".join("- %s" % a["fy"] for a in fys) or "- none"
    prompt = PROMPT.format(name=c["name"], ticker=tk, fye=c.get("fye", "Dec 31"),
                           vol_label=c["volume"]["label"], vol_unit=c["volume"]["unit"], vol_basis=vb,
                           gm_label=(c.get("margin") or {}).get("label", "Gross margin"), gm_basis=gb,
                           fy_label=c["annual"]["label"], fy_unit=c["annual"].get("unit", c["volume"]["unit"]),
                           pending=pend, pending_fy=pfy, src_kind=kind, text=text[:90000])
    return F.parse_json_reply(F.anthropic(prompt, 3000)) or {}


def _apply(G, tk, c, got, text, src, kind_type, today, qs, fys, filed=None):
    """Write every figure that passes the machine check; return (written, problems)."""
    written, problems = [], []
    vunit, funit = c["volume"]["unit"], c["annual"].get("unit", c["volume"]["unit"])
    by_key = {(q["fq"], q["metric"]): q for q in qs}
    for a in got.get("actuals") or []:
        q = by_key.get((a.get("fq"), a.get("metric")))
        unit = "pct" if a.get("metric") == "margin" else vunit
        if not q:
            continue
        if not (_in_source(a.get("quote"), text) and _has(a.get("quote"), a.get("value"), unit)):
            problems.append("%s %s %s" % (a.get("fq"), a.get("metric"), a.get("value"))); continue
        q.update({"actual": float(a["value"]) if unit == "pct" or unit.startswith("usd") else int(round(float(a["value"]))),
                  "act_src": src, "act_type": kind_type, "act_verified": True, "act_checked": today, "auto": True,
                  "act_quote": a["quote"][:300]})
        written.append("%s %s" % (a["fq"], a["metric"]))
    fy_by = {f["fy"]: f for f in fys}
    for a in got.get("fy_actuals") or []:
        f = fy_by.get(a.get("fy"))
        if not f:
            continue
        if not (_in_source(a.get("quote"), text) and _has(a.get("quote"), a.get("value"), funit)):
            problems.append("%s full year %s" % (a.get("fy"), a.get("value"))); continue
        f.update({"actual": float(a["value"]) if funit.startswith("usd") else int(round(float(a["value"]))),
                  "src": src, "src_type": kind_type, "verified": True, "checked": today, "auto": True,
                  "quote": a["quote"][:300]})
        written.append("%s full year" % a["fy"])
    for g in got.get("quarter_guides") or []:
        unit = "pct" if g.get("metric") == "margin" else vunit
        if g.get("metric") not in ("volume", "margin") or not re.match(r"FY\d\d Q[1-4]$", str(g.get("fq"))) \
                or not re.match(r"\d{4}-\d\d$", str(g.get("period_end"))):
            continue
        if any(q["co"] == tk and q["fq"] == g["fq"] and q["metric"] == g["metric"] for q in G["quarters"]):
            continue                                   # already in the ledger; never overwrite
        if not (_in_source(g.get("quote"), text) and _has(g.get("quote"), g.get("lo"), unit) and _has(g.get("quote"), g.get("hi"), unit)):
            problems.append("%s %s guide" % (g.get("fq"), g.get("metric"))); continue
        G["quarters"].append({"co": tk, "fq": g["fq"], "period_end": g["period_end"], "metric": g["metric"],
                              "lo": float(g["lo"]) if unit != "homes" else int(g["lo"]),
                              "hi": float(g["hi"]) if unit != "homes" else int(g["hi"]),
                              "actual": None, "guide_src": src, "guide_type": kind_type, "guide_verified": True,
                              "guide_checked": today, "auto": True, "guide_quote": g["quote"][:300],
                              "act_src": "Pending", "act_type": None, "act_verified": False})
        written.append("%s %s guide" % (g["fq"], g["metric"]))
    for g in got.get("annual_guides") or []:
        if not re.match(r"FY\d\d$", str(g.get("fy"))):
            continue
        if any(a["co"] == tk and a["fy"] == g["fy"] and a.get("lo") == g.get("lo") and a.get("hi") == g.get("hi")
               for a in G["annual_guides"]):
            continue                                   # same range already recorded
        if not (_in_source(g.get("quote"), text) and _has(g.get("quote"), g.get("lo"), funit) and _has(g.get("quote"), g.get("hi"), funit)):
            problems.append("%s full-year guide" % g.get("fy")); continue
        conv = (lambda v: float(v)) if funit.startswith("usd") else (lambda v: int(round(float(v))))
        G["annual_guides"].append({"co": tk, "fy": g["fy"], "date": filed or today,
                                   "lo": conv(g["lo"]), "hi": conv(g["hi"]), "src": src, "src_type": kind_type,
                                   "verified": True, "checked": today, "auto": True, "quote": g["quote"][:300]})
        if not any(a["co"] == tk and a["fy"] == g["fy"] for a in G["annual_actuals"]):
            G["annual_actuals"].append({"co": tk, "fy": g["fy"], "actual": None,
                                        "src": "Pending: entered automatically when the year is reported",
                                        "src_type": None, "verified": False})
        written.append("%s full-year guide" % g["fy"])
    return written, problems


def run(F, builders, dry_run=False, only=None):
    """Enter new results for every ledger builder with an unread release. Returns a short log."""
    if not F.ANTHROPIC_KEY or F.BILLING["anthropic"].get("status") not in ("ok", "low"):
        return []
    with open(LEDGER) as fh:
        G = json.load(fh)
    state = G.setdefault("auto", {})
    today = F.TODAY.isoformat()
    tickers = [t for t, c in G["companies"].items() if c.get("group", "builder") == "builder"]
    rels = _latest_releases(F, builders, tickers)
    log, changed = [], False
    for tk in tickers:
        if only and tk not in only:
            continue
        e, st, c = rels.get(tk), state.get(tk) or {}, G["companies"][tk]
        if not e:
            continue
        age = (F.TODAY - datetime.date.fromisoformat(e["filed"])).days
        new_release = st.get("acc") != e["acc"]
        call_retry = (not new_release) and st.get("need_call") and age <= CALL_WINDOW_DAYS
        if not (new_release or call_retry or dry_run):
            continue
        qs, fys = _pending(G, tk, e["filed"])
        fq = (qs[0]["fq"] if qs else None)
        written, problems, notes = [], [], []
        if new_release or dry_run:
            text = F.eightk_text(e["url"], limit=120000)
            if text.startswith("(text unavailable"):
                F.note("Track Record auto entry: could not read %s's release (%s)" % (tk, e["acc"])); continue
            src = "%s release %s (SEC Ex. 99.1, %s, auto)" % (fq or "Latest", e["filed"], e["acc"])
            got = _ask(F, tk, c, qs, fys, text, "earnings release")
            if dry_run:
                log.append({"ticker": tk, "pending": [(q["fq"], q["metric"]) for q in qs], "got": got}); continue
            w, p = _apply(G, tk, c, got, text, src, "filing", today, qs, fys, e["filed"])
            written += w; problems += p; notes.append(got.get("notes") or "")
            _save_source(tk, "%s_release_%s.txt" % (e["filed"], e["acc"]), "SOURCE: %s\n\n%s\n" % (e["url"], text))
        # Builders that guide on the call: look for next-quarter guidance in the transcript
        has_q_guide = any(q["co"] == tk and q.get("period_end", "") > e["filed"][:7] for q in G["quarters"])
        guides_on_call = re.search(r"\bcall\b", c["volume"].get("basis", "") + json.dumps(
            [q.get("guide_src", "") for q in G["quarters"] if q["co"] == tk][-4:]), re.I)
        still_pending = bool(_pending(G, tk, e["filed"])[0])
        if guides_on_call and (not has_q_guide or still_pending) and fq:
            tx, url = _transcript(F, tk, fq)
            if tx:
                qs2, fys2 = _pending(G, tk, e["filed"])
                got2 = _ask(F, tk, c, qs2, fys2, tx, "earnings call transcript")
                w2, p2 = _apply(G, tk, c, got2, tx, "%s call %s (transcript, %s, auto)" % (fq, e["filed"], url),
                                "transcript", today, qs2, fys2, e["filed"])
                written += w2; problems += p2
                quotes = [x.get("quote", "") for k in ("actuals", "quarter_guides", "annual_guides", "fy_actuals")
                          for x in (got2.get(k) or [])]
                _save_source(tk, "transcript_%s_auto.txt" % fq.replace(" ", "_"),
                             "SOURCE: %s\nCALL: %s\nQuoted lines only (excerpt of a copyrighted transcript)\n\n%s\n"
                             % (url, fq, "\n".join("- " + q for q in quotes if q)))
            st["need_call"] = bool(_pending(G, tk, e["filed"])[0]) or \
                not any(q["co"] == tk and q.get("period_end", "") > e["filed"][:7] for q in G["quarters"])
        else:
            st["need_call"] = False
        st.update({"acc": e["acc"], "filed": e["filed"], "checked": today,
                   "written": sorted(set((st.get("written") or []) + written)) if not new_release else written})
        state[tk] = st
        changed = True
        if written:
            log.append("%s: %s" % (tk, ", ".join(written)))
        if problems:
            F.note("Track Record: %s figures not confirmed in the source, left for a manual check: %s"
                   % (tk, "; ".join(problems)))
    if changed and not dry_run:
        G["updated"] = today
        with open(LEDGER, "w") as fh:
            fh.write(json.dumps(G, indent=1, ensure_ascii=False) + "\n")
    for line in log:
        print("  " + (line if isinstance(line, str) else json.dumps(line)[:2000]))
    return log


def selftest(F, builders, tickers):
    """Re-enter each builder's latest release as if its figures were still pending, without
    writing, and compare with the hand-checked ledger. Run before trusting the automation."""
    import copy
    with open(LEDGER) as fh:
        G0 = json.load(fh)
    rels = _latest_releases(F, builders, tickers)
    for tk in tickers:
        e = rels.get(tk)
        if not e:
            print("%s: no release found" % tk); continue
        G = copy.deepcopy(G0)
        c = G["companies"][tk]
        hits = lambda s: e["acc"] in str(s or "") or (" " + e["filed"]) in str(s or "")
        truth = {}
        for q in G["quarters"]:
            if q["co"] == tk and hits(q.get("act_src")):
                truth[("act", q["fq"], q["metric"])] = q["actual"]; q["actual"] = None
        for a in G["annual_actuals"]:
            if a["co"] == tk and hits(a.get("src")):
                truth[("fy", a["fy"])] = a["actual"]; a["actual"] = None
        for q in [q for q in G["quarters"] if q["co"] == tk and hits(q.get("guide_src"))]:
            truth[("qg", q["fq"], q["metric"])] = (q["lo"], q["hi"]); G["quarters"].remove(q)
        for a in [a for a in G["annual_guides"] if a["co"] == tk and hits(a.get("src"))]:
            truth[("ag", a["fy"])] = (a["lo"], a["hi"]); G["annual_guides"].remove(a)
        qs, fys = _pending(G, tk, e["filed"])
        text = F.eightk_text(e["url"], limit=120000)
        got = _ask(F, tk, c, qs, fys, text, "earnings release")
        w, p = _apply(G, tk, c, got, text, "test", "filing", "test", qs, fys, e["filed"])
        found = {}
        for q in G["quarters"]:
            if q["co"] == tk and q.get("act_src") == "test":
                found[("act", q["fq"], q["metric"])] = q["actual"]
            if q["co"] == tk and q.get("guide_src") == "test":
                found[("qg", q["fq"], q["metric"])] = (q["lo"], q["hi"])
        for a in G["annual_actuals"]:
            if a["co"] == tk and a.get("src") == "test":
                found[("fy", a["fy"])] = a["actual"]
        for a in G["annual_guides"]:
            if a["co"] == tk and a.get("src") == "test":
                found[("ag", a["fy"])] = (a["lo"], a["hi"])
        keys = sorted(set(truth) | set(found), key=str)
        ok = sum(1 for k in keys if k in truth and k in found and truth[k] == found[k])
        print("%s release %s: %d of %d hand-entered figures matched; problems: %s" % (tk, e["filed"], ok, len(truth), p or "none"))
        for k in keys:
            if truth.get(k) != found.get(k):
                print("   %s  hand=%s  auto=%s" % (k, truth.get(k), found.get(k)))
