EVERYLANDER  (Skylanders Giants, Swap Force, Trap Team and SuperChargers in Cemu 2.6)
========================================================

WHAT IT DOES
- Shows the Skylander on the Portal of Power for Player 1 and for Player 2, with the game's own icons.
- When a player's portal is empty, drag a Skylander from the list on the right onto it. It goes into the
  game at level 15 with every top-path upgrade, its soul gem ability, and its Wow Pow for Series 2.
- Works with your real (Wii / Wii U / PlayStation) USB portal too: real toys show up on the player's
  portal they belong to. Lift one off and that player's portal is empty again, ready for a toy or a
  drag. You can't drop onto a portal that already has a Skylander.

HOW TO START
1. Double-click "EveryLander.bat" in this folder.
2. Click "Start Giants" at the top right, or start
      Documents\cemu_2.6\Cemu (Portal App).exe
   yourself. Use THAT copy of Cemu when you play with this app. The normal Cemu.exe grabs your real
   portal for itself, so the app can't add Skylanders next to your real toys while it runs.
3. Continue your save. When the game asks for a Skylander, drag one onto Player 1 or put a toy on
   your real portal.

GOOD TO KNOW
- Giants always gives Player 1 the first Skylander. If both portals are empty and you drop on
  Player 2, it goes to Player 1.
- "Take off" removes a Skylander you added. Real toys come off when you lift them off the real portal.
- Each Skylander you add keeps its own progress (gold, hats) in the "Figures" folder. Adding the same
  Skylander for both players makes a second copy of the figure.
- Real toys: the app copies anything the game saves back onto the toy, like a real console would.
  A copy of every toy, from the first time the app saw it, is kept in "Real toy backups".

CONTROLLER
- Click the right stick (or press P) while you're in the game: a small EveryLander slides in from the right and the game stops
  listening to your controls. Move with the stick, press A on a Skylander, then pick a portal and it
  closes by itself. A Skylander from the list swaps out by itself; a real toy has to be lifted off first.
  L/R change the game, ZL/ZR the category, X the upgrade path (Y for a swapper's bottom half). B or the right stick goes back to the game.
- EveryLander has to be open. Xbox, PlayStation and Switch controllers work.
- A and B follow your own controller setup in Cemu.
- If EveryLander ever crashes while that's open, open it again to give the game its controllers back.

KEYBOARD AND MOUSE
- P opens the small EveryLander in the game. Pick any other key in the options.
- In there you can click everything and scroll. Or use the arrows, Enter (A), Backspace (B), X, Y, Q/E (L/R) and
  Z/C (ZL/ZR). The keys you set up in Cemu work too.
- Mouse controls (in the options, off at first) let you play with your mouse. Press "Set up" to pick what each click
  and the wheel do. Set up your keyboard in Cemu first: the mouse presses those keys.

SORTING
- The Sort button next to the search, for every category: Type, Element, A-Z or Z-A. EveryLander remembers which one you picked.

OPTIONS (the gear at the top right)
- Keep running in the tray when you close it, start minimised, start with Windows, always on top, close with Cemu.
- How the in-game menu looks and behaves, and starting games in fullscreen.
- Remember who's on the portal: puts the same Skylanders back on when you open EveryLander.
- Back up every day: your last 10 days are kept in "Backups". To use one, close EveryLander and unzip it into this folder.
- Import saves: brings in .sky, .dump, .dmp and .bin files from another emulator. They go in the Individual
  Progression list (Fully Maxed off). If you already had a save for that Skylander, it's kept too.

OTHER GAMES (Swap Force, Trap Team, SuperChargers)
- The tabs along the top of EveryLander list each game's own Skylanders: All, its special ones (Giants,
  Swappers, Trap Masters, SuperChargers), New in that game, Returning Characters and All Core Skylanders.
  What's on the portals stays the same whichever tab is open, so any Skylander can be used in any game
  that supports it. They play at the game's top level: 15 in Giants, 20 from Swap Force on.
- To start a game, open its tab and click Start. Put the game's file in this folder with the game's name
  in the file name (e.g. "Skylanders Swap Force.wux"), or use "Game folder" while that tab is open.
  Spyro's Adventure's Wii U version is Japanese only (WUP-P-AS7J); a game in WUP form (a folder with
  title.tmd) works too.
- A toy the running game can't use (a trap in Swap Force, a Swap Force Skylander in Giants...) is held
  back with a note instead of being put on, so the game never stops to say it can't be used.
  Newer versions of an older Skylander (a Series 3 Spyro in Giants) do go on: it's still Spyro.
- Swap Force swappers: drag one onto a top or bottom circle, then "Put on portal". One swapper on its
  own goes on whole; Wash Buckler on top with Blast Zone underneath makes Wash Zone.
- Trap Team: "Add trap" makes an empty trap of the element you pick. Drag it onto the small portal under
  the players and catch a villain with it in the game; the villain then shows under that trap.
- SuperChargers: vehicles go on the small portal, with every shield and weapon upgrade.
- Imaginators: its tab lists the 31 Senseis (each shows its Battle Class; Returning Characters are the old
  villains who came back as Senseis). "Add crystal" makes an empty Creation Crystal of the element you pick and lets you name it (the pencil on its card renames it):
  put it on a portal and the game lets you make your own Imaginator in it, which then shows on its card.
  Crystals always start empty, even with Fully Maxed on. Traps and vehicles only work in Imaginators'
  online racing, so that tab has no small portal.
- The x in the corner of a trap or crystal deletes it (to the Recycle Bin); it asks first if a villain or an
  Imaginator is inside.
- DLC Packs: every tab has them (adventure packs, magic items, battle pieces, SuperChargers' racing trophies,
  Imaginators' Imaginite chests). Drag one onto any portal: it goes on next to the players and shows in the
  "Also on the portal" bar underneath, where its x takes it off. An adventure pack unlocks its level when it
  is on the portal in the game's hub.
- Imaginators: its own toys (Senseis and Creation Crystals) carry a factory signature the game checks.
  Cemu's "Signature Patch" graphic pack (Skylanders Imaginators > Mods) turns that check off and is
  already switched on in this Cemu. Without it, Imaginators says the toy may be corrupted.
- Tested in Cemu with Spyro's Adventure (JP), Giants, Swap Force, Trap Team and Imaginators. The other games' Skylanders follow the toy format notes.

WHAT'S WHAT
  app.pyw            the window
  hub.py             keeps the app, Cemu and the real portal in step
  cemu_ctl.py        works Cemu's Emulated USB Devices window
  compact.py         the small version that slides in over the game
  gamepad.py         reads the controllers and the key that opens the menu
  mouse.py           lets you play with your mouse
  SDL2.dll           SDL (libsdl.org), reads PlayStation and Switch controllers
  padnav.py          using the main window with a controller
  update.py          checks for a newer version and installs it (it doesn't send anything about you)
  options.py         the options menu
  tray.py            the icon next to the clock, starting with Windows
  saves.py           imports old saves and makes backups
  real_portal.py     talks to the real USB portal
  toys.py            makes and reads toy files
  roster.py          the Skylanders in each game's list
  art\               the game's portal and element stones; portraits, traps, vehicles and villains
                     from the Quicksilver Vault wiki (skylanderswiki.miraheze.org)
