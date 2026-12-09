# Housing Signal Board — setup

A standalone repo that feeds one sheet in your command-index hub. Twenty minutes
once, then it runs itself every morning and you never open it again.

You are creating a small robot that lives on GitHub, wakes at 6am, visits the
Federal Reserve, the SEC and Polymarket, writes down what it finds, and updates a
page. You bookmark the page, or reach it from your hub. That is the whole system.

Final layout:

    housing-board/
      index.html                     the sheet
      fetch.py                       the collector
      .github/workflows/
        update-housing-data.yml      the schedule
      data.json                      appears on its own after the first run

---

## Step 1 — Make the repo

Go to **github.com/new**.

- Repository name: `housing-board` (this exact name matters, see Step 5)
- Set it to **Public**. Scheduled robots are free on public repos and draw from a
  minute allowance on private ones. Everything it collects is public data anyway.
- Tick **Add a README file**
- Press **Create repository**

---

## Step 2 — Add the three files

Press **Add file → Create new file** once per file, typing each filename exactly.
GitHub turns slashes into folders as you type, which is what you want.

**File 1** — filename `index.html`
Paste the contents of `housing-index.html`. Commit.

**File 2** — filename `fetch.py`
Paste the contents of `fetch.py`. Commit.

**File 3** — filename `.github/workflows/update-housing-data.yml`
Paste the contents of `update-housing-data.yml`. Commit.

---

## Step 3 — Give the collector your keys

**Settings → Secrets and variables → Actions → New repository secret.** Twice.

| Name | Value |
|---|---|
| `FRED_API_KEY` | your FRED key |
| `SEC_USER_AGENT` | `David Alpern your@email.com` |

The second is not optional theatre. The SEC blocks anonymous programs and
requires a contact line. It is never shown publicly.

**Regenerate your FRED key first** at fred.stlouisfed.org, since the old one was
pasted into a chat. Put the fresh one straight into this box rather than sending
it anywhere.

---

## Step 4 — Turn the page on

**Settings → Pages.** Source: **Deploy from a branch**. Branch `main`, folder
`/ (root)`. Save.

Your sheet lives at:

    https://YOUR-USERNAME.github.io/housing-board/

First publish takes two or three minutes.

---

## Step 5 — Run it once

**Actions** tab → enable workflows if asked → **Update housing data** in the left
sidebar → **Run workflow** → the green **Run workflow** button.

About a minute. Green tick means it worked and `data.json` will have appeared.
Reload the sheet and the numbers are there.

Red X: click into the run, read the last few lines, send them over. It names the
problem plainly.

---

## Step 6 — Link it from your hub

In the `command-index` repo, edit `index.html`. Find the PARCELS list, and after
the `clc-ldm` block (1.06) add a comma and paste this in:

```js
    ,{
      index: "1.07",
      book: "I",
      title: "Housing Signal Board",
      description: "Leading indicators for land and homebuilding, ordered by how far ahead each one sees. Permits, starts, rates, cost, distress, California series, and public builder filings.",
      tag: "Auto-updating, no inputs",
      url: "https://YOUR-USERNAME.github.io/housing-board/"
    }
```

Replace `YOUR-USERNAME` with your GitHub username. Commit. The hub rebuilds around
it and the card behaves exactly like every other sheet.

The sheet's own "Sheet Index" back link points at `../command-index/`, which
resolves correctly as long as both repos are named as written here. That is the
only reason the repo name matters.

---

## That is the end of the work

- It updates every morning on its own
- The sheet shows when it last ran and what publishes next, read from FRED's
  actual release calendar rather than estimated
- If a data series gets renamed at the Fed, the collector searches for the
  replacement, keeps going, and posts a note on the sheet saying what it swapped
- If a source breaks entirely, a brass-bordered notice appears at the top rather
  than the sheet quietly showing stale numbers

GitHub disables scheduled workflows on repos with no commits for sixty days.
This one commits `data.json` whenever the data moves, so it keeps itself alive.
If the sheet ever goes stale, press Run workflow once.

### When it runs

GitHub's own scheduler starts runs late under load (9 to 11 hours late in early
December 2026), so the on-time starts come from the `hsb-live` Cloudflare Worker: its cron
triggers (`worker/wrangler.toml`) ask GitHub to run the workflow at 12:20 UTC (4:20am
Pacific in winter) and 01:30 UTC (5:30pm Pacific, after the market close). The GitHub
schedule stays as a fallback; overlapping runs queue, and a run that finds nothing new
makes no Claude calls.

