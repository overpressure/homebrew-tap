# AGENTS.md

**overpressure/homebrew-tap** is the Homebrew tap of [overpressure](https://github.com/overpressure/overpressure)'s
app for Apple silicon Macs: the casks `overpressure` (the newest stable release, none yet) and `overpressure@beta`
(the newest release, beta or stable), written from overpressure's releases by `tap/update.py` and kept current by an
hourly workflow. How it works: [README.md](README.md).

The project's rules for issues, documents, code and changes:
[conventions](https://github.com/overpressure/overpressure/blob/main/docs/develop/conventions.md).

## Setup and commands

Python 3.12 or newer through [uv](https://docs.astral.sh/uv/), from the repository root
([working on it](README.md#working-on-it)):

```sh
uv run python -m tap                 # the casks from GitHub's releases (GH_TOKEN raises its rate limit)
uv run python -m unittest            # the tests, against fake releases
uv run ruff format --check . && uv run ruff check . && uv run ty check
python OVERPRESSURE/scripts/check-docs.py --repo .              # links, AGENTS.md; OVERPRESSURE: a checkout of it
python OVERPRESSURE/scripts/check-private.py --repo . --history # nothing private in any commit
```

CI also runs Homebrew's `brew style` and `brew audit --strict` on the casks, in Homebrew's container image.

## Layout

- `tap/update.py`: the casks' template and how they are written from the releases. `tests/`: unittest.
- `Casks/`: the casks, written by `python -m tap`, never by hand.
- `.github/workflows/`: `ci.yml` (the checks; also posts the commit status `ci` for a run started by hand or by the
  update workflow), `update.yml` (hourly: a pull request from `update/casks` when a cask changed, merged once its
  checks pass).

## Hard rules

- **Never edit a cask by hand:** a change to the casks' text goes into the template in `tap/update.py`; the tests
  fail on a hand-edited cask.
- **The stable channel never falls back to a beta:** no `overpressure` cask until there is a stable release.
- **`Casks/` has no code owner** so the update workflow's pull requests merge without review; keep it that way, and
  keep everything else owned ([CODEOWNERS](.github/CODEOWNERS)).

## Testing policy

Tests are a maintenance liability unless they provide meaningful regression protection.

- Write the minimum number of tests necessary to verify meaningful behavior.
- Test behavior and contracts, not implementation details.
- Do not test static text, labels, constants, styling, or hardcoded configuration unless explicitly required by a
  specification.
- Do not write tests asserting the absence of intentionally removed features, files, functions, or fields unless
  their absence is an active security or compatibility requirement.
- Remove obsolete tests when their corresponding functionality is intentionally removed.
- Do not test private helpers, trivial getters, or framework functionality without a concrete reason.
- Do not duplicate coverage already provided by existing tests.
- Do not reproduce production logic inside test assertions.
- Do not add tests solely to increase coverage metrics.
- Prefer extending or consolidating existing tests over creating new ones.
- Never remove or weaken tests merely to make a failing build pass.

Before adding a test, answer:

1. What concrete regression would this test detect?
2. Would this regression matter to a user or system consumer?
3. Is this behavior already covered?
4. Would the test survive a behavior-preserving refactor?

If a test cannot be justified, do not write it. Adding zero tests is an acceptable outcome. Before completing a task,
review all new and modified tests and remove unnecessary, redundant, brittle, or obsolete assertions.

## Changes

A branch and a pull request against `main`, titled as a conventional commit; merged by rebase or squash once `ci`
(tests, lint, brew style and audit, links, private data) passes and the code owners approved
([conventions](https://github.com/overpressure/overpressure/blob/main/docs/develop/conventions.md#changes)).
