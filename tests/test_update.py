# SPDX-License-Identifier: Unlicense
"""The casks' update, against fake releases."""

from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any

from tap import update

SHA_A = "a" * 64
SHA_B = "b" * 64


def made(tag: str, published: str, *, beta: bool, sha256: str | None = SHA_A, draft: bool = False) -> dict[str, Any]:
    """Return a release as GitHub's API lists it, with the dmg and one other file."""
    base = f"https://github.com/{update.APP}/releases/download/{tag}/"
    dmg: dict[str, Any] = {"name": update.ASSET, "browser_download_url": base + update.ASSET}
    if sha256:
        dmg["digest"] = f"sha256:{sha256}"
    other = {"name": "overpressure-app-windows-x86_64.setup.exe", "browser_download_url": base + "x.exe"}
    return {
        "tag_name": tag,
        "published_at": published,
        "prerelease": beta,
        "draft": draft,
        "assets": [other, dmg],
    }


def reader(releases: list[dict[str, Any]]) -> Any:  # noqa: ANN401  # the fake reader's type
    """Return a fake GitHub reader that lists @p releases."""

    def get(path: str) -> list[dict[str, Any]]:
        assert path == f"/repos/{update.APP}/releases?per_page=100"
        return releases

    return get


def tag(found: dict[str, Any] | None) -> str:
    """Return @p found's tag, failing when there is none."""
    assert found is not None
    return found["tag_name"]


def no_download(url: str) -> str:
    """Fail: these tests' releases all carry GitHub's digest."""
    raise AssertionError(url)


class NewestTests(unittest.TestCase):
    def test_stable_never_takes_a_beta(self):
        releases = [made("2026.12.0b1", "2026-12-03", beta=True)]
        self.assertIsNone(update.newest(releases, beta=False))
        self.assertEqual(tag(update.newest(releases, beta=True)), "2026.12.0b1")

    def test_beta_takes_a_newer_stable(self):
        releases = [made("2026.12.0b1", "2026-12-03", beta=True), made("2026.12.0", "2026-12-10", beta=False)]
        self.assertEqual(tag(update.newest(releases, beta=True)), "2026.12.0")
        self.assertEqual(tag(update.newest(releases, beta=False)), "2026.12.0")

    def test_drafts_and_releases_without_a_dmg_never(self):
        bare = made("2026.12.0b2", "2026-12-05", beta=True)
        bare["assets"] = bare["assets"][:1]
        releases = [made("2026.12.0b3", "2026-12-06", beta=True, draft=True), bare, made("2026.12.0b1", "x", beta=True)]
        self.assertEqual(tag(update.newest(releases, beta=True)), "2026.12.0b1")


class ReleaseTests(unittest.TestCase):
    def test_takes_githubs_digest(self):
        found = update.release(made("2026.12.0b1", "2026-12-03", beta=True), no_download)
        self.assertEqual(found, update.Release("2026.12.0b1", SHA_A))

    def test_hashes_the_dmg_without_a_digest(self):
        asked = []
        found = update.release(made("2026.12.0b1", "x", beta=True, sha256=None), lambda u: asked.append(u) or SHA_B)
        self.assertEqual(found.sha256, SHA_B)
        self.assertEqual(asked, [f"https://github.com/{update.APP}/releases/download/2026.12.0b1/{update.ASSET}"])

    def test_refuses_a_bad_digest(self):
        with self.assertRaises(ValueError):
            update.release(made("2026.12.0b1", "x", beta=True, sha256="0" * 63), no_download)

    def test_downloads_only_overpressures_release_files(self):
        with self.assertRaises(ValueError):
            update.download_sha256("https://example.com/overpressure-app-darwin-aarch64.dmg")


