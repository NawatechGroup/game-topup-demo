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
| `When I open the catalog` | `GET /api/catalog` |
| `When I open my profile` | `GET /api/me` |
| `Then the response status is <code>` | HTTP status |
| `Then the error code is "<code>"` | `error.code` in the JSON body |
| `Then route "<channel>" accepts only "<a, b>"` | payment types sold on a route |

## Tags

Every agent scenario: `@TC-xx @P1|@P2|@P3 @<feature>`, for example `@TC-03 @P1 @promo-limit`.
Unknown tags don't produce warnings.
