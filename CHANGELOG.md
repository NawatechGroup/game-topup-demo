# Changelog

All notable changes are listed here, newest first.

## Unreleased

- Players can download their order history as CSV from the orders page.

## v2.0.0 - 2026-12-14

Phone sign-in, multi-item orders with per-item refunds, and a container image that QA tools can build and test
in browsers and through the API.

Breaking: `Order` no longer has `product` and `voucher_code` columns (they moved to `OrderItem`; the migration
moves existing orders); `GET /api/orders/<id>` returns the order's fields at the top level (`order` is still there);
anonymous visitors are sent to `/login` (phone) instead of `/accounts/login/`.

- docs: `docs/qa-runs.md`, how QA tools build, sign in to and test the running app; README and test conventions updated
- feat: onboarding steps for new players (`/onboarding/1` to `/onboarding/4`)
- feat: test-setup API for automated QA runs (`/api/test/orders`, `/api/test/synthetic/run`, `/api/test/outage`; `SEED_API=1` only)
- feat: orders with several items; players refund one item at a time (price minus its cashback share) and get an SMS; ops refunds what is left of an order
- feat: players sign in with phone number + OTP; stub SMS inbox at `/sms` in demo mode
- feat: container image (`Dockerfile`, port 8000) and `GET /health`; CI job `container`

## v1.1.0 - 2026-12-11

Back office and 24/7 monitoring.

- feat: synthetic transaction check across partner × route × payment type, with alerts, an optional signed webhook and demo outage switches (command, API and ops page)
- feat: ops refunds delivered orders to the store balance; finance daily settlement per payment type (API and pages)
Known limit: the per-player promo claim limit is stored but not enforced yet.

## v1.0.0 - 2026-12-11

First release of the game top-up store.

- feat: cashback promo codes with minimum purchase, validity dates and total quota; `GET /api/promos`
- feat: players buy top-up packages through a route and payment type and get a voucher code; outages fail the order without taking money (API and web page)
- chore: replace the HR reimbursement demo with a game top-up store: catalog (games, packages, partners, routes, payment types), roles (player, ops, finance), `seed_demo`, JSON login, `/api/me` and `/api/catalog`

Known limit: the per-player promo claim limit is stored but not enforced yet.

## Earlier versions (HR reimbursement demo, retired)

## v0.2.0 - 2026-12-11

The full claim flow: submit, manager decision, finance payment. Plus test tooling for the QA agent.

- test: shared Gherkin step library, example claim lifecycle scenarios, `tests/qa_agent/` folder, `qa-agent` workflow and `docs/test-conventions.md`
- feat: finance marks approved claims as paid (API and Payments page)
- feat: managers approve or reject their team's submitted claims (API and Team approvals page)
Known limit: category limits are stored but not enforced yet.

## v0.1.0 - 2026-12-11

First release: employees can submit reimbursement claims and follow them.

- feat: employees submit claims and see their own history (API and web page)
- feat: employee, manager and finance roles; claim categories with a limit per claim; `seed_demo` command; JSON login, `/api/me` and `/api/categories`
- chore: Django 5.2 project, pytest setup and the `ci` workflow
- chore: repository setup (README, PR template, changelog)

Known limits: category limits are stored but not enforced yet; claims can't be approved or paid yet.
