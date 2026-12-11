# Test conventions

For people and for the QA Engineering Agent. Dummy data only.

## Where tests live

| Folder | Who writes it | Runs in |
|---|---|---|
| `tests/test_*.py` | developers | `ci` (every PR) |
| `tests/features/*.feature` | developers (Gherkin) | `ci` |
| `tests/qa_agent/` | a QA agent that pushes test code to branch `qa/pr-<n>` (older setup) | `qa-agent` workflow only |

QA tools that test the **running app** in browsers and through the API (built from the `Dockerfile`)
follow [qa-runs.md](qa-runs.md): sign-in with phone + OTP, pages, labels, the test-setup API and example scenarios.

Shared fixtures are in `tests/conftest.py`. Shared Gherkin steps are in `tests/bdd_steps.py`.
Every Gherkin scenario gets a test database automatically (root `conftest.py`).

## Test data

| User | Role | Fixtures | Notes |
|---|---|---|---|
| `andi` | player | `player_user`, `player_client` | balance Rp 50.000 |
| `eka` | player | `other_player_user`, `other_player_client` | balance Rp 0 |
| `budi` | ops | `ops_user`, `ops_client` | |
| `citra` | finance | `finance_user`, `finance_client` | |
| `dewi` | player | `locked_user` | account is locked (inactive) |
| `probe` | player | `probe_user` | synthetic-check account |

Other fixtures: `seed`, `products`, `games`, `partners`, `payment_methods` (dicts by code),
`clients` (logged-in clients by role name), `post_json(client, url, data)`.

## Shared steps

| Step | Effect |
|---|---|
| `Given the demo data is loaded` | catalog and users exist |
| `Given I am logged in as the player` / `other player` / `ops agent` / `finance officer` | sets the acting client |
| `Given I am logged in as "<username>"` | real password login; fails with "Environment issue" if the account can't log in |
| `Given I am not logged in` | anonymous client |
| `Given the "<method>" payment type is down` | payments with that type time out |
| `Given partner "<partner>" is down` | deliveries from that partner time out |
| `Given <username> has a store balance of <amount>` | sets the balance |
| `Given <username> has bought "<product>" via "<channel>" with "<method>"` | creates `order` |
| `Given <username> has bought "<product>" via "<channel>" with "<method>" using promo "<code>"` | creates `order` with a promo |
| `Given promo "<code>" allows <n> claims per player` | sets the per-player limit |
| `Given promo "<code>" has a quota of <n>` | sets the total quota |
| `Given partner "<partner>" is back up` (also `When`) | ends the partner outage |
| `Given the synthetic check runs` (also `When`, and `When the synthetic check runs again`) | runs one check in-process; sets `synthetic_run` |
| `When I open the catalog` | `GET /api/catalog` |
| `When I open my profile` | `GET /api/me` |
| `When I buy "<product>" via "<channel>" with "<method>"` | `POST /api/orders` (one item) |
| `When I buy "<product>" via "<channel>" with "<method>" using promo "<code>"` | `POST /api/orders` with `promo_code` |
| `When I list the active promos` | `GET /api/promos` |
| `When I refund the order with reason "<reason>"` / `When I refund the order without a reason` | `POST /api/orders/<id>/refund` |
| `When I open today's settlement` | `GET /api/finance/settlement` |
| `When I open the order` | `GET /api/orders/<id>` |
| `When I list orders with scope "<mine/all>"` | `GET /api/orders?scope=...` |
| `Then the response status is <code>` | HTTP status |
| `Then the error code is "<code>"` | `error.code` in the JSON body |
| `Then route "<channel>" accepts only "<a, b>"` | payment types sold on a route |
| `Then the order status is "<status>"` | `delivered`, `failed` or `refunded` |
| `Then the failure reason is "<reason>"` | `payment_timeout` or `partner_timeout` |
| `Then a voucher code is given` | the order has a voucher code |
| `Then <username> has a store balance of <amount>` | balance in the database |
| `Then the list has <n> orders` | orders returned |
| `Then <n> orders are saved` | rows in the database |
| `Then the cashback is <amount>` | `order.cashback` in the response |
| `Then promo "<code>" has <n> claims` | claims in the database |
| `Then the refund amount is <amount>` | `order.refund_amount` |
| `Then the settlement net for "<method>" is <amount>` | one row of the settlement report |
| `Then the synthetic check finds <n> failures` | failed combinations in the run |
| `Then the synthetic result for "<partner>" via "<channel>" with "<method>" is "<ok/failed/na>"` | one cell of the matrix |
| `Then a synthetic check alert is open` / `Then no synthetic check alert is open` | alert state |

