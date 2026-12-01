# Airworthiness Agent Rules

These rules apply automatically to all agent sessions in `Airworthiness`.

## 0. Communication Style (Important)
- **Plain English only**: Avoid technical jargon and unexplained acronyms. Explain any technical choice in simple business or aviation terms.
- **Easy to scan**: Use short sentences, plenty of spacing, and bullet points with **bold lead-ins**. Never write dense walls of text.
- **One thing at a time**: Ask one clear question or suggest one next step at a time.
- **Suggested next step**: Always end every reply with **Suggested next step:** followed by one clear, self-contained prompt the user can copy or reply to directly.

## 1. Context & Required Reading
- **Project**: Continuing airworthiness platform for UK owners, operators, Part-CAO, Part-CAMO, and Part-145 organisations and licensed engineers.
- **Phase**: Private Beta (UK Government Service Manual). Scope is the Part-CAO core loop for Part-ML aircraft (`prompts/private-beta.md`, `prompts/private-beta-continuation.md`).
- **Before making changes**:
  - Read `design-system/Decisions.md` and `design-system/SampleData.md` (sample world date: **18 November 2026**).
  - Check `CONTRIBUTING.md` for branch, PR, and commit conventions.

## 2. Regulatory, Assurance & Traceability Rules
- **Regulation is the spec**: Any new or changed regulatory claim must cite its source (e.g., `ML.A.305`, `AMC1 CAO.A.025`, `CAP 562 C-90`). Mark unsourced claims `To Be Checked`—never guess.
- **Traceability**: Any change in behaviour must update `requirements/traceability.csv` in the same PR. Every requirement traces to a test.
- **Hazards & Decisions**:
  - New hazards or mitigation changes must update `assurance/hazard-log.md`.
  - Product/interface/regulation decisions go in `design-system/Decisions.md`.
  - Architecture decisions and new CAA-regulated functions (REQ-176) get an ADR in `architecture/decisions/` before release.
- **Immutability**: Never delete records in the product or in repository record documents; mark superseded entries as superseded.
- **Accessibility**: Pages added or changed (app or canvas) must pass the Accessibility Checklist in `design-system/Components.md` and update `design-system/Accessibility.md` (WCAG 2.2 AA).

## 3. Suite & Multi-Client Guardrails (Web, iPad, API/PaaS)
When designing or changing features that span the web app, iPad app, or APIs:
- Keep backend APIs versioned and backwards-compatible so iPad clients in the field do not break on backend deploys.
- Preserve tamper-evident audit trails, electronic-signature requirements, and offline-sync safety for hangar/ramp use.
- Update `architecture/threat-model.md`, `assurance/asvs.md`, and `assurance/ncsc-self-assessment.md` when introducing new trust boundaries, auth flows, or data-exchange surfaces.

## 4. Security, Licensing & Git Hygiene
- **Never commit** secrets, `.env` files, regulatory source PDFs (fetch from CAA), or real aircraft/customer/personal records.
- **Licence**: `AGPL-3.0-only`, copyright Airworthiness Limited. Third-party code must be a pinned AGPL-3.0-compatible dependency in `pyproject.toml` + `uv.lock` (never copied in).
- **Branches**: Never push directly to `main`. Work on a descriptive feature/fix branch and use imperative commit messages (≤ 72 chars) citing requirement IDs.

## 5. Verification Commands
Run these checks before considering work complete (see `CONTRIBUTING.md` for required PostgreSQL env vars):
```sh
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run pytest
uv run python tools/check_traceability.py
```
To test the local Docker site (`https://localhost:8443`):
```sh
docker compose up --build --detach
```
