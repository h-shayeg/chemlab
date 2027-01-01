# Contributing

Bug reports, ideas and pull requests are welcome, in Persian or English.

- For anything larger than a small fix, open an issue first so the approach can be agreed.
- Set the project up as described in the [README](README.md), and work on a branch.
- Run `make check` before you open the pull request. GitHub runs the same checks.
- Add a test for a bug fix or new behaviour.
- After changing the API, run `make gen-api` and commit the result.
- A change to a database model needs an Alembic migration with a working downgrade. Never edit a migration that is already on `main`.
- Every query on lab data must be limited to the current workspace.
- Never put real lab data, tokens or passwords in code, tests, issues or screenshots.

Security problems go through [SECURITY.md](SECURITY.md), not a public issue.
