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

### 2. Download EveryLander

Go to the [latest release](https://github.com/be-afraid-of-the-bark/EveryLander/releases/latest), download the
**EveryLander** zip (not the "Source code" ones) and unzip it.
**Cemu is already in there** (the `cemu` folder), set up and ready, so you don't need to download it.
The Skylander portal and the Imaginators/Giants fixes are already turned on.

If your games are `.wud` or `.wux`, put the `keys.txt` from your dump in `cemu\portable`. (`.wua` doesn't need it.)

### 3. Get Python

1. Install Python from https://python.org (tick **Add python.exe to PATH**).
2. Open a terminal in the EveryLander folder and run:

   ```
   pip install -r requirements.txt
   ```

### 4. Put your games next to the EveryLander folder

```
Skylanders\
├── EveryLander\                  (this repo, with Cemu inside)
└── Skylanders Swap Force.wua     (your games)
```

Your games can be somewhere else too, you just pick the folder in EveryLander (step 6).

### 5. Open EveryLander

Double-click **`EveryLander.bat`**. If there's a newer version, an **Update available** button shows up at the top.
Click it and EveryLander updates itself. Your Skylanders, settings and game saves stay.

### 6. Pick your game and start it

Click the game's tab at the top, then click **Start**. If your games aren't next to the EveryLander folder,
click **Game folder** first and pick where they are.

### 7. Drag a Skylander onto the portal

When the game asks you to place a Skylander, drag one from the list on the right onto **Player 1**
(or Player 2). That's it, it's in the game.

![In game](docs/screenshots/2-in-game-wash-zone.jpg)

Want someone else? Just drag them onto the same portal and the old one comes off by itself. To take one off
without putting another on, click **Take off**. If you have a real Wii / Wii U / PS3 portal plugged in, your real toys
show up on the portals too and the game saves onto them like normal.

---

## Stuff you can do

**Physical Portals** You're more than welcome to use your own portals as EveryLander can recognise a physical portal as well as the Skylander on it.

![Real portal](docs/screenshots/real-portal.png)

**Fully Maxed or Individual Progression.** With **Fully Maxed** ticked, Skylanders come in at the top level
for the game with every upgrade. Untick it and they start at level 1 and keep whatever they earn, even
across different games.

![Fully Maxed on](docs/screenshots/fully-maxed-on.png)

![Fully Maxed off](docs/screenshots/fully-maxed-off.png)

**Top or bottom path.** Hover over a Skylander and click the little button in the corner to pick its
upgrade path. Top is the default. Swappers have two buttons, one for the top half and one for the bottom half.

![Path button](docs/screenshots/3-path-button.png)

**Swap Skylanders without leaving the game.** Click the **right stick** or press **P** while you're playing and a small
EveryLander slides in from the right. The game goes dark behind it and stops listening to your controls, so
your Skylander stays put while you're picking.

![Swapping Skylanders with the compact menu](docs/screenshots/compact-menu-demo.gif)

1. Move with the stick and press **A** on the Skylander you want.
2. Pick Player 1 or Player 2 and press **A** again. If someone's already on there they just swap out.
3. The menu closes by itself and your Skylander is in the game.

The main window works with a controller too. The buttons are whatever you set them to in Cemu, so A in the game
is A here too. Xbox, PlayStation and Switch controllers work. Set yours up in Cemu first (Options, Input settings).

**No controller?** The compact menu works with a mouse or keyboard too. Click what you want, or use the arrow keys, Enter
and Backspace. You can change **P** to any key you like in the options.

**Play with your mouse.** Cemu doesn't let you use your mouse as a controller, so EveryLander does it. Click the gear, turn on
**Mouse controls** and press **Set up** to pick what each click does.
Set up your keyboard in Cemu first (Options, Input settings), because the mouse presses the keys you picked there.

![Mouse controls](docs/screenshots/mouse-controls.png)

**Sort the list.** Click the **Sort** button next to the search. It works in every category. You can sort by type (Giants, Swappers and
so on first), by element, A-Z or Z-A.

**Options.** Click the gear at the top right. You can make EveryLander go to the tray when you close it, start
minimised, start with Windows, put your last Skylanders back on by itself, back up your Skylanders every day and more.

![Options](docs/screenshots/options.png)

**Use your old saves.** Got `.sky` or `.dump` files from another emulator? Click the gear, then **Import saves**, and
pick them (you can pick a bunch at once). EveryLander works out which Skylander each one is. They show up with their level
and gold when **Fully Maxed** is unticked. Your old files don't get changed.

**Swap Force.** Drag a swapper onto the top or bottom circle, then click **Put on portal**.
One swapper on its own goes on whole. Wash Buckler on top and Blast Zone on the bottom makes Wash Zone.

![Swap Force](docs/screenshots/4-swap-force-halves.png)

**Trap Team.** Click **Add trap**, pick an element, and drag the trap onto the small portal.
Catch a villain with it and the villain shows up under that trap. The x deletes a trap (it asks first if
there's a villain in it).

![Trap with Sheep Creep in it](docs/screenshots/trap-with-villain.png)

**SuperChargers.** Vehicles go on the small portal with every upgrade.

![Vehicle](docs/screenshots/vehicle.png)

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
   nothing gets lost when you close the game. The games normally only save to a toy every 30 seconds, so
   EveryLander makes them save straight away. That way you keep your gold when you swap.
   (Real toys still only get written every 30 seconds so they don't wear out.)
4. **Real toys.** EveryLander reads your real toy from the USB portal, gives Cemu a copy, and writes
   anything the game saves back onto the real toy.

Here's progress carrying over between games. Scratch earns 73 gold in Trap Team…

![Progress in Trap Team](docs/screenshots/progress-1-trap-team.jpg)

…and still has it in Swap Force.

![Progress in Swap Force](docs/screenshots/progress-2-swap-force.jpg)

### The files

| File | What it does |
|---|---|
| `code/app.pyw` | The window you click and drag in |
| `code/hub.py` | Keeps track of what's on each portal and saves progress |
| `code/cemu_ctl.py` | Finds Cemu and puts toys into its memory |
| `code/toys.py` | Makes and reads toy files |
| `code/compact.py` | The small menu that opens over the game |
| `code/padnav.py` | Lets you use the main window with a controller |
| `code/gamepad.py` | Reads the controllers and the key that opens the menu |
| `code/mouse.py` | Lets you play with your mouse |
| `code/SDL2.dll` | [SDL](https://www.libsdl.org), a free library that reads PlayStation and Switch controllers |
| `code/roster.py` | The list of every Skylander, trap, vehicle and pack |
| `code/real_portal.py` | Talks to a real USB portal |
| `code/art.py` | Draws the pictures and portals |
| `code/places.py` | Finds Cemu and your games |
| `code/update.py` | Checks for a newer version and installs it |
| `code/options.py` | The options menu |
| `code/tray.py` | The icon next to the clock and starting with Windows |
| `code/saves.py` | Imports old saves and makes backups |
| `EveryLander.bat` | What you double-click, it finds Python and starts `EveryLander.pyw` |
| `EveryLander.pyw` | Checks that everything is installed and starts `code/app.pyw` |

---

## Thanks

- The Cemu team for Cemu (MPL 2.0). The `cemu` folder is Cemu 2.6 with a 7 byte change, see [`cemu/CHANGES.md`](cemu/CHANGES.md).
- [Runes](https://github.com/NefariousTechSupport/Runes) for the docs on how the toys are stored.
- [Skylander-IDs](https://github.com/Texthead1/Skylander-IDs) for the toy numbers.
- The Quicksilver Vault wiki for the character pictures.
- Winner Nombre, MusicDisc, MoltenLavaCore and NefariousTechSupport for the Imaginators Signature Patch.
