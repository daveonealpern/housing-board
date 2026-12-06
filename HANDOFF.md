# Housing Signal Board: handoff

State as of December 6, 2026. Start any new chat about the board by reading this
file and SETUP.md. The repository is the single source of truth: every change from
every chat session lives in its commit history.

## What it is

- **Board (desktop):** https://daveonealpern.github.io/housing-board/
- **Phone app (home-screen web app):** https://daveonealpern.github.io/housing-board/app/
- **Repository:** daveonealpern/housing-board (GitHub Pages serves `main`)
- **Live share prices:** Cloudflare Worker `hsb-live` at https://hsb-live.plain-meadow-0e5d.workers.dev
  (source in `worker/`, deployed by Cloudflare Workers Builds from this repo)

## How it runs

- `.github/workflows/update-housing-data.yml` runs `fetch.py` daily at 03:37 UTC
  (about 7:37 PM Pacific the night before; GitHub often starts it hours late, which is
  why it is set early). "Run workflow" on the Actions tab runs it on demand.
- Each run writes and commits `data.json` (everything the pages show), `brief.json`
  (the filing brief) and `narrative.json` (running state: narrative, claims ledger,
  X accounts, news screen cache, earnings-call summaries).
- Repository secrets (names only, values never go in chat): `FRED_API_KEY`,
  `SEC_USER_AGENT`, `ANTHROPIC_API_KEY`, `X_BEARER_TOKEN`.
- From a Claude session with GitHub access:
  `gh workflow run update-housing-data.yml -R daveonealpern/housing-board --ref main`,
  then `gh run watch` and `gh run view --log`.

## Files

| File | What it does |
|---|---|
| `fetch.py` | The collector: FRED, SEC EDGAR, Redfin, futures, news, X, Claude calls |
| `index.html` | The board |
| `app/index.html`, `app/sw.js`, `app/manifest.webmanifest` | The phone app and its service worker |
| `summary.js` | Helpers shared by the board and the app (narrative, news rows, X posts, earnings calls, billing banners, live quotes) |
| `worker/` | The live quotes Worker |
| `SETUP.md` | Setup steps and a section per feature |
| `guidance.json` | Guidance Track Record ledger: every builder promise, result and source (not read by the pages yet) |
| `tools/track-record/` | Staging code for the Guidance Track Record: scoring method and layout preview generator |

## Features, in brief

- **Data:** about 44 FRED series, 10 public builders' 10-Q/10-K metrics, Redfin resale
  for Ventura County, California and the US, 7 commodity futures with year-to-date
  charts, construction costs, land bankers (Millrose, Forestar, Five Point plus private).
- **Filing brief:** rewritten by Claude whenever a builder files a 10-Q or 10-K.
- **Daily narrative:** national, California and the West, Ventura County. Follows on
  from the prior edition, tracks open claims, explains any reversal ("Revised call"),
  cites sources [n], at most 5 changes a day.
- **Earnings calls:** a summary of what management said on each builder's and land
  banker's latest call (from a free transcript when one turns up, otherwise from the
  SEC-filed release). New ones appear automatically when companies report.
- **News feeds:** public builders, CA private builders, land banking, West, Ventura.
  Every headline passes a business-news screen (Claude Haiku), decisions cached.
- **X posts:** 22 confirmed official accounts (public builders, SoCal private builders,
  capital groups, John Burns, Zonda, CBIA, BIA SoCal). Posts older than 45 days are
  ignored; promotional posts are screened out.
- **Credit alerts:** banners on the board and every app tab when the Claude or X
  account is low, out, over a limit or rejected, with a link to buy more.
- **Phone app:** collapsible sections remembered per phone, Collapse all, Show N more,
  updates load on the next launch.

## Costs (as of Dec 4)

- **Claude API:** budget about $6 to $7 a month (narrative daily, briefs and earnings
  summaries when filings land, Haiku screens). Account spend limit $100.
- **X API:** pay per post read. $18.77 left on Dec 4, of which $8.77 is free credit that
  expires about 3 months after the first purchase (late February 2027). Recent spend
  is about 3 to 4 cents a day. A $10 monthly spending limit is recommended.

## Conventions

- No em dashes in any prose the pages show; the collector strips them from Claude output.
- The app uses the CLC palette (gold on charcoal). Cinzel and Inter only.
- Bump `VERSION` in `app/sw.js` whenever the app changes.
- `narrative.json` is state, not output. Edit it only to correct a bad entry, and keep
  `indent=2` so diffs stay readable.
- Commit messages end with the session's attribution lines.
- Routine fixes go straight to `main`. A branch a Claude session creates cannot be
  deleted from the session, so make one only when a pull request is really needed.

## Changes on Dec 4 (midday session)

- **Costs feed false alarm fixed.** The board showed "News feed 'costs' has not refreshed
  for 4 days" because NAHB had posted nothing cost-themed since Nov 13; the feed was fine.
  A reachable feed with nothing on topic no longer counts toward the stale-feed alarm (a
  real outage still alarms after 3 days). The costs list now keeps earlier cost posts
  while they are within 60 days, and "construction job" counts as a cost word.
- **Earnings summaries upgrade to the call.** Most builders release after the close and
  hold the call the next morning, so the nightly run summarizes the release before the
  call exists. For 10 days after a release, each run now looks for a transcript and
  rewrites a release-only summary once from the call; the rewrite reaches the narrative
  as new evidence. First live case is Toll (see below).
- `__pycache__` is no longer tracked (`.gitignore` added).
- Verified with a manual run at 16:15 UTC: success, 0 errors.
- Evening cleanup: deleted the 4 runs of the temporary "Source probe" workflow, so it no
  longer shows on the Actions tab. Everything tracked on `main` is in use.

## Open items

- **Stale branches for David to delete** on the Branches page
  (github.com/daveonealpern/housing-board/branches, trash icon on each). Claude sessions
  can push to `main` but the GitHub proxy refuses branch deletion, by API or git. All
  three are unneeded; last commits, should one ever be wanted back:
  `probe` c087cd2 (4 unmerged commits of a throwaway source probe, Nov 19),
  `light-mode-2026-11-20` 7668968 and `intel-app-icon-2026-11-25` 0306fb4 (both merged).
- **X accounts not confirmed** (the collector retries monthly and on manual runs):
  Taylor Morrison, Brookfield Residential, Olson, Risewell, Rancho Mission Viejo,
  Millrose, Forestar, Five Point, Varde, Kennedy Lewis, Walton. D.R. Horton, Century
  and NVR have no official accounts.
- **December earnings:** Toll reports after the close Monday Dec 7 (call Dec 8, 8:30 a.m.
  ET), so the Dec 8 board should carry a release-based summary that upgrades to the call
  within a day or two. Lennar and KB Home had not announced dates as of Dec 4 (last year:
  Dec 16 and Dec 18). Worth a glance the morning after each.
- **Transcript search** through Bing occasionally returns malformed RSS; the summary
  then falls back to the earnings release (and now retries for 10 days). No action
  needed unless it becomes common.
- **Guidance Track Record (next build, approved Dec 6):** the builder and land bank index
  formerly called Say/Do. Name, label and headline approved; stays public on GitHub (a
  privacy guard comes later only if it is sold). Ledger committed as `guidance.json`;
  three layout options rendered in the board's own styling and waiting on David's pick.
  Full state in the project doc `claude/Guidance-Track-Record-HANDOFF-2026-12-06.md`.
  When Toll reports (Dec 7), add its FY26 Q4 result to `guidance.json`.
