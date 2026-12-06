# Guidance Track Record: staging code

Design and reference code. The live scoring is `pull_track_record()` in `fetch.py`, and the live
section is the Guidance Track Record component in `summary.js`; use these files to try layout
changes before porting them there.

- `score.py`: the scoring method, written to move into `fetch.py` unchanged. `python3 score.py ../../guidance.json` prints each builder's score.
- `make_preview.py` + `preview_template.html`: builds the layout preview from the board's own stylesheet.
  `python3 make_preview.py ../../index.html ../../guidance.json preview.html` (run from this folder).

The data of record is `guidance.json` at the repository root: one row per promise (company, quarter, metric,
guided range, reported result, sources, verified flag), plus every full-year guide and final count.
