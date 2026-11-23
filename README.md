# Money Engine

- `site-agency/`: preview-first local website agency. Lead scoring, preview sites, 3D pitch pages, automated outreach email engine. Start with `site-agency/README.md` and `site-agency/playbook.html`.
- `propfirm-system/`: prop-firm trading research engine (rules, risk guard, challenge simulator, Monte Carlo, random baseline). Research only; no strategy has passed the baseline test yet.

## Tests

    pip install -r requirements.txt
    ./run_tests.sh

Runs 24 unit tests (security escaping, lead parsing, email sequencing and opt-outs, prop-firm rule
enforcement, no-lookahead checks), both full pipelines, and a browser check of every generated page at
phone, tablet and desktop width. GitHub Actions runs the same suite on every push.
