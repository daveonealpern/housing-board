"""One-off source pull for the Guidance Track Record.

Saves, for each ticker, the full text of every earnings release (the exhibit 99
behind each Item 2.02 8-K) since SINCE, plus the California passages of the
latest 10-K, so guidance and results can be read from the filings themselves.
Optionally saves call transcripts listed in transcripts.json.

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
                save(tk, name, "SOURCE: %s\nCALL: %s\n\n%s\n" % (c["url"], c["call"], text))
                print("  %s %s (%d chars)" % (tk, c["call"], len(text)))
            except Exception as e:
                print("  %s %s FAILED: %s" % (tk, c["call"], e))
            time.sleep(1.5)


HOSTS = ("fool.com", "insidermonkey.com", "finance.yahoo.com", "investing.com", "seekingalpha.com")


def _search(q):
    """Web results (title, link) for a query: Bing's RSS output, then DuckDuckGo's HTML page."""
    out = []
    try:
        url = "https://www.bing.com/search?" + urllib.parse.urlencode({"q": q, "format": "rss", "count": "30"})
        req = urllib.request.Request(url, headers=fetch.YAHOO_HEADERS)
        with urllib.request.urlopen(req, timeout=30) as r:
            x = r.read().decode("utf-8", "ignore")
        for it in re.findall(r"<item>(.*?)</item>", x, re.S):
            t = re.search(r"<title>(.*?)</title>", it, re.S)
            l = re.search(r"<link>(.*?)</link>", it, re.S)
            if t and l:
                out.append((fetch.strip_html(t.group(1)), l.group(1).strip()))
    except Exception as e:
        print("    bing failed: %s" % e)
    if not out:
        try:
            url = "https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": q})
            req = urllib.request.Request(url, headers=fetch.YAHOO_HEADERS)
            with urllib.request.urlopen(req, timeout=30) as r:
                x = r.read().decode("utf-8", "ignore")
            for href, title in re.findall(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', x, re.S):
                m = re.search(r"uddg=([^&]+)", href)
                out.append((fetch.strip_html(title), urllib.parse.unquote(m.group(1)) if m else href))
        except Exception as e:
            print("    duckduckgo failed: %s" % e)
    return out


def _get_text(url):
    req = urllib.request.Request(url, headers=fetch.YAHOO_HEADERS)
    with urllib.request.urlopen(req, timeout=60) as r:
        text = fetch.strip_html(r.read(4000000).decode("utf-8", "ignore"))
    return re.sub(r"[ \t]+", " ", text)


def find_transcripts():
    """Search for and save each call listed in transcripts_wanted.json."""
    want = json.load(open(os.path.join(ROOT, "transcripts_wanted.json")))
    for w in want:
        if TICKERS and w["tk"] not in TICKERS:
            continue
        name = "transcript_%s.txt" % w["label"].replace(" ", "_")
        if os.path.exists(os.path.join(OUT, w["tk"], name)):
            continue
        q, y = w["label"].split()
        pat = re.compile(r"%s[ -]?(?:FY)?\s?%s|%s\s+%s" % (q, y, q, y[2:]), re.I)
        first = w["name"].split()[0].lower()
        got = None
        for query in ('%s %s earnings call transcript' % (w["name"], w["label"]),
                      '%s (%s) %s earnings call transcript' % (w["name"], w["tk"], w["label"])):
            res = _search(query)
            print("    %d results for %r: %s" % (len(res), query, "; ".join(urllib.parse.urlparse(l).netloc + " " + t[:50] for t, l in res[:4])))
            for title, link in res:
                host = urllib.parse.urlparse(link).netloc.lower()
                if not any(h in host for h in HOSTS) or first not in (title + link).lower():
                    continue
                if not (pat.search(title) or pat.search(link.replace("-", " "))):
                    continue
                try:
                    text = _get_text(link)
                except Exception as e:
                    print("    %s fetch failed: %s" % (host, e))
                    continue
                if len(text) > 15000 and re.search(r"\bOperator\b", text):
                    got = (link, text)
                    break
            if got:
                break
            time.sleep(2)
        if got:
            save(w["tk"], name, "SOURCE: %s\nCALL: %s %s (release filed %s)\n\n%s\n" % (got[0], w["tk"], w["label"], w["date"], got[1]))
            print("  %s %s: %s (%d chars)" % (w["tk"], w["label"], got[0], len(got[1])))
        else:
            print("  %s %s: NOT FOUND" % (w["tk"], w["label"]))
        time.sleep(2)


def main():
    if MODE == "find":
        find_transcripts()
        return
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