One-time setup, needed before the Worker can start runs:

1. GitHub: Settings > Developer settings > Personal access tokens > Fine-grained tokens >
   Generate new token. Repository access: only `daveonealpern/housing-board`.
   Permissions: Actions, read and write. Pick the longest expiry offered and note the date.
2. Cloudflare: Workers & Pages > `hsb-live` > Settings > Variables and Secrets > Add.
   Type Secret, name `GH_DISPATCH_TOKEN`, value the token. Save and deploy. Never paste the
   token anywhere else.
3. Check: the Worker's Logs show "Data update started" at the next trigger time, and the
   Actions tab shows a run started by workflow_dispatch. Without the secret the logs say
   "GH_DISPATCH_TOKEN is not set". When the token expires, runs fall back to GitHub's late
   schedule until a new token is added the same way.

---

## What still needs a human, four times a year

Builders disclose lots owned and lots optioned in a sentence in the middle of the
10-Q, not in tagged data. The collector fetches every filing the day it lands and
pulls the balance sheet inventory figures, but it cannot reliably read that
sentence.

The builder table shows each company's filing date, so you will see when a quarter
has landed. Message me **"run the builder numbers"** and I will read them and hand
back lot counts, specs per community, and cancellation rates.

If you would rather not have even that step, there is a version where the collector
calls Claude to read each filing itself. One more key, a few cents a quarter.

## Phone app

The board has a phone version at `https://daveonealpern.github.io/housing-board/app/`,
also linked from the top of the board. It reads the same `data.json` the board does,
so it updates with the same nightly run and needs no setup of its own.

To put it on an iPhone home screen: open that link in Safari, tap Share, then
Add to Home Screen. It opens full screen with its own icon and keeps the last data
it saw for when there is no signal. The app checks for a new version each time it
opens and reloads itself once when one arrives, so changes show on the next launch.

The app's market summary uses `summary.js`, the same code that writes the board's
executive summary, so the two always match. The extra phone sections (land signals,
builders in the West, regulatory watch, cost notes, next filings) come from the `app`
block in `brief.json`, which the automatic brief refresh maintains once
`ANTHROPIC_API_KEY` is set.

Every section header on the app opens and closes its section, and the phone
remembers what you closed. "Collapse all" beside each tab's title closes every
section at once (tap again to expand them all). Long lists show the first few rows with a "Show N more"
row under them. The Builders tab carries the same "Latest from the public builders"
feed as the board (8-K filings, official posts on X, news) and the filing brief
under "What the filings say".

## Live share prices

The nightly run stores each builder's closing price. To keep prices current
while the board or the phone app is open, both pages ask a small Cloudflare
Worker for quotes when they open and every minute during market hours. The
Worker lives in the `worker/` folder of this repo and deploys itself from
GitHub.

One-time setup in the Cloudflare dashboard:

1. Workers & Pages, then Create application, then Import a repository.
2. Pick `daveonealpern/housing-board`.
3. Project name `hsb-live` (it must match `name` in `worker/wrangler.toml`).
4. Under advanced settings, set the root directory (path) to `worker`.
5. Deploy. The Worker's address is `https://hsb-live.<your-subdomain>.workers.dev`.

Connected Nov. 20, 2026 at https://hsb-live.plain-meadow-0e5d.workers.dev. That address plus `/quotes` is `LIVE_QUOTES_URL` near the bottom of
`summary.js`. Until it is set, the pages show the nightly close exactly as
before. If the Worker or Yahoo is down, they fall back to the nightly close.

Optional: in the Worker's Settings, under Build, set build watch paths to
`worker/*` so the nightly data commits do not trigger a redeploy.

The Worker answers only for a fixed list of tickers and only sends CORS
headers to `https://daveonealpern.github.io`. Add a ticker there when one is
added to `BUILDERS` in `fetch.py`.

## Commodities, construction costs, land bankers, private builders

- Commodity futures (lumber, hot-rolled steel, copper, aluminum, WTI crude,
  diesel, natural gas) are pulled nightly from Yahoo with year-to-date
  charts, and refresh live with the share prices once the Worker is
  connected. Concrete, drywall and plastics producer price indexes come from
  FRED alongside lumber, steel and copper.
