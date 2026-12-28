# Housing Signal Board: handoff

State as of December 28, 2026. Start any new chat about the board by reading this
file and SETUP.md. The repository is the single source of truth: every change from
every chat session lives in its commit history.

## What it is

- **Board (desktop):** https://daveonealpern.github.io/housing-board/
- **Phone app (home-screen web app):** https://daveonealpern.github.io/housing-board/app/
- **Repository:** daveonealpern/housing-board (GitHub Pages serves `main`)
- **Live share prices:** Cloudflare Worker `hsb-live` at https://hsb-live.plain-meadow-0e5d.workers.dev
  (source in `worker/`, deployed by Cloudflare Workers Builds from this repo)

## How it runs

- `.github/workflows/update-housing-data.yml` runs `fetch.py`. On-time starts come from
  the `hsb-live` Worker's cron triggers at 12:20 UTC (4:20 AM Pacific in winter) and
  01:30 UTC (5:30 PM Pacific), which call the workflow through workflow_dispatch using the
  Worker secret `GH_DISPATCH_TOKEN` (setup in SETUP.md, "When it runs"). GitHub's own
  03:37 UTC schedule stays as a fallback; it has started 9 to 11 hours late, so a
  scheduled run stops at its first step when a run succeeded in the last 6 hours.
  Overlapping runs queue, and each run checks out the latest `main` (not the commit it
  was queued on). "Run workflow" on the Actions tab runs it on demand.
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
| `summary.js` | Helpers shared by the board and the app (narrative, news rows, X posts, earnings calls, billing banners, live quotes) and the Guidance Track Record component (`gtrHtml`, `gtrMount`) |
| `worker/` | The live quotes Worker |
| `SETUP.md` | Setup steps and a section per feature |
| `guidance.json` | Guidance Track Record ledger: every builder promise, result and source; scored nightly into `data.json` (`track_record`) |
| `tools/track-record/` | Reference scoring, the layout preview generator, and `pull_sources.py` with its saved sources (`sources/`: releases, 10-K California passages, transcript guidance excerpts), the audit trail for `guidance.json` |
| `.github/workflows/gtr-sources.yml` | Manual source pull for the Track Record (SEC releases and transcript excerpts) |
| `gtr_auto.py`, `.github/workflows/gtr-auto-test.yml` | Automatic Track Record entry from each earnings release, and its manual self-test |

## Features, in brief

- **Data:** about 44 FRED series, 10 public builders' 10-Q/10-K metrics, Redfin resale
  for Ventura County, California and the US, 7 commodity futures with year-to-date
  charts, construction costs, land bankers (Millrose, Forestar, Five Point plus private).
- **Filing brief:** rewritten by Claude when a builder's earnings release comes out, and
  again when its 10-Q or 10-K adds the detail.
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
- **Guidance Track Record:** how reliably each builder does what it tells investors,
  0 to 100, from the hand-checked ledger `guidance.json`, for every public homebuilder
  with California operations (10: Toll, PulteGroup, Hovnanian, Lennar, KB Home,
  D.R. Horton, Meritage, Dream Finders, LGI, Century). Builder tiles, builder cards, then
  the analyst layer. On the board after the
  Builder brief; in the app's Builders tab after "What management is saying".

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

## Changes on Dec 28

- **"All jobs have failed" email fixed** (David, 7:00 AM). GitHub's 03:37 UTC fallback
  started at 12:21 UTC, 30 seconds after the Worker's 12:20 run, and queued behind it. When
  it ran, `actions/checkout` checked out the commit it was queued on, from before the 12:20
  run's data commit, so it rebuilt `data.json` and `narrative.json` from the old state and
  its push conflicted with the run before it. Nothing was lost: the 12:20 run had already
  published (data generated 12:25 UTC). Fixes in `update-housing-data.yml`: checkout uses
  `ref: main`; a scheduled run skips when a run succeeded in the last 6 hours (needs
  `actions: read`), which also saves a duplicate set of X reads; a rebase conflict now
  aborts with the file names instead of retrying a pull that cannot succeed. Verified with
  a manual run at 15:02 UTC: checkout from latest main, 44/44 series, pushed. The skip step
  is first exercised by the next late fallback.

## Long-view cycle charts (in review, Dec 12; not on the board yet)

