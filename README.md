# HR Reimbursement Demo

A small Django app for submitting and approving employee expense claims.
It exists only to demo an AI QA agent: the agent reads each pull request,
writes test cases, and runs them in CI.

**Dummy data only.** No real people, money or company data belong in this repo.

## Branching (trunk-based)

- `main` is the only long-lived branch. Nobody pushes to it directly.
- Every change goes through a short-lived branch and a pull request,
  merged with **squash merge**. The branch is deleted after merging.

| Branch | Use |
|---|---|
| `feat/<short-name>` | a new feature, e.g. `feat/claim-limits` |
| `fix/<short-name>` | a bug fix |
| `qa/<pr-number>` | test code written by the QA agent for that PR |
| `chore/<short-name>` | tooling, CI, docs |

## Commit and PR titles

Start with a type: `feat:`, `fix:`, `test:`, `chore:` or `docs:`.
Example: `feat: reject claims above the category limit`.
The PR description says what changed, why, and how it was tested
(see the PR template). The QA agent reads these, so write them clearly.

## Releases

Tag `main` with a version (`v0.1.0`, `v0.2.0`, ...) and add release notes
on GitHub Releases and in `CHANGELOG.md`.

## How to run

Coming in the next step (Django project setup).
