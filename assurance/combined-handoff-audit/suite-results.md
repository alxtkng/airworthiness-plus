# Combined sandbox verification

30 November 2026. Local branch `codex/combined-demo`, commit `e69a686`. Git ancestry checks confirmed [all 33 handoff PR heads](handoff-pr-heads.tsv).

| Check | Result |
|---|---|
| Unit, integration and other repository tests | 2,513 passed |
| Chromium end-to-end repository cases | 125 passed |
| Chromium control sweeps | All 14 role and organisation combinations passed |
| axe and horizontal reflow | 4,473 checks passed |
| Static checks | Ruff lint and formatting passed, mypy passed across 798 source files, 500 of 500 requirements traced |

The results cover all 2,638 cases collected from this checkout. Runs used isolated PostgreSQL databases. The historical timestamp case ran in Linux with OpenSSL 3. The role navigation, accessibility and workflow tests ran in separate groups. During the instrumented run a Goods In click reached its five-second timeout. The targeted retry and the full 99-case workflow rerun passed.

[End-to-end case results](end-to-end-results.csv) · [Other test results](unit-test-results.txt) · [Control audit and scope](control-audit.md) · [Accessibility checks](accessibility-checks.csv) · [Accessibility fixes and retests](accessibility-retests.json)
