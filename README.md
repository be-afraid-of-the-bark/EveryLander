# EveryLander

A way to play as **every** Skylander in Cemu. Drag any Skylander onto the portal and it's in your game,
fully maxed or starting fresh. Works with Spyro's Adventure, Giants, Swap Force, Trap Team, SuperChargers
and Imaginators.

![EveryLander](docs/screenshots/1-everylander.png)

## ⚠️ Disclaimer

**EveryLander does not come with any games.** No game files, no keys, nothing from Activision's games.
You need to dump the games yourself from your own Wii U (for example with the Dumpling homebrew app).
Don't ask me for game files.

EveryLander isn't made by or connected to Activision, Toys for Bob, Vicarious Visions or Nintendo.
Skylanders is owned by Activision. The character pictures are from the Quicksilver Vault fan wiki.

---

## How to set it up

### 1. Dump your games

Dump the Skylanders games you own from your Wii U. Any format Cemu can open works
(`.wua`, `.wux`, `.wud`, or a WUP folder with `title.tmd` in it).
Keep the game's name in the file name, like `Skylanders Swap Force.wua`, so EveryLander can find it.

### 2. Get Cemu

1. Download **Cemu 2.6** from https://github.com/cemu-project/Cemu/releases and unzip it. It has to be 2.6,
   the custom exe only matches that version.
2. Copy `cemu/Cemu (Portal App).exe` from this repo into the Cemu folder (next to `Cemu.exe`).
3. Copy the `cemu/graphicPacks/SkylandersGiants_ProControllerFix` folder into Cemu's `graphicPacks` folder
   (it stops Giants crashing with a Pro Controller). Turn it on in **Options → Graphic packs**.
4. Open Cemu once and set it up like normal so your games run.
5. In Cemu go to **Options → Emulated USB Devices** and tick **Emulate Skylander Portal**.
6. Playing Imaginators? In Cemu go to **Options → Graphic packs → Skylanders Imaginators → Mods** and turn on
   **Signature Patch**. Without it Imaginators says its own toys (Senseis and crystals) are corrupted.

Always start Cemu with **`Cemu (Portal App).exe`**, not `Cemu.exe`. (What's different about it is in
[`cemu/CHANGES.md`](cemu/CHANGES.md).)

### 3. Get Python

1. Install Python from https://python.org (tick **Add python.exe to PATH**).
2. Open a terminal in the EveryLander folder and run:

   ```
   pip install -r requirements.txt
   ```

### 4. Put the folders next to each other

```
Skylanders\
├── EveryLander\                  (this repo)
├── Cemu\                         (Cemu 2.6 + Cemu (Portal App).exe)
└── Skylanders Swap Force.wua     (your games)
```

Your games can be somewhere else too, you just pick the folder in EveryLander (step 6).

### 5. Open EveryLander

Double-click **`EveryLander.exe`**.

### 6. Pick your game and start it

Click the game's tab at the top, then click **Start**. If your games aren't next to the EveryLander folder,
click **Game folder** first and pick where they are.

### 7. Drag a Skylander onto the portal

When the game asks you to place a Skylander, drag one from the list on the right onto **Player 1**
(or Player 2). That's it, it's in the game.

![In game](docs/screenshots/2-in-game-wash-zone.jpg)

To take it off, click **Take off**. If you have a real Wii / Wii U / PS3 portal plugged in, your real toys
show up on the portals too and the game saves onto them like normal.

---

## Stuff you can do

**Fully Maxed or Individual Progression.** With **Fully Maxed** ticked, Skylanders come in at the top level
for the game with every upgrade. Untick it and they start at level 1 and keep whatever they earn, even
across different games.

**Top or bottom path.** Hover over a Skylander and click the little button in the corner to pick its
upgrade path. Top is the default.

![Path button](docs/screenshots/3-path-button.png)

**Swap Force.** Drag a swapper onto the top or bottom circle, then click **Put on portal**.
One swapper on its own goes on whole. Wash Buckler on top and Blast Zone on the bottom makes Wash Zone.

![Swap Force](docs/screenshots/4-swap-force-halves.png)

**Trap Team.** Click **Add trap**, pick an element, and drag the trap onto the small portal.
Catch a villain with it and the villain shows up under that trap. The x deletes a trap (it asks first if
there's a villain in it).

![Traps](docs/screenshots/6-traps.png)

**SuperChargers.** Vehicles go on the small portal with every upgrade.

**Imaginators.** All 31 Senseis are in the list. Click **Add crystal** to make a Creation Crystal, name it,
and put it on the portal. The game opens the Creator so you can make your Imaginator.

![Creation Crystals](docs/screenshots/7-creation-crystals.png)

**DLC packs.** Every game has its adventure packs, magic items, trophies and so on. Drag one onto any
portal and it shows in the bar at the bottom.

![DLC packs](docs/screenshots/8-dlc-packs.png)

---

## How it works

A Skylander toy is basically a tiny 1 KB file stored on a chip. It says who the toy is, plus its level,
gold, upgrades and hat. The data is scrambled (encrypted) and has checksums so the game can tell if it's
broken.

1. **Making the toy.** EveryLander writes that 1 KB file itself, the same way Activision's toys are built:
   the right character number, the level, the upgrades, then it scrambles it and adds the checksums.
2. **Putting it on the portal.** Cemu has a pretend portal with 16 slots. EveryLander finds where those
   slots are in Cemu's memory and copies the toy straight in, then marks the slot as "toy arriving".
   The game thinks you just put a toy on the portal. Takes about 0.06 seconds and no windows pop up.
3. **Saving.** When the game saves your progress, it writes into that same slot like it would write to a
   real toy. EveryLander keeps checking the slot and copies any changes back into the toy's file, so
   nothing gets lost when you close the game.
4. **Real toys.** EveryLander reads your real toy from the USB portal, gives Cemu a copy, and writes
   anything the game saves back onto the real toy.

Here's progress carrying over between games. Scratch earns 73 gold in Trap Team…

![Progress in Trap Team](docs/screenshots/progress-1-trap-team.jpg)

…and still has it in Swap Force.

![Progress in Swap Force](docs/screenshots/progress-2-swap-force.jpg)

### The files

| File | What it does |
|---|---|
| `app.pyw` | The window you click and drag in |
| `hub.py` | Keeps track of what's on each portal and saves progress |
| `cemu_ctl.py` | Finds Cemu and puts toys into its memory |
| `toys.py` | Makes and reads toy files |
| `roster.py` | The list of every Skylander, trap, vehicle and pack |
| `real_portal.py` | Talks to a real USB portal |
| `art.py` | Draws the pictures and portals |
| `places.py` | Finds Cemu and your games |
| `launcher/EveryLander.cs` | The source of `EveryLander.exe` (it just starts `app.pyw` with Python) |

---

## Thanks

- The Cemu team for Cemu (MPL 2.0).
- [Runes](https://github.com/NefariousTechSupport/Runes) for the docs on how the toys are stored.
- [Skylander-IDs](https://github.com/Texthead1/Skylander-IDs) for the toy numbers.
- The Quicksilver Vault wiki for the character pictures.
- Winner Nombre, MusicDisc, MoltenLavaCore and NefariousTechSupport for the Imaginators Signature Patch.
