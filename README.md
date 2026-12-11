# Game Top-up Store Demo

A small Django store where players top up in-game currency for made-up games.
It exists only to demo an AI QA agent: the agent reads each pull request and the
release notes, writes test cases, runs them in CI, and a synthetic transaction
check watches every source × route × payment type.

**Dummy data only.** The games, partners, people and phone numbers are made up.
No real customer, partner or company data belongs in this repo.

## What the store does

| Area | What it covers |
|---|---|
| Catalog | 3 games, 7 top-up packages, 3 partners (sources), 4 routes (app, web, USSD, outlet), 4 payment types (pulsa, e-wallet, virtual account, store balance) |
| Top-up | A player buys a package through a route and pays; the order is delivered with a voucher code, or fails if the payment type or partner is down |
| Promo | Cashback promo codes with a minimum purchase, validity dates and a total quota; the cashback goes to the store balance |
| Back office | Ops sees all orders and refunds delivered ones; finance sees the daily settlement per payment type |
| Synthetic check | A probe account buys a top-up for every partner × route × payment type; failures open an alert for ops |

## Roles

| User | Role | Notes |
|---|---|---|
| `andi` | player | store balance Rp 50.000 |
| `eka` | player | store balance Rp 0 |
| `budi` | ops | customer support and monitoring |
| `citra` | finance | settlement reports |
| `dewi` | player | **locked account** (inactive), used to show an environment issue |
| `probe` | player | account for the synthetic transaction check; left out of reports |

All demo users share the password in `store/demo_data.py`.

## How to run

Needs Python 3.12.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo      # load or reset the dummy data; safe to run again
python manage.py runserver
```

Open <http://127.0.0.1:8000>. Health check: <http://127.0.0.1:8000/healthz>

## Synthetic transaction check

```bash
python manage.py synthetic_check                                  # one run, inside this process
python manage.py synthetic_check --base-url http://127.0.0.1:8000 # one run against a running server
python manage.py synthetic_check --base-url http://127.0.0.1:8000 --every 300  # 24/7, every 5 minutes
```

The exit code is 1 when a combination fails. Ops sees the matrix, the open alert and the
demo outage switches at `/ops/synthetic` (log in as `budi`).

| Environment variable | Use |
|---|---|
| `ALERT_WEBHOOK_URL` | optional: POST each new alert and each recovery there as JSON |
| `ALERT_WEBHOOK_SECRET` | optional: sign the body; header `X-Signature-256: sha256=<hmac>` |
| `SYNTHETIC_PASSWORD` | password of the `probe` account when `--base-url` is used (default: the demo password) |

## Demo script

1. Log in as `andi`, top up "300 Permata" with e-wallet and promo `HEMAT10`: voucher code and cashback.
2. Log in as `budi`, open **Synthetic check**, click **Jalankan sekarang**: all ✓ OK.
3. Click **Simulasikan gangguan** for Mitra B, run again: 11 ✕ Gagal and a red alert.
4. Click **Pulihkan** and run again: the alert closes.

## Tests

```bash
pytest --ignore=tests/qa_agent  # what the `ci` check runs
pytest tests/qa_agent           # tests written by the QA agent
```

Test conventions, shared fixtures and the Gherkin step list: [docs/test-conventions.md](docs/test-conventions.md).

Two workflows run in GitHub Actions:

| Workflow | Runs | Status check |
|---|---|---|
| `ci` | every PR to `main` or `release/**`, and every push to `main` | `ci` |
| `qa-agent` | pushes to `qa/**` (tests written by the QA agent), or started by hand | none; the agent writes `qa-gate` |

## Branching (trunk-based)

- `main` is the only long-lived branch. It is protected: changes go in only
  through a pull request with a passing `ci` check, and force pushes are blocked.
- Every change goes through a short-lived branch and a pull request,
  merged with **squash merge**. The branch is deleted after merging.

| Branch | Use |
|---|---|
| `feat/<short-name>` | a new feature, e.g. `feat/promo-claim-limit` |
| `fix/<short-name>` | a bug fix |
| `qa/pr-<number>` | test code written by the QA agent for that PR (e.g. `qa/pr-12`) |
| `release/<version>` | optional release branch; PRs to it also start the QA agent |
| `chore/<short-name>` | tooling, CI, docs |

Agent tests live in `tests/qa_agent/`. The QA agent's result is the `qa-gate`
status check on each PR. It is advice for the person who decides go or no-go;
the agent can't merge.

## Commit and PR titles

Start with a type: `feat:`, `fix:`, `test:`, `chore:` or `docs:`.
Example: `feat: limit promo claims per player`.
The PR description says what changed, why, and how it was tested
(see the PR template). The QA agent reads these, so write them clearly.

## Releases

Tag `main` with a version and add release notes on GitHub Releases and in
`CHANGELOG.md`. The QA agent also reads the release notes.
