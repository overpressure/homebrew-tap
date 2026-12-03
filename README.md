# overpressure's Homebrew tap

**TL;DR.** The [overpressure](https://overpressure.org) app for Apple silicon Macs, from Homebrew:

```sh
brew install --cask overpressure/tap/overpressure@beta
```

| Cask | Follows |
| --- | --- |
| `overpressure` | the newest stable release; there is none yet |
| `overpressure@beta` | the newest release, a beta or a stable one |

The two conflict: one at a time. Installing by the full name trusts only that cask
([Homebrew's tap trust](https://docs.brew.sh/Tap-Trust)).

## Using it

- **The first start.** The app is not notarized, so macOS asks once, as it does for the dmg: System Settings,
  Privacy & Security, *Open Anyway*.
- **Updates.** The app updates itself, so the casks say `auto_updates`: `brew upgrade` leaves it to the app
  (`brew upgrade --greedy` moves it too).
- **Removing it.** `brew uninstall --cask overpressure@beta` removes the app; `--zap` also its caches and settings.
  The app's data, with the headset's backups, stays in `~/Library/Application Support/overpressure` either way: the
  backups are the headset's way back to stock. Delete that folder yourself once you no longer need them.
- **Intel Macs** have no build yet ([overpressure#110](https://github.com/overpressure/overpressure/issues/110)).

## How it works

- **The casks** in [Casks/](Casks/) are written by [tap/update.py](tap/update.py) from overpressure's releases on
  GitHub: the release's tag as the version and the SHA-256 GitHub records for its dmg. While there is no stable
  release there is no `overpressure` cask; the stable channel never falls back to a beta. A change to the casks'
  text goes into the template in `tap/update.py`; the tests fail on a hand-edited cask.
- **Updates.** [The update workflow](.github/workflows/update.yml) runs every hour. When a cask changed it opens a
  pull request from `update/casks`, starts its checks and merges it once they pass. `Casks/` has no code owner
  ([CODEOWNERS](.github/CODEOWNERS)), so that merge needs no review; everything else does.
- **Checks.** [CI](.github/workflows/ci.yml) runs the tests, ruff and ty, and Homebrew's own `brew style` and
  `brew audit --strict` in Homebrew's container image.

## Working on it

With [uv](https://docs.astral.sh/uv/), from the repository root:

```sh
uv run python -m tap                 # the casks from GitHub's releases (GH_TOKEN raises its rate limit)
uv run python -m unittest            # the tests, against fake releases
uv run ruff format --check . && uv run ruff check . && uv run ty check
```

Changes land by pull request, as in every overpressure repository
([GOVERNANCE.md](https://github.com/overpressure/.github/blob/main/GOVERNANCE.md)).

## License

The tap is in the public domain ([the Unlicense](LICENSE)).
