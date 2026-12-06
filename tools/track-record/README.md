# Guidance Track Record: staging code

Not run by the nightly workflow yet. Kept here so the build does not depend on any one chat session.

- `score.py`: the scoring method, written to move into `fetch.py` unchanged. `python3 score.py ../../guidance.json` prints each builder's score.
- `make_preview.py` + `preview_template.html`: builds the layout preview from the board's own stylesheet.
  `python3 make_preview.py ../../index.html ../../guidance.json preview.html` (run from this folder).

The data of record is `guidance.json` at the repository root: one row per promise (company, quarter, metric,
guided range, reported result, sources, verified flag), plus every full-year guide and final count.
