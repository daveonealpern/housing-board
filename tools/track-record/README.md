# Guidance Track Record: staging code

Design and reference code. The live scoring is `pull_track_record()` in `fetch.py`, and the live
section is the Guidance Track Record component in `summary.js`; use these files to try layout
changes before porting them there.

- `score.py`: the original three-builder scoring, kept for reference. The live method (calendar-quarter window, parts scaled when a builder gives no number) is `pull_track_record()` in `fetch.py`. `python3 score.py ../../guidance.json` prints each builder's score.
- `make_preview.py` + `preview_template.html`: builds the layout preview from the board's own stylesheet.
  `python3 make_preview.py ../../index.html ../../guidance.json preview.html` (run from this folder).

The data of record is `guidance.json` at the repository root: one row per promise (company, quarter, metric,
guided range, reported result, sources, verified flag), plus every full-year guide and final count.

## Sources (`sources/`)

`pull_sources.py`, run by the manual workflow `.github/workflows/gtr-sources.yml`, saves for each
ticker the text of every earnings release since mid-2023 (`<filed>_release_<accession>.txt`), the
California passages of the latest 10-K (`10k_california.txt`), and the guidance sentences from the call
transcripts listed in `transcripts.json` (`transcript_Q<n>_<year>.txt`, excerpts only). These are the
audit trail for the figures in `guidance.json`: each row's source names the release accession number or
the call it came from. `MODE=filings|transcripts|both`, `TICKERS=...`, `SINCE=YYYY-MM-DD`.
