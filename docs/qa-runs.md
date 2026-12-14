# Testing the running app (browser and API)

How an automated QA tool (for example a QA console that tests every pull request) builds this
store and tests it in browsers and through the API. Dummy data only.

## Build and start

| Item | Value |
|---|---|
| Build | `Dockerfile` in the repo root; no build arguments |
| Port | `8000` |
| Health check | `GET /health` returns 200 `{"status": "ok"}` |
| Env vars | none needed: the image sets `DEMO_MODE=1` and `SEED_API=1` |
| Start-up | migrates a fresh SQLite database and loads the dummy data (`seed_demo`) |
| Network | needs no internet access |

Every start is a clean store: the users, games, partners and promos below, no orders.

## Signing in

Players sign in with a phone number and a one-time code (no password):

1. Open `/login`, fill **Nomor HP** (e.g. `089100000001`), click **Kirim OTP**.
2. The code arrives by SMS. In demo mode the SMS inbox is at `/sms?phone=<number>`
   (each message in `<div class="sms-body">`, newest last). The text is
   `Kode OTP Selaras Anda: 123456. ...` (Selaras Mobile is the made-up operator of the numbers).
   Demo mode also shows the code on the login page (`#demo-otp`).
3. Fill **Kode OTP**, click **Masuk**. The home page then shows `Masuk sebagai <number>`.

A number that is not known yet becomes a new player with a demo store balance of Rp 100.000.
Number format: `08` followed by 8 to 11 digits. Limit: 30 codes or attempts per number per minute in demo mode.

**Use a different phone number for each browser and each scenario.** Several browsers test the
same app at once; a separate number keeps their orders, promo claims and SMS apart.

Staff numbers (`081200000003` ops, `081200000004` finance), the probe and the locked account
(`081200000005`) cannot use the OTP login. Staff sign in at `/accounts/login/` with username and password.

## Pages

| Page | What is on it |
|---|---|
| `/` | Shop: checkbox per item (label = item name, e.g. **300 Permata**), select **Channel**, select **Cara bayar**, field **Kode promo**, button **Beli**; active promos; order history |
| `/orders/<id>` | Order: table with one row per item (cells: game, item name, price, voucher code, **Refund** button), `Total: Rp ...`, promo line, and after a refund `<ul id="refunds">` with `<li>300 Permata: Rp 64.167</li>` |
| `/orders/<id>/refund/<item_id>` | POST (form with CSRF token): refund one item; a second time shows "Item sudah direfund" in `role="alert"` (HTTP 409) |
| `/orders` | My orders |
| `/sms` | Demo SMS inbox; `?phone=` for one number |
| `/onboarding/1` … `/onboarding/4` | Intro steps: "Langkah N dari 4" in `.progress`, button **Lanjut** (`#next-step`) |
| `/accounts/login/` | Staff login (username, password) |
| `/ops/orders`, `/ops/synthetic` | Ops pages (refund with reason, synthetic check matrix) |

Error messages after an action are in an element with `role="alert"`; success messages use `role="status"`.

## Test-setup API (`SEED_API=1` only)

| Call | Result |
|---|---|
| `POST /api/test/orders` `{"items": ["300 Permata", "550 Koin"], "promo": "HEMAT10", "phone": "089100000001"}` | 201 `{"order_id": 12, "status": "delivered", "phone": "..."}`. Normal store rules apply (400 with `error.code` otherwise). Route `app` and payment `ewallet` unless `channel` / `payment_method` are given. Signs the client in as that player. Without `phone`: the signed-in player. |
| `POST /api/test/synthetic/run` `{}` | `{"checked": 33, "failed": 0, "ok": true, "failures": [{"partner", "channel", "payment_method", "detail"}], "alert_open": false}` |
| `POST /api/test/outage` `{"kind": "partner", "code": "mitra-b", "down": true}` | turns a partner (or `"kind": "payment_method"`) off or back on |

## Store API used by tests

Session login (after the OTP login or the test API), JSON bodies, no CSRF token needed.

| Call | Notes |
|---|---|
| `GET /api/orders/<id>` | The order's fields at the top level: `price`, `status`, `cashback`, `refund_amount`, `items` (`id`, `product`, `name`, `price`, `cashback_share`, `voucher_code`, `refunded`, `refund_amount`), `refunds` (`item_id`, `name`, `amount`) |
| `POST /api/orders` `{"products": ["nq-300"], "channel": "app", "payment_method": "ewallet", "promo_code": "HEMAT10"}` | 201 `{"order": {...}}`; items by code or name |
| `POST /api/orders/<id>/items/<item_id>/refund` | 200 `{"refund": 64167, "order": {...}}`; again: 409 `error.code` = `already_refunded` |
| `GET /api/me`, `GET /api/catalog`, `GET /api/promos` | profile, catalog, active promos |

Business rules and error codes: [test-conventions.md](test-conventions.md).

## Items and promos

| Game | Items (price) |
|---|---|
| Nusantara Quest (partner Mitra A) | 60 Permata (Rp 15.000), 300 Permata (Rp 70.000), 1500 Permata (Rp 330.000) |
| Kart Kilat (Mitra B) | 100 Koin (Rp 10.000), 550 Koin (Rp 50.000) |
| Arena Mistik (Mitra C) | 50 Kristal (Rp 12.000), 500 Kristal (Rp 110.000) |

| Promo | Rule |
|---|---|
| `HEMAT10` | 10% cashback, max Rp 10.000, order of at least Rp 50.000 |
| `KILAT20` | 20% cashback, max Rp 5.000, at least Rp 10.000; **total quota 3 for everyone**: don't use it in tests that run on several browsers |
| `LAMA50` | ended yesterday |

Worked example: 300 Permata + 550 Koin with `HEMAT10` = Rp 120.000, cashback Rp 10.000 (capped).
Each item's share of the cashback is in proportion to its price, rounded half up: Rp 5.833 and Rp 4.167.
Refunding 300 Permata gives back Rp 70.000 − 5.833 = **Rp 64.167** and sends the SMS
`Refund Rp64.167 untuk 300 Permata berhasil diproses`.

## Shared app: keep tests independent

- One phone number per browser and scenario (see above).
- Outage switches change the store for everyone: use them only in API tests, and switch back at the end.
- Pulsa allows at most Rp 250.000 per order; the test API pays with e-wallet unless told otherwise.

## Example scenarios

```gherkin
Feature: Refund one item

  Scenario: Refund one item of a promo order
    Given I am signed in as "081200000000"
    And a paid order with items "300 Permata, 550 Koin" and promo "HEMAT10"
    When I refund "300 Permata"
    Then the refund amount should be "Rp64.167"
    And the latest SMS should be "Refund Rp64.167 untuk 300 Permata berhasil diproses"

  Scenario: Buy on the shop page
    Given I am signed in as "081200000000"
    When I open "/"
    And I select "300 Permata" from "Paket"
    And I select "E-wallet" from "Cara bayar"
    And I fill "Kode promo" with "HEMAT10"
    And I click "Beli"
    Then I should see "Cashback Rp 7.000 masuk ke saldo toko"

Feature: Transaction checks

  Scenario: Every partner, route and payment type works
    When I send POST "/api/test/synthetic/run" with {}
    Then the response status should be 200
    And the response field "failed" should be "0"
```

## Merging

A pull request to `main` merges only when both required checks are green:

- `ci`: the unit tests.
- `qa-console/gate2`: the QA Console's Go. It is pending while the console tests the pull request and waits for a decision, and red after a No-Go. Every new commit needs a new Go.
