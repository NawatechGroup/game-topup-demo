# Game Top-up Store Demo

A small Django store where players top up in-game currency for made-up games.
It exists only to demo AI-assisted QA: a QA agent reads each pull request and the
release notes, writes test cases and runs them against the app (browsers and API),
and a synthetic transaction check watches every source × route × payment type.

**Dummy data only.** The games, partners, people and phone numbers are made up.
No real customer, partner or company data belongs in this repo.

## What the store does

| Area | What it covers |
|---|---|
| Catalog | 3 games, 7 top-up packages, 3 partners (sources), 4 routes (app, web, USSD, outlet), 4 payment types (pulsa, e-wallet, virtual account, store balance) |
| Sign-in | Players sign in with phone number + OTP by SMS (stub SMS inbox at `/sms` in demo mode); staff use username and password |
| Top-up | A player buys one or more packages through a route and pays; each item gets a voucher code, or the order fails if the payment type or a partner is down |
| Promo | Cashback promo codes with a minimum purchase, validity dates and a total quota; the cashback goes to the store balance |
| Refund | A player refunds one item of an order (price minus its share of the cashback) and gets an SMS; ops refunds whole orders with a reason |
| Back office | Ops sees all orders; finance sees the daily settlement per payment type |
| Synthetic check | A probe account buys a top-up for every partner × route × payment type; failures open an alert for ops |

## Roles

| User | Role | Notes |
|---|---|---|
| `andi` | player | phone `081200000001`, store balance Rp 50.000 |
| `eka` | player | phone `081200000002`, store balance Rp 0 |
| `budi` | ops | customer support and monitoring |
| `citra` | finance | settlement reports |
| `dewi` | player | **locked account** (inactive), used to show an environment issue |
| `probe` | player | account for the synthetic transaction check; left out of reports |

Players sign in at `/login` with their phone number; in demo mode the code is shown on the page and in
`/sms`. Any new number becomes a new player. Staff sign in at `/accounts/login/`; all demo users share
the password in `store/demo_data.py`.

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

Open <http://127.0.0.1:8000>. Health check: <http://127.0.0.1:8000/health>

| Environment variable | Default | Use |
|---|---|---|
| `DEMO_MODE` | `1` | show the login code on the page and open the SMS inbox at `/sms` |
| `SEED_API` | `0` | `1` turns on the test-setup API under `/api/test/` |
| `DB_PATH` | `db.sqlite3` | SQLite file |

### As a container

```bash
docker build -t game-topup-demo .
docker run --rm -p 8000:8000 game-topup-demo   # demo mode and test API on, dummy data loaded
```

QA tools build this image for each pull request and test it in browsers and through the API.
What they need to know (sign-in, pages, test API, example scenarios): [docs/qa-runs.md](docs/qa-runs.md).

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

1. Sign in with `081200000001` (Andi; the code is on the page), tick "300 Permata", pay with e-wallet, promo `HEMAT10`: voucher code and cashback. On the order page, refund the item: the refund amount and an SMS in **Kotak SMS**.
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
| `ci` → job `container` | same as `ci` | builds the image and checks it answers (`scripts/container_smoke.sh`) |
| `qa-agent` | pushes to `qa/**`, or started by hand (older setup where an agent pushes test code) | none |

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

A QA tool that tests the running app reports its result on the PR as a status check
and a comment. It is advice for the person who decides go or no-go; the tool can't merge.

## Commit and PR titles

Start with a type: `feat:`, `fix:`, `test:`, `chore:` or `docs:`.
Example: `feat: limit promo claims per player`.
The PR description says what changed, why, and how it was tested
(see the PR template). The QA agent reads these, so write them clearly.

## Releases

Tag `main` with a version and add release notes on GitHub Releases and in
`CHANGELOG.md`. The QA agent also reads the release notes.
