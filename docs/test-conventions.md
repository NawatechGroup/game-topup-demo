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

| User | Role | Fixture | Notes |
|---|---|---|---|
| `andi` | employee | `employee_user`, `employee_client` | manager is `budi` |
| `eka` | employee | `other_employee_user`, `other_employee_client` | manager is `budi` |
| `budi` | manager | `manager_user`, `manager_client` | |
| `citra` | finance | `finance_user`, `finance_client` | |
| `dewi` | employee | `locked_user` | account is locked (inactive) |

| Category code | Limit per claim (IDR) |
|---|---|
| `meal` | 150,000 |
| `transport` | 500,000 |
| `accommodation` | 1,500,000 |
| `medical` | 2,000,000 |

Other fixtures: `seed` (loads the data), `categories` (dict by code), `clients` (logged-in clients by role name), `post_json(client, url, data)`.

## Shared steps

Write amounts as plain integers (`150000`, not `150.000`).

### Given

| Step | Effect |
|---|---|
| `the demo data is loaded` | categories and users exist |
| `I am logged in as the employee` / `other employee` / `manager` / `finance officer` | sets the acting client |
| `I am logged in as "<username>"` | real password login; fails with "Environment issue" if the account can't log in |
| `I am not logged in` | anonymous client |
| `the "<category>" category has a limit of <amount>` | changes the limit for this test |
| `the "<category>" category is inactive` | hides the category |
| `<username> has a submitted "<category>" claim of <amount>` | creates `claim` |
| `<username> has an approved "<category>" claim of <amount>` | creates `claim`, approved by the user's manager |

### When

| Step | Request |
|---|---|
| `I submit a "<category>" claim of <amount>` | `POST /api/claims`, dated yesterday |
| `I submit a "<category>" claim of <amount> dated <n> days ago` | same, with that date |
| `I submit a "<category>" claim of <amount> dated tomorrow` | same, future date |
| `I approve the claim` / `I approve the claim with note "<note>"` | `POST /api/claims/<id>/approve` |
| `I reject the claim with note "<note>"` / `I reject the claim without a note` | `POST /api/claims/<id>/reject` |
| `I pay the claim` | `POST /api/claims/<id>/pay` |
| `I open the claim` | `GET /api/claims/<id>` |
| `I list claims with scope "<mine/team/all>"` | `GET /api/claims?scope=...` |

### Then

| Step | Checks |
|---|---|
| `the response status is <code>` | HTTP status |
| `the error code is "<code>"` | `error.code` in the JSON body |
| `the claim status is "<status>"` | `claim.status` in the response |
| `the stored claim status is "<status>"` | status in the database |
| `the list has <n> claims` | number of claims returned |
| `<n> claims are saved` | rows in the database |

## API error codes

| Code | HTTP | When |
|---|---|---|
| `not_authenticated` | 401 | not logged in |
| `invalid_credentials` | 401 | wrong password or locked account |
| `invalid_json` | 400 | body is not a JSON object |
| `invalid_amount` | 400 | amount not a whole number above 0 |
| `unknown_category` | 400 | category missing or inactive |
| `invalid_date`, `future_date`, `expense_too_old` | 400 | date problems (limit 90 days) |
| `description_too_long`, `note_too_long` | 400 | over 200 characters |
| `note_required` | 400 | rejecting without a reason |
| `invalid_scope`, `invalid_status_filter` | 400 | bad list filters |
| `not_manager`, `not_finance` | 403 | wrong role |
| `not_found` | 404 | claim missing or not visible to you |
| `invalid_status` | 409 | wrong state for the action |

## Tags

Every agent scenario: `@TC-xx @P1|@P2|@P3 @<feature>`, for example `@TC-03 @P1 @claim-limit`.
Unknown tags don't produce warnings.
