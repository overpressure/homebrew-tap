# SPDX-License-Identifier: Unlicense
# Written by python -m tap from overpressure's newest release, a beta or a stable one.
# Change tap/update.py, not this file.
cask "overpressure@beta" do
  version "2026.12.0b4"
  sha256 "52856ab8cec948e73f4da77a414c244ba52bc233fa99dc9b71b38487167e2dae"

  url "https://github.com/overpressure/overpressure/releases/download/#{version}/overpressure-app-darwin-aarch64.dmg"
  name "overpressure"
  desc "Installer for SteamOS on standalone VR headsets"
  homepage "https://overpressure.org/"

  auto_updates true
  conflicts_with cask: "overpressure"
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
