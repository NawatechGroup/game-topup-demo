# HR Reimbursement Demo

A small Django app for submitting and approving employee expense claims.
It exists only to demo an AI QA agent: the agent reads each pull request,
writes test cases, and runs them in CI.

**Dummy data only.** No real people, money or company data belong in this repo.

## Branching (trunk-based)

- `main` is the only long-lived branch. It is protected: changes go in only
  through a pull request, and force pushes are blocked.
- Every change goes through a short-lived branch and a pull request,
  merged with **squash merge**. The branch is deleted after merging.

| Branch | Use |
|---|---|
| `feat/<short-name>` | a new feature, e.g. `feat/claim-limits` |
| `fix/<short-name>` | a bug fix |
| `qa/pr-<number>` | test code written by the QA agent for that PR (e.g. `qa/pr-12`) |
| `release/<version>` | optional release branch; PRs to it also start the QA agent |
| `chore/<short-name>` | tooling, CI, docs |

Agent tests live in `tests/qa_agent/`. The QA agent's result is the `qa-gate`
status check on each PR (see the integration contract NWT-GOO-QA-INT-001).

## Commit and PR titles

Start with a type: `feat:`, `fix:`, `test:`, `chore:` or `docs:`.
Example: `feat: reject claims above the category limit`.
The PR description says what changed, why, and how it was tested
(see the PR template). The QA agent reads these, so write them clearly.

## Releases

Tag `main` with a version (`v0.1.0`, `v0.2.0`, ...) and add release notes
on GitHub Releases and in `CHANGELOG.md`.

## How to run

Needs Python 3.12.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Load the dummy data (safe to run again):

```bash
python manage.py seed_demo
```

| User | Role | Notes |
|---|---|---|
| `budi` | manager | manages andi, eka and dewi |
| `citra` | finance | pays approved claims |
| `andi`, `eka` | employee | |
| `dewi` | employee | **locked account** (inactive), used to show an environment issue |

All demo users share the password in `claims/demo_data.py`.

Health check: <http://127.0.0.1:8000/healthz>

## Tests

```bash
pytest                          # everything except the agent's folder is collected by CI
pytest --ignore=tests/qa_agent  # what the `ci` check runs
```

Test conventions, shared fixtures and the Gherkin step list: [docs/test-conventions.md](docs/test-conventions.md).

Two workflows run in GitHub Actions:

| Workflow | Runs | Status check |
|---|---|---|
| `ci` | every PR to `main` or `release/**`, and every push to `main` | `ci` |
| `qa-agent` | pushes to `qa/**` (tests written by the QA agent) | none; the agent writes `qa-gate` |
