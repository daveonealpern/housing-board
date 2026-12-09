#!/usr/bin/env python3
"""Weekly market post for the Colton Lee Communities website.

Builds one blog post from the Housing Signal Board's data.json:
  1. "This week": a short recap of the last seven days of board changes
     (written by Claude when ANTHROPIC_API_KEY is set, else a plain list),
  2. a snapshot of public market data (rates, building materials),
  3. the full current summary (National, California and the West, Ventura County)
     with numbered sources,
  4. a disclaimer.

Writes website/posts/<date>.json (blocks the Wix publisher turns into a draft post)
and website/posts/<date>.html (a preview in CLC styling).

Only public data goes in the post: FRED rates, BLS producer prices, EIA crude.
Stock and futures prices on the board come from Yahoo and ICE, whose terms do not
allow republishing, so they stay off the website.

Usage: python3 tools/website/weekly_post.py [--data data.json] [--date YYYY-MM-DD]
                                            [--recap recap.txt] [--out website/posts]
"""
import argparse, datetime as dt, html, json, os, re, sys, urllib.request
from pathlib import Path

RATES = [("MORTGAGE30US", "30-year fixed mortgage", "Freddie Mac"),
         ("DGS10", "10-year Treasury", "U.S. Treasury"),
         ("T10Y2Y", "10-year minus 2-year Treasury", "U.S. Treasury"),
         ("SOFR", "SOFR, overnight", "Federal Reserve Bank of New York"),
         ("FEDFUNDS", "Federal funds rate", "Federal Reserve"),
         ("DPRIME", "Bank prime rate", "Federal Reserve")]
MATERIALS = [("WPU081", "Lumber"), ("WPU101704", "Structural steel"), ("WPU1333", "Ready-mix concrete"),
             ("WPU137", "Drywall (gypsum products)"), ("WPUSI019011", "Copper products"),
             ("WPU0721", "Plastic construction products"), ("WPUSI012011", "All construction materials")]
SECTIONS = [("national", "National"), ("west", "California and the West"), ("ventura", "Ventura County")]
DISCLAIMER = ("Compiled from SEC filings, company releases, government data and industry news. "
              "Rates from Freddie Mac, the U.S. Treasury, the Federal Reserve and the Federal Reserve Bank "
              "of New York, retrieved from FRED, Federal Reserve Bank of St. Louis. Building material prices "
              "from the U.S. Bureau of Labor Statistics Producer Price Index; crude oil from the U.S. Energy "
              "Information Administration. For information only; not investment advice.")

def fmt_long(d): return dt.date.fromisoformat(d).strftime("%B %-d, %Y")
def fmt_short(d): return dt.date.fromisoformat(d).strftime("%b %-d")
def fmt_month(d): return dt.date.fromisoformat(d).strftime("%B %Y")
def year_ago(obs):
    last = obs[-1]; target = str(int(last["d"][:4]) - 1) + last["d"][4:]
    prior = [o for o in obs if o["d"] <= target]
    return prior[-1] if prior else None

def snapshot(D):
    S = D["series"]; rates, mats = [], []
    for k, lab, src in RATES:
        o = (S.get(k) or {}).get("obs") or []
        if not o: continue
        ya = year_ago(o); last = o[-1]
        rates.append({"label": lab, "value": f"{last['v']:.2f}%", "asof": fmt_short(last["d"]),
                      "change": (f"{last['v'] - ya['v']:+.2f} pt" if ya else ""), "source": src})
    for k, lab in MATERIALS:
        o = (S.get(k) or {}).get("obs") or []
        if not o: continue
        ya = year_ago(o); last = o[-1]
        mats.append({"label": lab, "value": (f"{(last['v'] / ya['v'] - 1) * 100:+.1f}%" if ya else "n/a"),
                     "asof": fmt_month(last["d"]), "source": "BLS"})
    o = (S.get("DCOILWTICO") or {}).get("obs") or []
    if o:
        ya = year_ago(o); last = o[-1]
        mats.append({"label": "Crude oil, WTI (per barrel)", "value": f"${last['v']:.2f}", "asof": fmt_short(last["d"]),
                     "change": (f"{(last['v'] / ya['v'] - 1) * 100:+.1f}%" if ya else ""), "source": "EIA"})
    return rates, mats

def week_changes(N, date):
    start = (dt.date.fromisoformat(date) - dt.timedelta(days=6)).isoformat()
    out = []
    for h in N.get("history", []):
        if start <= h["date"] <= date:
            out += [(h["date"], c) for c in h.get("changes", []) if isinstance(c, str)]
    return start, out