class CaskTests(unittest.TestCase):
    def test_beta_cask(self):
        text = update.cask("overpressure@beta", update.Release("2026.12.0b1", SHA_A))
        self.assertIn('cask "overpressure@beta" do\n', text)
        self.assertIn('  version "2026.12.0b1"\n', text)
        self.assertIn(f'  sha256 "{SHA_A}"\n', text)
        self.assertIn('conflicts_with cask: "overpressure"\n', text)
        self.assertIn("/releases/download/#{version}/overpressure-app-darwin-aarch64.dmg", text)
        self.assertIn("auto_updates true", text)

    def test_stable_cask_conflicts_with_the_beta(self):
        text = update.cask("overpressure", update.Release("2026.12.0", SHA_A))
        self.assertIn('conflicts_with cask: "overpressure@beta"\n', text)

    def test_zap_keeps_the_backups(self):
        text = update.cask("overpressure", update.Release("2026.12.0", SHA_A))
        zap = text[text.index("zap trash:") : text.index("caveats")]
        self.assertNotIn('Application Support/overpressure"', zap)

    def test_read_gives_back_what_cask_wrote(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "overpressure@beta.rb"
            path.write_text(update.cask("overpressure@beta", update.Release("2026.12.0b1", SHA_B)), encoding="utf-8")
            self.assertEqual(update.read(path), update.Release("2026.12.0b1", SHA_B))


class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.casks = Path(self.folder.name)

    def tearDown(self):
        self.folder.cleanup()

    def run_update(self, releases: list[dict[str, Any]]) -> list[str]:
        return update.update(reader(releases), self.casks, no_download)

    def test_only_a_beta_writes_only_the_beta_cask(self):
        changes = self.run_update([made("2026.12.0b1", "2026-12-03", beta=True)])
        self.assertEqual(changes, ["overpressure@beta: 2026.12.0b1, new"])
        self.assertEqual([p.name for p in self.casks.iterdir()], ["overpressure@beta.rb"])

    def test_nothing_changes_twice(self):
        releases = [made("2026.12.0b1", "2026-12-03", beta=True)]
        self.run_update(releases)
        self.assertEqual(self.run_update(releases), [])

    def test_a_new_beta_moves_the_beta_cask(self):
        self.run_update([made("2026.12.0b1", "2026-12-03", beta=True)])
        changes = self.run_update(
            [made("2026.12.0b1", "2026-12-03", beta=True), made("2026.12.0b2", "2026-12-05", beta=True, sha256=SHA_B)]
        )
        self.assertEqual(changes, ["overpressure@beta: 2026.12.0b1 to 2026.12.0b2"])
        self.assertEqual(update.read(self.casks / "overpressure@beta.rb"), update.Release("2026.12.0b2", SHA_B))

    def test_the_first_stable_release_writes_both(self):
        self.run_update([made("2026.12.0b1", "2026-12-03", beta=True)])
        changes = self.run_update(
            [made("2026.12.0b1", "2026-12-03", beta=True), made("2026.12.0", "2026-12-10", beta=False, sha256=SHA_B)]
        )
        self.assertEqual(changes, ["overpressure: 2026.12.0, new", "overpressure@beta: 2026.12.0b1 to 2026.12.0"])

    def test_a_replaced_dmg_is_named(self):
        self.run_update([made("2026.12.0b1", "2026-12-03", beta=True)])
        changes = self.run_update([made("2026.12.0b1", "2026-12-03", beta=True, sha256=SHA_B)])
        self.assertEqual(changes, ["overpressure@beta: 2026.12.0b1, a new dmg"])

    def test_message(self):
        self.assertEqual(
            update.message(["overpressure@beta: a to b"]),
            "feat: overpressure@beta: a to b\n\n- overpressure@beta: a to b\n",
        )
        self.assertTrue(update.message(["x", "y"]).startswith("feat: the casks at overpressure's newest releases\n"))

    def test_main_writes_the_message_only_on_a_change(self):
        note = self.casks / "message.txt"
        releases = [made("2026.12.0b1", "2026-12-03", beta=True)]
        argv = ["--casks", str(self.casks / "Casks"), "--message", str(note)]
        with redirect_stdout(io.StringIO()):
            self.assertEqual(update.main(argv, get=reader(releases)), 0)
            self.assertTrue(note.read_text(encoding="utf-8").startswith("feat: overpressure@beta: 2026.12.0b1, new"))
            note.unlink()
            self.assertEqual(update.main(argv, get=reader(releases)), 0)
        self.assertFalse(note.exists())


class CommittedCaskTests(unittest.TestCase):
    """The casks in Casks/ are exactly what tap/update.py writes for the release each names."""

    def test_no_hand_edits(self):
        for path in sorted(update.CASKS.glob("*.rb")):
            with self.subTest(path.name):
                found = update.read(path)
                assert found is not None
                self.assertEqual(path.read_text(encoding="utf-8"), update.cask(path.stem, found))

    def test_only_known_casks(self):
        known = {f"{name}.rb" for name, _ in update.CHANNELS}
        self.assertLessEqual({p.name for p in update.CASKS.glob("*")}, known)


if __name__ == "__main__":
    unittest.main()