- Millrose (MRP), Forestar (FOR) and Five Point (FPH) are priced nightly and
  their latest SEC filings are linked.
- News for land banking and California private builders comes from Google
  News search RSS (Bing as fallback), and cost posts from NAHB's Eye on
  Housing feed. If a feed fails, the previous items stay up; it is reported
  as an issue only after three days without a refresh.
- The construction-cost table, the land-banker facts and the brief are read
  from filings. With ANTHROPIC_API_KEY set, every new 10-Q or 10-K is read
  and these update the next morning on their own. Without it, the board
  shows a "brief is behind" notice until someone reads the filing by hand.

## Daily narrative

Each run rewrites the executive summary (national, California and the West,
Ventura County) from what is new since the last edition: data releases,
price moves, 10-Qs and 10-Ks, 8-Ks with their press releases, public and
private builder news, California and Ventura County housing news, NAHB cost
posts and, if switched on, builder posts on X. `narrative.json` holds the
running state:

- the current text, with [n] markers pointing at its sources;
- a claims ledger: every forecast or assumption the narrative has made, with
  the date and whether later evidence confirmed or contradicted it;
- revisions, shown on the pages, wherever new evidence went against an
  earlier claim, saying what was said, what changed and why;
- recent editions and the evidence already considered.

On a day with nothing material the text stays as it is. If the API call
fails, the last edition stays up; two misses in a row show as an issue.
Needs ANTHROPIC_API_KEY. One API call a day.

### Builder posts on X (optional)

Add an `X_BEARER_TOKEN` secret (X Developer Console, pay-per-use credits)
and the run reads new posts from the official builder accounts listed in
`X_CANDIDATES` in fetch.py. A handle is used only if the account's own
website link or bio names the builder's domain.

Posts older than 45 days are ignored (dormant accounts otherwise hand back posts
from years ago), and each new post is sorted by the fast model: business news is
kept (rates and market, land and capital, deals, results, leadership, policy and
costs, and Southern California land, entitlements, launches, sellouts and price
changes); ads, design, lifestyle and events are dropped.

Four research and industry accounts are read the same way (group `research`):
John Burns Research and Consulting, Zonda, CBIA and BIA of Southern California.
Their kept posts show under Top headlines on the board and on the app's Macro tab,
and feed the daily narrative.

### What management said (earnings calls)

For each builder and public land banker, the run finds the latest 8-K carrying
Item 2.02 (the earnings release, filed the day of the call) and has Claude write a
short summary: a headline, four to seven points tagged demand, pricing, margins and
costs, land, capital, guidance, rates or West, and anything said about California.
The release (exhibit 99) is always read. When a free transcript of the call turns up
through a Bing News search (Motley Fool, Insider Monkey, Investing.com, Yahoo
Finance), it is read too and preferred, since the analyst Q&A is where rates,
incentives and land come up. The card says which source it used.

Each earnings event is summarized once and kept in `narrative.json` under `calls`;
a new summary is written when a new release is filed. Most builders release after
the close and hold the call the next morning, so the first summary is often from
the release alone; for the next 10 days each run looks for a transcript and, when
one appears, rewrites that summary once from the call. The cost is at most about
26 summaries a quarter (well under a dollar a month). Summaries show on the app's
Builders tab, each builder's page and the land banker cards, on the board under
the filing brief, and they enter the narrative as management commentary.

### Business-news screen on the news feeds

The same fast model sorts every new headline in the builders, private builders,
land banking, West and Ventura feeds against a rule for each feed: company
operations, land, capital, results and policy stay; share-price chatter, quote
pages, investor listicles, law-firm alerts, promotion and out-of-area items go.
Each headline is sorted once and the decision is remembered in `narrative.json`
(`news_screen`), so the daily cost is a cent or two. Without the Claude key, a
keyword rule drops the share-price chatter only.

## Credit alerts

Each run checks both paid APIs. Claude: a five-token test message (a small
fraction of a cent) confirms the key, model and credits. X: the free
/2/usage/credits endpoint returns the remaining balance, shown in the board
header. If either API is out of credits, at its spend limit or rejects its
key, both pages show an alert with a link to buy credits; X also warns when
the balance drops below $2 (`X_LOW_BALANCE` in fetch.py).

## Guidance Track Record