Write amounts as plain integers (`70000`, not `70.000`).

## Business rules

| Rule | Error code |
|---|---|
| Only players buy | `not_player` (403) |
| An order has 1 to 10 items, given by product code or exact name | `no_items`, `too_many_items`, `invalid_items`, `ambiguous_product` |
| Product must exist and be active | `unknown_product` |
| Route must be `app`, `web`, `ussd` or `outlet` | `invalid_channel` |
| Payment type must exist and be active | `unknown_payment_method` |
| Route must sell that payment type (USSD: pulsa only; outlet: pulsa, e-wallet) | `payment_not_available_on_channel` |
| Pulsa: at most Rp 250.000 per transaction (the order total) | `payment_limit_exceeded` |
| Store balance must cover the order total (an exact balance is enough) | `insufficient_balance` |
| Payment type down: order saved as `failed`, reason `payment_timeout`, no money taken | (HTTP 201) |
| Any item's partner down: the whole order is saved as `failed`, reason `partner_timeout`, no money taken | (HTTP 201) |
| Each delivered item gets its own voucher code | |
| Players see only their own orders; ops and finance see all | `not_found` (404), `not_staff` (403) |
| Promo code must exist and be active (not case sensitive) | `unknown_promo` |
| Today must be between the promo's start and end dates (both included) | `promo_not_started`, `promo_expired` |
| The order total must be at least the promo's minimum purchase (exact minimum is enough) | `promo_min_purchase` |
| Total claims must stay within the promo quota | `promo_quota_exhausted` |
| A player can claim a promo at most `max_claims_per_player` times | `promo_limit_reached` |
| Cashback = order total × percent, capped at the promo's maximum; credited to the store balance | |
| Each item's share of the cashback = cashback × item price / order total, rounded half up to whole rupiah | |
| A failed top-up uses no promo and gives no cashback | |
| A player refunds one item of their own delivered order; other people's orders are `not_found` | `not_found` (404) |
| An item is refunded once | `already_refunded` (409), page message "Item sudah direfund" |
| Item refund = item price − its cashback share, back to the store balance; the player gets an SMS "Refund Rp<amount> untuk <item> berhasil diproses" | |
| The order becomes `refunded` when every item is refunded | |
| Ops refunds a whole order (every item not refunded yet), with a reason | `not_ops` (403) |
| Only delivered orders can be refunded | `invalid_status` (409) |
| An ops refund needs a reason, at most 200 characters | `reason_required`, `reason_too_long` |
| Only finance sees the settlement; date is `YYYY-MM-DD`, default today (WIB) | `not_finance` (403), `invalid_date` |
| Settlement per payment type: gross = delivered + refunded order totals; refunds include items refunded from still-delivered orders; net = gross − cashback − refunds; synthetic orders left out | |
| Player login: phone `08` + 8–11 digits; code valid 5 minutes, once; 5 tries per number per minute (30 in demo mode) | `invalid_phone`, `wrong_otp`, `too_many_attempts` (429) |
| Staff, probe and locked accounts can't use the phone login | `staff_account`, `account_locked` (403) |
| Synthetic check: the probe buys the cheapest active product of each partner on every route × payment type; unsold pairs are `na` | |
| Each partner has 11 sold route × payment pairs, so 33 checks per run | |
| A failing run opens one alert; later failing runs update it (`times_seen`); a passing run closes it | |
| Only ops sees monitoring, runs the check, flips outage switches and acknowledges alerts | `not_ops` (403) |
| Outage switch body: `kind` is `partner` or `payment_method`, `down` is `true`/`false` | `invalid_kind`, `invalid_down`, `not_found` (404) |

## Demo promos

| Code | Cashback | Min. purchase | Quota | Per player | Valid |
|---|---|---|---|---|---|
| `HEMAT10` | 10%, max Rp 10.000 | Rp 50.000 | 1.000 | 1 | now |
| `KILAT20` | 20%, max Rp 5.000 | Rp 10.000 | 3 | 1 | now |
| `LAMA50` | 50%, max Rp 20.000 | – | 100 | 1 | ended yesterday |

Other codes: `not_authenticated` (401), `invalid_credentials` (401), `invalid_json`, `invalid_scope`, `invalid_status_filter`.

## Tags

Every agent scenario: `@TC-xx @P1|@P2|@P3 @<feature>`, for example `@TC-03 @P1 @promo-limit`.
Unknown tags don't produce warnings.
