# Tests written by the QA agent

This folder holds the tests the QA Engineering Agent writes for a pull request.
They run only in the `qa-agent` workflow, never in `ci`.

For PR number `<n>` the agent adds, on branch `qa/pr-<n>`:

| File | Content |
|---|---|
| `features/pr_<n>.feature` | the approved test cases in Gherkin |
| `test_pr_<n>.py` | `scenarios("features/pr_<n>.feature")` plus any new step definitions |

Rules:

- Reuse the shared steps in `tests/bdd_steps.py` (list in `docs/test-conventions.md`).
  Add new steps in `test_pr_<n>.py`, not in the shared file.
- Tag every scenario `@TC-xx @P1|@P2|@P3 @<feature>`, for example `@TC-03 @P1 @claim-limit`.
- Use the dummy users and fixtures from `tests/conftest.py`. Don't change application code.

Run locally:

```bash
pytest tests/qa_agent --junitxml=reports/qa-junit.xml
```