Scores how reliably each public builder does what it tells investors. It covers every
public homebuilder with California operations: Toll Brothers, KB Home, D.R. Horton,
Lennar, PulteGroup, Meritage, Hovnanian, Century Communities, LGI Homes and Dream Finders
(in California since buying Beazer, October 2026). Checked Dec 7, 2026: NVR, M/I Homes,
Green Brick and Smith Douglas have no California operations; Tri Pointe, Taylor Morrison,
Landsea and Beazer are no longer public.

The ledger is `guidance.json` (hand-checked: one row per promise with the guided range, the
reported result, both sources and a `verified` flag). Each nightly run reads it, scores
every builder and writes the result to `data.json` under `track_record`; the method is
written out above `pull_track_record()` in `fetch.py`. No paid API is involved: it is
arithmetic on the ledger, so it costs nothing to run. The section renders that block on
the board (after the Builder brief) and in the app (Builders tab) through the shared
component in `summary.js` (`gtrHtml` builds it, `gtrMount` wires charts and the tap tooltip).

Scoring rules worth knowing:
- Quarters line up by the calendar quarter they end in (each row's `period_end`), since
  fiscal years differ. Next-quarter promises are scored over the last 12 calendar quarters
  that hold a promise, the same 12 the grids show.
- A builder is scored on the promises it makes. A part it gives no number for (no
  next-quarter guidance, as with Dream Finders, or no margin number, as with Century) is
  left out and the other parts are scaled up to 100. Ranked once it has four scored
  next-quarter promises or two finished years.
- Margin uses the figure the company itself compares with its guide (adjusted when it says
  so); otherwise the reported figure. Each exception is written in the row's `note`.

To add a quarter when a builder reports: set `actual` (and `act_src`, `act_type`,
`act_verified`) on that quarter's rows, add the next quarter's rows with the new guidance
and `actual: null`, append any new full-year guide to `annual_guides`, and set the year's
`annual_actuals` entry when a fiscal year closes. Only mark a figure verified once it has
been checked against an SEC filing, a company release or a verbatim call transcript. A
broken ledger shows as a board error and leaves the rest of the run untouched.

Where to find the guidance: Lennar, Hovnanian, LGI, Century (full year) and Dream Finders
print it in the earnings release; Pulte and Meritage (mostly) and Century's next-quarter
delivery ranges are given on the call. The manual workflow **Track record source pull**
(`.github/workflows/gtr-sources.yml`, run from the Actions tab) saves earnings releases
from SEC EDGAR, the California passages of each 10-K, and the guidance sentences from
transcripts listed in `tools/track-record/transcripts.json` (roic.ai addresses follow
`/quote/TICKER/transcripts/YEAR-year/Q-quarter`) into `tools/track-record/sources/`. It
keeps excerpts only, never a whole transcript, since transcripts are copyrighted.

## Colton Lee website (coltonlee.net)

What goes on the site, all from this repository:
- **Market data tiles:** `embed/markets/` (FRED rates, BLS producer prices, EIA crude,
  TradingView's free delayed quote widgets for builders and land banks). Never add the
  board's Yahoo prices or ICE spreads here: their terms bar republishing.
- **Summary:** `embed/summary/?full=<address>` shows the headline and the National and
  West lead paragraphs; the link opens `<address>` (the Colton blog).
- **Weekly post:** `.github/workflows/weekly-post.yml` runs after every data update and
  acts on the first successful one each Monday (Pacific). `tools/website/weekly_post.py`
  builds the post (Claude recap of the week's board changes, market tables, the full
  summary with numbered sources, disclaimer) into `website/posts/<date>.json`, and
  `tools/website/publish_wix.py` saves it as a **draft** on the Colton Wix blog (author:
  David's site member). David publishes it in Wix. A post file with `wix_draft_id`
  is never sent twice. Claude cost: a few cents a week.

One-time setup:
1. Wix Blog is installed on the Colton site (done Dec 8, 2026).
2. Create a Wix API key in the API Keys Manager (https://manage.wix.com/account/api-keys):
   site access limited to Colton Lee Communities, permission Wix Blog. Wix may text a
   verification code.
3. Add it as repository secret `WIX_API_KEY` (Settings > Secrets and variables >
   Actions). Without it the workflow builds the post and skips Wix.

Run by hand: Actions > Weekly website post > Run workflow (leave "file" empty and tick
"force" to build today's post; or give a post file, such as
`website/samples/2026-12-07.json`, to send that one as a draft).