- Review page (private artifact): https://claude.ai/artifact/Bu7kHQaHr5e67u96m8SEdL. Round 3 has a
  16-gauge "Better or worse?" scorecard (Jan 2007 / Jan 2008 / today, 3-month trend, range strip),
  four housing relationship charts back to 2000 (David marked "Supply and price" and "Affordability"
  to keep), three economy charts (jobs and credit, rates and the yield curve, lock-in), a five-year
  close-up (NAHB incentives and price cuts, new homes for sale by stage) and nine Western metros
  (ranking table plus price cards since 2000). A PDF of round 2 was delivered.
- Data, all free, pulled by two manual workflows: `cycle-data.yml` -> `tools/cycle/pull_cycle.py` ->
  `cycle/series.json` (Census, CPI, income, weekly earnings), and `cycle-extra.yml` ->
  `tools/cycle/pull_extra.py` -> `cycle/extra.json`, `cycle/nmdb_outstanding_national.csv` (FHFA
  National Mortgage Database) and `cycle/nahb_splq.txt` (NAHB special-question history, June 2026
  report; Jul to Nov 2026 values typed in from NAHB releases in the page builder).
- Page builder: `tools/cycle/preview/` (`build3.py` -> `data3.json`, `assemble3.py` fills `template3.html`;
  `data2.json` is the round-2 monthly set with income interpolated). Scripts use absolute paths under
  `/home/claude/cyclepreview/`; copy them there or edit the paths. Move into the board proper once
  David picks what goes live.
- David passed on the builder backfill (backlog, cancellations, builder incentive %) for now: free or
  near-free data only until the specifics are settled. Ventura County permit and payroll series did not
  resolve on FRED; the page shows n/a.

## Changes on Dec 12

- **Track Record results now enter themselves** (David approved). `gtr_auto.py`, run by
  `fetch.py` before scoring: on each new earnings release (8-K Item 2.02, exhibit 99) Claude
  returns the reported figure for every pending promise, the final full-year figure, and any
  new next-quarter and full-year guidance, each with its exact source line. A figure is
  written only when its line is found in the source and carries the number; anything else
  shows as one issue for a manual check. For builders that guide on the call (D.R. Horton,
  Pulte, Century) it also reads the roic.ai transcript, for up to 10 days. Auto rows carry
  `"auto": true`, the accession and the quoted line; release text is saved under
  `tools/track-record/sources/` (transcripts as quoted lines only). Per-builder state in
  `guidance.json` `auto`, seeded with the releases already entered by hand. The data
  workflow now commits `guidance.json` and the sources. One Claude call per release, well
  under $1 a month.
- **Self-test** (manual workflow `gtr-auto-test.yml`, re-enters each builder's latest
  release and compares): Toll 6 of 6, Meritage 2 of 2, LGI 1 of 1 matched. It caught a
  hand-entry error: Hovnanian's FY26 Q4 margin is 13.6% (the domestic figure the release
  compares with its guide), not 13.0% (total); corrected, Hovnanian 70.0 to 71.2. D.R.
  Horton's Q4 margin is not stated in its release, so auto entry now reads the call when
  results stay pending. Dream Finders' reiterated full-year guide is skipped by design.
  First live run: Lennar, expected about Dec 16.

## Changes on Dec 11

- **"1 issue" badge fixed** (David, 7:28 AM). FRED allows 120 requests a minute and a run
  makes about 130 (three per series), so one late series hit HTTP 429 on Dec 10 (WPU137) and
  Dec 11 (WPU1333) and showed empty. FRED calls are now spaced 0.6 s apart, retry 429 after
  20 s then 40 s and 500 to 504 after 4 to 8 s, and a series that still fails keeps the last
  run's values (one issue line, "showing the previous values"). Verified with two manual runs
  (15:30 and 15:36 UTC): all 44 series, 0 issues.
- **App "Next" chip now comes from data.** It showed "Next: Toll Brothers, December" after Toll
  had reported Dec 7, because it came from the brief's hand-written list. `next_reports()` in
  `fetch.py` estimates each builder's next results release as its last 8-K Item 2.02 plus 91
  days ("Next results: Lennar, about Dec 16"). Service worker v18.
- **Brief now follows earnings releases** (David approved, 8:04 AM: "keep information as
  current as possible"). `refresh_brief()` rewrites when a builder's earnings release (8-K
  Item 2.02, exhibit 99) covers a quarter it has not read, and again when the 10-Q or 10-K
  for that quarter adds segment and land detail. `covered` tracks filings read,
  `covered_releases` releases read; `_quarter_end_after()` works out the release's quarter
  from the last period read. A filing's numbers replace a release's in `metric_history` for
  the same quarter. Run at 16:07 UTC rewrote the brief from Toll's Dec 7 release ("Brief
  updated Dec 11"). `_brief_row()` now formats rows as the pages expect (quarter "Oct 2026",
  margin "23.0% (25.3% adj)"). About 40 extra rewrites a year, under $1 a month.

