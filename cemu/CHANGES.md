# What's different about `Cemu (Portal App).exe`

Cemu is included here so you don't have to download it. It's the normal **Cemu 2.6** (`Cemu.exe`) with 7 bytes changed. Nothing else is different.
Cemu is made by the Cemu team and is under the Mozilla Public License 2.0 (see `LICENSE-Cemu.txt`).
Cemu's source code is here: https://github.com/cemu-project/Cemu

| File offset | Original | Changed | What it does |
|---|---|---|---|
| `0x36F709` | `00` | `80` | Texture check: look at more of a texture before deciding it hasn't changed (0x100 -> 0x1280) |
| `0x36F70A` | `01` | `12` | (same number as above) |
| `0x36F75B` | `25` | `50` | Texture check: sample 592 spots instead of 37 |
| `0x36F75C` | `00` | `02` | (same number as above) |
| `0x36F762` | `05` | `09` | Texture check: smaller step between spots |
| `0x483BF9` | `50` | `00` | Don't grab a real Skylanders portal (USB ID 0150 -> 0000), so EveryLander can use it |
| `0x483BFA` | `01` | `00` | (same number as above) |

Why:

- **Texture check.** Cemu skips re-reading a texture if a quick check says it hasn't changed. In Skylanders
  the upgrade cards change only slightly, so Cemu kept showing the old card. Checking more of the texture fixes it.
- **Real portal.** Normally Cemu takes over a real portal and turns its pretend portal off. EveryLander needs
  the pretend portal on and talks to the real portal itself.

SHA-256 of the files:

- original `Cemu.exe` (2.6): `d35da74021799ebffa762b6c29ba0de5d9c1914c9539610b994bfd6499cf3c0d`
- `Cemu (Portal App).exe`: `5b4ec63c99bfd00513821dfb2324fc9cbdcab5de05c9b7282209ea722487fbbd`

## What else is in this folder

- `resources` and `gameProfiles` are straight from the official Cemu 2.6 download, nothing changed.
- `portable/settings.xml` just turns on the Skylander portal and the two graphic packs below.
  Everything else in Cemu is left on its defaults.
- `portable/graphicPacks/SkylandersGiants_ProControllerFix` stops Skylanders Giants crashing when a
  Wii U Pro Controller is connected.
- `portable/graphicPacks/downloadedGraphicPacks/SkylandersImaginators/Mods/SignaturePatch` is the Signature Patch
  from Cemu's community graphic packs (CC0). Without it Imaginators says its own toys are corrupted.