RECAP_PROMPT = """You write the weekly housing market update for Colton Lee Communities, a residential developer in Ventura County, California. Readers: city planners, homebuilders, land sellers and investors.

Below are the facts the market board recorded over the past seven days ({start} to {end}). Write the "This week" section:
- 3 to 5 short paragraphs, about 250 to 350 words in all.
- Lead with what mattered most, then rates and credit, builders, costs and labor, and California and Ventura County. Skip trivial day-to-day moves.
- Use only the facts given. Keep every number exactly as given. No forecasts, no advice, no adjectives that judge.
- Plain English, active voice, no em dashes, no headings, no bullet points.
- End with one sentence starting "Next week:" naming scheduled events found in the facts, if any.

Facts:
{facts}"""

def claude_recap(start, end, changes):
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key or not changes: return None
    facts = "\n".join(f"- {d}: {c}" for d, c in changes)
    body = json.dumps({"model": os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-5"), "max_tokens": 1200,
                       "messages": [{"role": "user", "content": RECAP_PROMPT.format(start=start, end=end, facts=facts)}]}).encode()
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=body, method="POST",
                                 headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            j = json.load(r)
        text = "".join(b.get("text", "") for b in j.get("content", []) if b.get("type") == "text").strip()
        return text.replace("—", ", ") or None
    except Exception as e:
        print("  recap: Claude call failed:", e, file=sys.stderr); return None

def build(D, date, recap_text=None):
    N = D["narrative"]; start, changes = week_changes(N, date)
    recap = recap_text or claude_recap(start, date, changes)
    blocks = [{"t": "p", "lead": True, "text": N["headline"]}, {"t": "h2", "text": "This week"}]
    if recap:
        blocks += [{"t": "p", "text": p.strip()} for p in re.split(r"\n\s*\n", recap) if p.strip()]
    else:
        blocks.append({"t": "ul", "items": [c for _, c in changes]})
    rates, mats = snapshot(D)
    blocks.append({"t": "h2", "text": "Market data"})
    blocks.append({"t": "table", "caption": "Capital markets", "head": ["", "Latest", "Change vs a year ago", "As of"],
                   "rows": [[r["label"], r["value"], r["change"], r["asof"]] for r in rates]})
    blocks.append({"t": "table", "caption": "Building materials, producer prices", "head": ["", "Change vs a year ago", "As of"],
                   "rows": [[m["label"], (m["value"] + " (" + m["change"] + ")") if m.get("change") else m["value"], m["asof"]] for m in mats]})
    # Full summary, citations renumbered in order of first use
    order, num = [], {}
    def cite(text):
        refs = []
        def sub(m):
            k = m.group(1); s = N["sources"].get(k)
            if not s: return ""
            if k not in num: order.append(k); num[k] = len(order)
            refs.append(num[k]); return f"[{num[k]}]"
        return re.sub(r"\s*\[(\d+)\]", lambda m: sub(m), text)
    blocks.append({"t": "h2", "text": "Where the market stands"})
    for k, title in SECTIONS:
        paras = N["sections"].get(k) or []
        if not paras: continue
        blocks.append({"t": "h3", "text": title})
        blocks += [{"t": "p", "text": cite(p)} for p in paras]
    blocks.append({"t": "h2", "text": "Sources"})
    blocks.append({"t": "ol", "items": [{"text": f"{N['sources'][k].get('title', '')}, {N['sources'][k].get('source', '')}"
                                                 + (f", {fmt_long(N['sources'][k]['date'])}" if N['sources'][k].get('date') else ""),
                                         "url": N["sources"][k].get("url")} for k in order]})
    blocks.append({"t": "p", "small": True, "text": DISCLAIMER})
    week_of = fmt_long(start)
    title = f"Housing Market Update: Week of {week_of}"
    excerpt = N["headline"]
    return {"date": date, "week_start": start, "title": title,
            "slug": f"housing-market-update-{date}",
            "seo_title": f"Housing Market Update, {week_of} | Colton Lee Communities",
            "seo_description": (excerpt[:152] + "...") if len(excerpt) > 155 else excerpt,
            "excerpt": excerpt, "summary_as_of": N["as_of"], "recap_by": "claude" if (recap and not recap_text) else ("manual" if recap_text else "list"),
            "blocks": blocks}

def esc(s): return html.escape(str(s), quote=True)
def inline(text):
    t = esc(text)
    return re.sub(r"\[(\d+)\]", r'<sup><a href="#src-\1">\1</a></sup>', t)