## Changes on Dec 9

- **Track Record cards easier to read** (David's request). Under each score bar, a key names
  each color and shows points earned out of the maximum ("Kept the promise 36 of 40",
  "Close each quarter 24 of 40", "Full year 15 of 20"; maxima scale up when a builder has no
  number for a part, e.g. Dream Finders "Full year 45 of 100"). The full-year row now reads
  "final result vs the first guide's midpoint" and each year says whether the result landed
  above, inside or below the first range (`where` from `pull_track_record()`). David had read
  Toll's FY25 -0.9% as a miss although 11,292 sat inside 11,200 to 11,600; the figure is
  measured from the midpoint, and the label now says so. Service worker v16.
- **Score bar replaced by three part boxes** (David's idea; he chose option B, stacked rows,
  with box lengths proportional to each part's points). Each card now shows "Kept the
  promise", "Close each quarter" and "Full year" on their own rows: a box filled to the
  share earned, drawn as long as the part's maximum (a 20-point box is half a 40-point
  one; scaled for builders that lack a part), and "36 out of 40" at the right. Replaces the
  single stacked bar and the key added earlier the same morning. Service worker v17.

## Changes on Dec 8

- **Track Record tiles: labeled strip** (David chose option A of three rendered options,
  https://claude.ai/artifact/Jm5JmkVUtKzS9wEx7ZNXb5). Each tile's position strip now has a
  caption ("All 10 builders, index 30 to 80"), a scale zoomed to the whole tens the scores
  span, a labeled average and a key (gold dot = this builder, open circles = the others,
  dashed line = average); tap a circle for that builder. `gtrStrip()` in `summary.js`.
  Service worker v14.
- **Worker start attempts are recorded.** The 5:30 PM trigger on Dec 8 did not start a run;
  the reason was only in Worker logs. Each attempt's outcome (GitHub's answer, never the
  token) now goes to the KV namespace `hsb-live-status` (binding `STATUS`) and shows on the
  Worker's home page, https://hsb-live.plain-meadow-0e5d.workers.dev/.
- **Late updates fixed (pending one setup step).** David saw the Dec 7 board at 6:54 AM
  Pacific on Dec 8: GitHub had started the scheduled run at 6:51 AM, 11 hours late (the
  four runs before were 9 to 11 hours late too), and it landed at 6:57 AM. The `hsb-live`
  Worker now has cron triggers that start the workflow at 4:20 AM and 5:30 PM Pacific
  through the GitHub API; they need the Worker secret `GH_DISPATCH_TOKEN`, which David
  adds (SETUP.md, "When it runs"). The data workflow now queues overlapping runs and
  retries its push after a rebase.

- **Token test result (Dec 8, 7:10 PM Pacific):** the Worker reached GitHub, which answered
  401 "Bad credentials", so the saved `GH_DISPATCH_TOKEN` is not a valid token (most likely a
  partial or wrong paste). Fix: regenerate the token in GitHub, paste the full `github_pat_...`
  value over the Worker secret. The Worker now trims spaces and quotes from the token. The
  one-time 03:10 UTC test trigger is removed. David regenerated the token at 7:43 PM; a
  one-time 04:20 UTC test started the workflow (GitHub answered 204), so on-time starts work.
  That test trigger is removed too.
- **Track Record: Toll FY26 Q4 entered** (David asked, 9:39 PM). From the Dec 7 release
  (SEC Ex. 99.1, saved under `tools/track-record/sources/TOL/`): Q4 3,432 homes against
  3,450 to 3,550 and 25.3% adjusted margin against 26.0% (both short); FY26 10,484 homes;
  new FY27 Q1 guide 1,600 to 1,700 at 25.0%; FY27 guide 8,500 to 9,500. The FY27 Q1
  promise rolled the 12-quarter window to 2024 Q2 to 2027 Q1 for every builder (rule as
  designed), which moved other scores by up to 2.6 points; Toll 75.1 to 74.8, average 57.1
  to 57.6. `data.json` was rescored directly with `pull_track_record()`. The promise grid
  now groups boxes by calendar year (partial years at the ends get narrower groups)
  instead of fixed fours that read "2024 Q2+". Service worker v15.
- **Colton Lee website integration.** Plan David approved: market tiles and a lead-and-link
  summary embedded on coltonlee.net, plus a weekly blog post (drafts first) for SEO.
  Built: `embed/markets/`, `embed/summary/`, `embed/preview/`, `tools/website/weekly_post.py`,
  `tools/website/publish_wix.py`, `.github/workflows/weekly-post.yml` (details in SETUP.md,
  "Colton Lee website"). Wix Blog installed on the Colton site Dec 8 by API. Waiting on
  David: Wix API key as GitHub secret `WIX_API_KEY`; then send the Dec 7 sample
  (`website/samples/2026-12-07.json`) as the first draft to check how Wix renders it.
  Placement on the site belongs to the website project; its handoff is the project doc
  `claude/Colton-Website-Market-Section-HANDOFF-2026-12-08.md`. Licensing rule: the
  board's Yahoo prices and ICE spreads never go on the website. GTR stays off the website
  for now (Warden and CLC separation).

## Changes on Dec 7

- **Guidance Track Record now covers all ten public builders operating in California**
  (David's request; commit bad0e77, data run 9d81b87). Added Lennar, PulteGroup, Meritage, Hovnanian, Century Communities,
  LGI Homes and Dream Finders (in California through Beazer since Oct 20, 2026). Not
  included, checked: NVR, M/I Homes, Green Brick, Smith Douglas (no California); Tri Pointe,
  Taylor Morrison, Landsea, Beazer (no longer public). 105 new quarterly rows and 74 new
  full-year guides, every figure read from the SEC release or a verbatim call transcript,
  then machine-checked against the saved source text (460 figures, all found; Meritage's
  2026 full-year guides were worded against 2025 and converted, as noted on those rows).
- **Scoring changes needed for ten builders:** quarters line up by calendar quarter (fiscal
  years differ); next-quarter promises are scored over the 12 calendar quarters the grids
  show; a builder with no number for a part (Dream Finders gives no next-quarter guidance,
  Century no margin number) is scored on the parts it has, scaled to 100. Toll (75.1) and
  KB (61.8) are unchanged; D.R. Horton moved 58.5 to 59.8 because its fiscal Q1 2024
  (Oct to Dec 2023) now sits outside the window. Hovnanian's revenue shows in millions.
- **Source pull:** manual workflow `gtr-sources.yml` saves releases, 10-K California
  passages and transcript guidance excerpts under `tools/track-record/sources/`. The first
  transcript pull briefly committed whole transcripts; they were cut to excerpts in the
  same session (whole copies remain in git history only).
- Service worker v13.

## Changes on Dec 6

- **Guidance Track Record shipped** (commit fbf2937) on the board and in the app (service
  worker v12). One shared component in `summary.js`: its own styles keyed to each page's
  colors (light mode on the board only, the app stays dark), a tooltip that opens on tap as
  well as hover, charts drawn at real size, safe on the app's per-minute refresh. Scores
  come from `pull_track_record()` in `fetch.py`, written nightly to `data.json`
  (`track_record`). Verified on the live board and app after a manual run (0 errors).
- **Board layout bug fixed (predated this):** the builder benchmark tiles' "units (about X a
  year ago)" note ran past the card on one line, so the whole board scrolled sideways on
  phones (142px) and desktop (75px). The change and units notes now stack under the value.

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
  longer shows on the Actions tab. Everything tracked on `main` is in use. David deleted the
  three stale branches by Dec 6; `main` is the only branch.

## Open items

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
- **Guidance Track Record next steps:** results due soon: Lennar
  FY26 Q4 (mid-December), KB FY26 Q4 (mid-December); Pulte, Meritage, Century, LGI, Dream
  Finders Q4 2026 in late January to February (steps in SETUP.md). Hovnanian and Meritage
  gave no guidance for their next quarter. Verify D.R. Horton's FY24 Q4 guide against a
  verbatim transcript. The phone layout is long with ten builders (about 8,700px on the
  board's phone view); David has three rendered options for a compact phone layout
  (https://claude.ai/artifact/9otyHSFe65maYD2Wu943Em; A, a ranked list, recommended). Later: automatic guidance extraction (confirm the cost with David first), the land
  banker panel. Full state in the project doc
  `claude/Guidance-Track-Record-HANDOFF-2026-12-06.md`.
