# SPDX-License-Identifier: Unlicense
"""Write the casks from overpressure's newest releases.

    uv run python -m tap

Two casks install the app's dmg for Apple silicon: `overpressure` the newest stable release, `overpressure@beta` the
newest release of all, a beta or a stable one. While there is no stable release there is no `overpressure` cask: the
stable channel never falls back to a beta. Each cask names its release's dmg by the SHA-256 GitHub records for it.

The releases come from GitHub's API (GH_TOKEN or GITHUB_TOKEN raise its rate limit). The update workflow runs this
every hour and opens a pull request when a cask changed; --message writes that pull request's commit message.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Callable

ROOT = Path(__file__).resolve().parent.parent
CASKS = ROOT / "Casks"
API = "https://api.github.com"
APP = "overpressure/overpressure"
#: The release's dmg for Apple silicon, the only Mac the app is built for.
ASSET = "overpressure-app-darwin-aarch64.dmg"
FAILED = 1
#: What each cask follows: its name, and whether a beta counts.
CHANNELS = (("overpressure", False), ("overpressure@beta", True))

TEMPLATE = """\
# SPDX-License-Identifier: Unlicense
# Written by python -m tap from overpressure's newest {what}.
# Change tap/update.py, not this file.
cask "{name}" do
  version "{version}"
  sha256 "{sha256}"

  url "https://github.com/{app}/releases/download/#{{version}}/{asset}"
  name "overpressure"
  desc "Installer for SteamOS on standalone VR headsets"
  homepage "https://overpressure.org/"

  auto_updates true
  conflicts_with cask: "{other}"
  depends_on arch: :arm64
  depends_on :macos

  app "overpressure.app"

  zap trash: [
    "~/Library/Application Support/org.overpressure.overpressure",
    "~/Library/Caches/org.overpressure.overpressure",
    "~/Library/Preferences/org.overpressure.overpressure.plist",
    "~/Library/Saved Application State/org.overpressure.overpressure.savedState",
    "~/Library/WebKit/org.overpressure.overpressure",
  ]

  caveats <<~EOS
    overpressure is not notarized, so macOS asks once at its first start:
    System Settings, Privacy & Security, Open Anyway.

    The app updates itself. Its data, with the headset's backups, stays in
    ~/Library/Application Support/overpressure, also after --zap: the backups
    are the headset's way back to stock.
  EOS
end
"""


@dataclass(frozen=True)
class Release:
    """A release as a cask names it: its tag and its dmg's SHA-256."""

    tag: str
    sha256: str


def github(token: str | None) -> Callable[[str], Any]:
    """Return a reader of GitHub's API, signed in with @p token when there is one."""

    def get(path: str) -> Any:  # noqa: ANN401  # JSON
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "overpressure-homebrew-tap",
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        request = urllib.request.Request(API + path, headers=headers)  # noqa: S310  # always https://api.github.com
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310  # the same
            return json.load(response)

    return get


def download_sha256(url: str) -> str:
    """Return the SHA-256 of the file at @p url, for an asset GitHub recorded none for."""
    if not url.startswith(f"https://github.com/{APP}/releases/download/"):
        message = f"not one of {APP}'s release files: {url}"
        raise ValueError(message)
    digest = hashlib.sha256()
    with urllib.request.urlopen(url, timeout=300) as response:  # noqa: S310  # checked above
        while chunk := response.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def newest(releases: list[dict[str, Any]], *, beta: bool) -> dict[str, Any] | None:
    """Return the newest published release with a dmg; a beta only when @p beta; drafts never."""
    pool = [
        r
        for r in releases
        if not r.get("draft") and (beta or not r.get("prerelease")) and any(a["name"] == ASSET for a in r["assets"])
    ]
    return max(pool, key=lambda r: r["published_at"]) if pool else None


def release(found: dict[str, Any], hasher: Callable[[str], str] = download_sha256) -> Release:
    """Return what a cask names of @p found: GitHub's digest of its dmg, or the dmg hashed when it has none."""
    asset = next(a for a in found["assets"] if a["name"] == ASSET)
    digest = asset.get("digest") or ""
    sha256 = digest.removeprefix("sha256:") if digest.startswith("sha256:") else hasher(asset["browser_download_url"])
    if not re.fullmatch(r"[0-9a-f]{64}", sha256):
        message = f"{found['tag_name']}: no SHA-256 for {ASSET}: {digest!r}"
        raise ValueError(message)
    return Release(found["tag_name"], sha256)


def cask(name: str, found: Release) -> str:
    """Return the cask @p name for the release @p found."""
    other = next(n for n, _ in CHANNELS if n != name)
    what = "release, a beta or a stable one" if name.endswith("@beta") else "stable release"
    return TEMPLATE.format(
        name=name, what=what, version=found.tag, sha256=found.sha256, app=APP, asset=ASSET, other=other
    )


def read(path: Path) -> Release | None:
    """Return the release the cask at @p path names, or None when there is no such cask."""
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8")
    version = re.search(r'^  version "([^"]+)"$', text, re.MULTILINE)
    sha256 = re.search(r'^  sha256 "([0-9a-f]{64})"$', text, re.MULTILINE)
    if not version or not sha256:
        message = f"{path.name}: no version or sha256 line"
        raise ValueError(message)
    return Release(version[1], sha256[1])


def update(get: Callable[[str], Any], casks: Path = CASKS, hasher: Callable[[str], str] = download_sha256) -> list[str]:
    """Write each cask whose newest release changed into @p casks; return one line per change."""
    releases = get(f"/repos/{APP}/releases?per_page=100")
    changes = []
    casks.mkdir(parents=True, exist_ok=True)
    for name, beta in CHANNELS:
        found = newest(releases, beta=beta)
        if found is None:
            continue
        now = release(found, hasher)
        path = casks / f"{name}.rb"
        text = cask(name, now)
        if path.exists() and path.read_text(encoding="utf-8") == text:
            continue
        before = read(path)
        path.write_text(text, encoding="utf-8", newline="\n")
        if before is None:
            changes.append(f"{name}: {now.tag}, new")
        elif before.tag == now.tag and before.sha256 == now.sha256:
            changes.append(f"{name}: {now.tag}, rewritten")
        elif before.tag == now.tag:
            changes.append(f"{name}: {now.tag}, a new dmg")
        else:
            changes.append(f"{name}: {before.tag} to {now.tag}")
    return changes


def message(changes: list[str]) -> str:
    """Return the commit message for @p changes, a conventional commit with one line per cask."""
    title = f"feat: {changes[0]}" if len(changes) == 1 else "feat: the casks at overpressure's newest releases"
    return title + "\n\n" + "\n".join(f"- {line}" for line in changes) + "\n"


def main(argv: list[str] | None = None, *, get: Callable[[str], Any] | None = None) -> int:
    """Write the casks; @p get is the tests' way in."""
    parser = argparse.ArgumentParser(prog="python -m tap", description=__doc__.split("\n\n")[0])
    parser.add_argument("--casks", type=Path, default=CASKS, metavar="DIR", help="where (default: Casks)")
    parser.add_argument("--message", type=Path, metavar="FILE", help="write the commit message here, if any change")
    args = parser.parse_args(argv)
    try:
        token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
        changes = update(get or github(token), args.casks)
    except (OSError, urllib.error.URLError, json.JSONDecodeError, KeyError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return FAILED
    for line in changes or ["The casks are current."]:
        print(line)
    if changes and args.message:
        args.message.write_text(message(changes), encoding="utf-8", newline="\n")
    return 0
