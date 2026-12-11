# Test conventions

For people and for the QA Engineering Agent. Dummy data only.

## Where tests live

| Folder | Who writes it | Runs in |
|---|---|---|
| `tests/test_*.py` | developers | `ci` (every PR) |
| `tests/features/*.feature` | developers (Gherkin) | `ci` |
| `tests/qa_agent/` | the QA agent, on branch `qa/pr-<n>` | `qa-agent` workflow only |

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
| `When I open the catalog` | `GET /api/catalog` |
| `When I open my profile` | `GET /api/me` |
| `When I buy "<product>" via "<channel>" with "<method>"` | `POST /api/orders` |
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

Write amounts as plain integers (`70000`, not `70.000`).

## Business rules

| Rule | Error code |
|---|---|
| Only players buy | `not_player` (403) |
| Product must exist and be active | `unknown_product` |
| Route must be `app`, `web`, `ussd` or `outlet` | `invalid_channel` |
| Payment type must exist and be active | `unknown_payment_method` |
| Route must sell that payment type (USSD: pulsa only; outlet: pulsa, e-wallet) | `payment_not_available_on_channel` |
| Pulsa: at most Rp 250.000 per transaction | `payment_limit_exceeded` |
| Store balance must cover the price (an exact balance is enough) | `insufficient_balance` |
| Payment type down: order saved as `failed`, reason `payment_timeout`, no money taken | (HTTP 201) |
| Partner down: order saved as `failed`, reason `partner_timeout`, no money taken | (HTTP 201) |
| Players see only their own orders; ops and finance see all | `not_found` (404), `not_staff` (403) |

Other codes: `not_authenticated` (401), `invalid_credentials` (401), `invalid_json`, `invalid_scope`, `invalid_status_filter`.

## Tags

Every agent scenario: `@TC-xx @P1|@P2|@P3 @<feature>`, for example `@TC-03 @P1 @promo-limit`.
Unknown tags don't produce warnings.
