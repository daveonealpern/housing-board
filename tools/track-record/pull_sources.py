"""One-off source pull for the Guidance Track Record.

Saves, for each ticker, the full text of every earnings release (the exhibit 99
behind each Item 2.02 8-K) since SINCE, plus the California passages of the
latest 10-K, so guidance and results can be read from the filings themselves.
Optionally saves the guidance sentences from call transcripts listed in
transcripts.json (excerpts only, never a whole transcript).

Run by .github/workflows/gtr-sources.yml (the workspace that edits this repo
cannot reach sec.gov). Output goes to tools/track-record/sources/<TICKER>/.
No API keys, no paid services: SEC EDGAR and public transcript pages only.
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(ROOT, "..", "..")))
import fetch  # noqa: E402  (reuses the collector's SEC helpers and user agent)

TICKERS = [t.strip().upper() for t in os.environ.get("TICKERS", "").split(",") if t.strip()]
SINCE = os.environ.get("SINCE", "2023-06-01")
MODE = os.environ.get("MODE", "filings")          # filings | transcripts | both
OUT = os.path.join(ROOT, "sources")
H = fetch.SEC_HEADERS


def save(tk, name, text):
    d = os.path.join(OUT, tk)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, name), "w") as fh:
        fh.write(text)


def submissions(cik):
    sub = fetch.get_json("https://data.sec.gov/submissions/CIK%010d.json" % int(cik), headers=H)
    blocks = [sub["filings"]["recent"]]
    for f in sub["filings"].get("files", []):
        if f.get("filingTo", "9999") >= SINCE:
            time.sleep(0.2)
            blocks.append(fetch.get_json("https://data.sec.gov/submissions/" + f["name"], headers=H))
    rows = []
    for b in blocks:
        for i, form in enumerate(b["form"]):
            rows.append({"form": form, "filed": b["filingDate"][i], "acc": b["accessionNumber"][i],
                         "items": b.get("items", [""] * len(b["form"]))[i] or "",
                         "doc": b["primaryDocument"][i], "period": b.get("reportDate", [""] * len(b["form"]))[i]})
    return rows


def pull_filings(tk, cik):
    rows = submissions(cik)
    index = []
    for r in sorted(rows, key=lambda r: r["filed"]):
        if r["filed"] < SINCE or r["form"] not in ("8-K", "8-K/A") or "2.02" not in r["items"]:
            continue
        url = "https://www.sec.gov/Archives/edgar/data/%d/%s/%s" % (int(cik), r["acc"].replace("-", ""), r["doc"])
        text = fetch.eightk_text(url, limit=400000)
        time.sleep(0.3)
        name = "%s_release_%s.txt" % (r["filed"], r["acc"])
        save(tk, name, "SOURCE: %s\nFILED: %s\nFORM: %s items %s\n\n%s\n" % (url, r["filed"], r["form"], r["items"], text))
        index.append({"filed": r["filed"], "acc": r["acc"], "url": url, "file": name, "chars": len(text)})
        print("  %s %s %s (%d chars)" % (tk, r["filed"], r["acc"], len(text)))
    tenk = [r for r in rows if r["form"] == "10-K"]
    if tenk:
        r = max(tenk, key=lambda r: r["filed"])
        url = "https://www.sec.gov/Archives/edgar/data/%d/%s/%s" % (int(cik), r["acc"].replace("-", ""), r["doc"])
        try:
            text = re.sub(r"\s+", " ", fetch.filing_text(url, limit=3000000))
            hits = [m.start() for m in re.finditer(r"California", text)]
            parts, last = [], -10**9
            for h in hits:
                if h - last < 600:
                    continue
                parts.append(text[max(0, h - 400): h + 400])
                last = h
            save(tk, "10k_california.txt", "SOURCE: %s\nFILED: %s PERIOD: %s\nMENTIONS OF 'California': %d\n\n%s\n"
                 % (url, r["filed"], r["period"], len(hits), "\n\n---\n\n".join(parts[:40])))
            print("  %s 10-K %s: %d California mentions" % (tk, r["filed"], len(hits)))
        except Exception as e:
            print("  %s 10-K failed: %s" % (tk, e))
    save(tk, "index.json", json.dumps(index, indent=1))


def pull_transcripts():
    path = os.path.join(ROOT, "transcripts.json")
    if not os.path.exists(path):
        print("no transcripts.json")
        return
    want = json.load(open(path))
    for tk, calls in want.items():
        if TICKERS and tk not in TICKERS:
            continue
        for c in calls:
            name = "transcript_%s.txt" % re.sub(r"[^A-Za-z0-9]+", "_", c["call"]).strip("_")
            if os.path.exists(os.path.join(OUT, tk, name)):
                continue
            try:
                req = urllib.request.Request(c["url"], headers=fetch.YAHOO_HEADERS)
                with urllib.request.urlopen(req, timeout=60) as r:
                    text = fetch.strip_html(r.read(4000000).decode("utf-8", "ignore"))
                text = re.sub(r"[ \t]+", " ", text)
                save(tk, name, "SOURCE: %s\nCALL: %s\nGuidance sentences only (excerpt of a copyrighted transcript)\n\n%s\n"
                     % (c["url"], c["call"], guidance_excerpt(text)))
                print("  %s %s (%d chars)" % (tk, c["call"], len(text)))
            except Exception as e:
                print("  %s %s FAILED: %s" % (tk, c["call"], e))
            time.sleep(1.5)


GUIDE_WORDS = re.compile(r"(?i)\b(expect|guid|anticipat|project|forecast|outlook|target|reaffirm|reiterat)")
GUIDE_TOPIC = re.compile(r"(?i)clos|deliver|gross margin|margin|revenue|homes")


def guidance_excerpt(text):
    """Only the sentences that state guidance or a reported figure against it.
    Transcripts are a transcription service's copyrighted text, so the repo keeps
    short excerpts, never the whole call."""
    sents = re.split(r"(?<=[.!?]) (?=[A-Z])", re.sub(r"\s+", " ", text))
    keep = [x.strip() for x in sents if GUIDE_WORDS.search(x) and GUIDE_TOPIC.search(x) and re.search(r"\d", x)
            and len(x) < 600]
    return "\n".join("- " + x for x in keep[:60])


def main():
    if MODE in ("filings", "both"):
        tick = fetch.get_json("https://www.sec.gov/files/company_tickers.json", headers={"User-Agent": fetch.SEC_UA})
        ciks = {v["ticker"].upper(): v["cik_str"] for v in tick.values()}
        for tk in TICKERS:
            if tk not in ciks:
                print("  %s: no CIK (not an SEC-listed ticker today)" % tk)
                continue
            try:
                pull_filings(tk, ciks[tk])
            except Exception as e:
                print("  %s FAILED: %s" % (tk, e))
    if MODE in ("transcripts", "both"):
        pull_transcripts()


if __name__ == "__main__":
    main()