def render_html(post):
    out = []
    for b in post["blocks"]:
        t = b["t"]
        if t == "h2": out.append(f"<h2>{esc(b['text'])}</h2>")
        elif t == "h3": out.append(f"<h3>{esc(b['text'])}</h3>")
        elif t == "p":
            cls = ' class="lead"' if b.get("lead") else (' class="small"' if b.get("small") else "")
            out.append(f"<p{cls}>{inline(b['text'])}</p>")
        elif t == "ul": out.append("<ul>" + "".join(f"<li>{esc(i)}</li>" for i in b["items"]) + "</ul>")
        elif t == "ol":
            out.append('<ol class="src">' + "".join(
                f'<li id="src-{n}">' + (f'<a href="{esc(i["url"])}" rel="noopener">{esc(i["text"])}</a>' if i.get("url") else esc(i["text"])) + "</li>"
                for n, i in enumerate(b["items"], 1)) + "</ol>")
        elif t == "table":
            out.append(f'<table><caption>{esc(b["caption"])}</caption><thead><tr>' + "".join(f"<th>{esc(h)}</th>" for h in b["head"])
                       + "</tr></thead><tbody>" + "".join("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in r) + "</tr>" for r in b["rows"]) + "</tbody></table>")
    return "\n".join(out)

PAGE = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{seo_title}</title><meta name="description" content="{seo_description}"><meta name="robots" content="noindex">
<link href="https://fonts.googleapis.com/css2?family=Cinzel:wght@400&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<style>
:root{{--gold:#B8823A;--gold-ink:#8E6B2E;--slate:#5C707B;--slate-dark:#3D4F58;--char:#2C3035;--white:#FAF8F5;--stone:#E8E2D9}}
body{{margin:0;background:var(--white);color:var(--char);font-family:Inter,-apple-system,sans-serif}}
article{{max-width:720px;margin:0 auto;padding:36px 22px 60px}}
.kicker{{font-family:Cinzel,Georgia,serif;font-size:12.5px;letter-spacing:.18em;color:var(--gold-ink)}}
h1{{font-family:Cinzel,Georgia,serif;font-weight:400;font-size:31px;line-height:1.25;color:var(--slate-dark);margin:10px 0 8px}}
.meta{{font-size:13px;color:var(--slate);border-bottom:1px solid var(--stone);padding-bottom:16px;margin-bottom:22px}}
h2{{font-family:Cinzel,Georgia,serif;font-weight:400;font-size:20px;letter-spacing:.06em;color:var(--slate-dark);margin:34px 0 10px;padding-top:12px;border-top:2px solid var(--gold)}}
h3{{font-size:15px;font-weight:600;color:var(--slate-dark);margin:22px 0 6px}}
p,li{{font-size:16px;line-height:1.7}} p.lead{{font-size:19px;line-height:1.55;color:var(--slate-dark)}}
p.small{{font-size:12.5px;line-height:1.6;color:var(--slate);border-top:1px solid var(--stone);padding-top:14px;margin-top:30px}}
sup{{font-size:10px;line-height:0}} sup a,ol.src a{{color:var(--gold-ink);text-decoration:none}} ol.src li{{font-size:13px;line-height:1.55;margin-bottom:4px}}
table{{width:100%;border-collapse:collapse;margin:8px 0 18px;font-size:14px;font-variant-numeric:tabular-nums}}
caption{{text-align:left;font-weight:600;color:var(--slate-dark);padding:4px 0 6px}}
th{{text-align:left;font-weight:500;color:var(--slate);font-size:12.5px;border-bottom:1px solid var(--stone);padding:6px 8px 6px 0}}
td{{border-bottom:1px solid var(--stone);padding:7px 8px 7px 0}} td:first-child{{color:var(--char)}}
@media (max-width:560px){{h1{{font-size:24px}} th:nth-child(4),td:nth-child(4){{display:none}}}}
</style></head><body><article>
<div class="kicker">MARKET INTELLIGENCE</div><h1>{title}</h1>
<div class="meta">Colton Lee Communities &middot; {date_long} &middot; Summary as of {asof_long}</div>
{body}
</article></body></html>"""

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data.json"); ap.add_argument("--date")
    ap.add_argument("--recap"); ap.add_argument("--out", default="website/posts")
    a = ap.parse_args()
    D = json.load(open(a.data))
    date = a.date or D["narrative"]["as_of"]
    recap = Path(a.recap).read_text() if a.recap else None
    post = build(D, date, recap)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    (out / f"{date}.json").write_text(json.dumps(post, indent=1))
    (out / f"{date}.html").write_text(PAGE.format(body=render_html(post), date_long=fmt_long(date), asof_long=fmt_long(post["summary_as_of"]),
                                                  **{k: esc(post[k]) for k in ("seo_title", "seo_description", "title")}))
    print(f"wrote {out}/{date}.json and .html: {post['title']} ({post['recap_by']} recap, {len(post['blocks'])} blocks)")

if __name__ == "__main__":
    main()
