"""Every Skylander the app can add, game by game, plus names for any figure a real portal reports.

Each game tab lists what that game can use: its own Skylanders and everything from earlier games
(older characters come as their newest re-release that game knows, so they have its Wow Pow).
"""
import os

ELEMENTS = {   # name: (main colour, dark colour)
    'Air':    ('#7fd3ff', '#1d5d8c'),
    'Earth':  ('#d9a15b', '#6b4321'),
    'Fire':   ('#ff7a33', '#8a2408'),
    'Water':  ('#3fa9ff', '#0b3f8a'),
    'Magic':  ('#c77dff', '#4b1a7a'),
    'Tech':   ('#ffc233', '#7a5300'),
    'Life':   ('#7ee05a', '#23661b'),
    'Undead': ('#a7b0c2', '#2f3442'),
    'Light':  ('#ffe69a', '#7a6420'),
    'Dark':   ('#9d8fd0', '#2a2347'),
    'Kaos':   ('#ff5c8a', '#5c1030'),
}


class Game:
    def __init__(self, key, name, year, level_cap, gimmick=None, small=None, wii_u=True, crystals=False):
        self.key, self.name, self.year, self.level_cap = key, name, year, level_cap
        self.gimmick = gimmick              # the chip for its special Skylanders: 'Giants', 'Swappers'...
        self.small = small                  # what goes on the small portal: 'trap', 'vehicle' or None
        self.wii_u = wii_u                  # Spyro's Adventure never came to Wii U: Cemu can't run it
        self.crystals = crystals            # Imaginators: Creation Crystals, made in the app like traps


GAMES = [
    Game('ssa', "Spyro's Adventure", 0, 10),        # on Wii U in Japan only
    Game('giants', 'Giants', 1, 15, 'Giants'),
    Game('sf', 'Swap Force', 2, 20, 'Swappers'),
    Game('tt', 'Trap Team', 3, 20, 'Trap Masters', small='trap'),
    Game('sc', 'SuperChargers', 4, 20, 'SuperChargers', small='vehicle'),
    # (traps and vehicles only work in Imaginators' online racing, so its tab has no small portal)
    Game('si', 'Imaginators', 5, 20, 'Senseis', crystals=True),
]
GAME = {g.key: g for g in GAMES}
BY_YEAR = {g.year: g for g in GAMES}
GIMMICK_ROLES = {'Giant', 'Swapper', 'Trap Master', 'SuperCharger', 'Sensei'}

S2, S3, S4 = 0x1801, 0x2805, 0x3805      # re-releases with a new Wow Pow: Giants, Swap Force, Trap Team era

# name, toy id (swappers: 0-15), element, game it came from, role, {re-release variant: its own name or None}
CHARACTERS = [
    # Spyro's Adventure
    ('Whirlwind', 0, 'Air', 0, '', {S2: None, S3: 'Horn Blast Whirlwind'}),
    ('Sonic Boom', 1, 'Air', 0, '', {S2: None}),
    ('Warnado', 2, 'Air', 0, '', {}),
    ('Lightning Rod', 3, 'Air', 0, '', {S2: None}),
    ('Bash', 4, 'Earth', 0, '', {S2: None}),
    ('Terrafin', 5, 'Earth', 0, '', {S2: None, S3: 'Knockout Terrafin'}),
    ('Dino-Rang', 6, 'Earth', 0, '', {}),
    ('Prism Break', 7, 'Earth', 0, '', {S2: None, S3: 'Hyper Beam Prism Break'}),
    ('Sunburn', 8, 'Fire', 0, '', {}),
    ('Eruptor', 9, 'Fire', 0, '', {S2: None, S3: 'Lava Barf Eruptor'}),
    ('Ignitor', 10, 'Fire', 0, '', {S2: None}),
    ('Flameslinger', 11, 'Fire', 0, '', {S2: None}),
    ('Zap', 12, 'Water', 0, '', {S2: None}),
    ('Wham-Shell', 13, 'Water', 0, '', {}),
    ('Gill Grunt', 14, 'Water', 0, '', {S2: None, S3: 'Anchors Away Gill Grunt', S4: 'Tidal Wave Gill Grunt'}),
    ('Slam Bam', 15, 'Water', 0, '', {S2: None}),
    ('Spyro', 16, 'Magic', 0, '', {S2: None, S3: 'Mega Ram Spyro'}),
    ('Voodood', 17, 'Magic', 0, '', {}),
    ('Double Trouble', 18, 'Magic', 0, '', {S2: None}),
    ('Trigger Happy', 19, 'Tech', 0, '', {S2: None, S3: 'Big Bang Trigger Happy'}),
    ('Drobot', 20, 'Tech', 0, '', {S2: None}),
    ('Drill Sergeant', 21, 'Tech', 0, '', {S2: None}),
    ('Boomer', 22, 'Tech', 0, '', {}),
    ('Wrecking Ball', 23, 'Magic', 0, '', {S2: None}),
    ('Camo', 24, 'Life', 0, '', {S3: 'Thorn Horn Camo'}),
    ('Zook', 25, 'Life', 0, '', {S2: None}),
    ('Stealth Elf', 26, 'Life', 0, '', {S2: None, S3: 'Ninja Stealth Elf'}),
    ('Stump Smash', 27, 'Life', 0, '', {S2: None}),
    ('Dark Spyro', 28, 'Magic', 0, '', {}),
    ('Hex', 29, 'Undead', 0, '', {S2: None}),
    ('Chop Chop', 30, 'Undead', 0, '', {S2: None, S3: 'Twin Blade Chop Chop'}),
    ('Ghost Roaster', 31, 'Undead', 0, '', {}),
    ('Cynder', 32, 'Undead', 0, '', {S2: None, S3: 'Phantom Cynder'}),
    # Giants
    ('Bouncer', 110, 'Tech', 1, 'Giant', {}), ('Crusher', 102, 'Earth', 1, 'Giant', {}),
    ('Eye-Brawl', 114, 'Undead', 1, 'Giant', {}), ('Hot Head', 104, 'Fire', 1, 'Giant', {}),
    ('Ninjini', 109, 'Magic', 1, 'Giant', {}), ('Swarm', 101, 'Air', 1, 'Giant', {}),
    ('Thumpback', 107, 'Water', 1, 'Giant', {}), ('Tree Rex', 112, 'Life', 1, 'Giant', {}),
    ('Chill', 106, 'Water', 1, '', {S3: 'Blizzard Chill'}),
    ('Flashwing', 103, 'Earth', 1, '', {}),
    ('Fright Rider', 115, 'Undead', 1, '', {}),
    ('Hot Dog', 105, 'Fire', 1, '', {S3: 'Fire Bone Hot Dog'}),
    ('Jet-Vac', 100, 'Air', 1, '', {S3: 'Turbo Jet-Vac', S4: 'Full Blast Jet-Vac'}),
    ('Pop Fizz', 108, 'Magic', 1, '', {S3: 'Super Gulp Pop Fizz', S4: 'Fizzy Frenzy Pop Fizz'}),
    ('Shroomboom', 113, 'Life', 1, '', {S4: 'Sure Shot Shroomboom'}),
    ('Sprocket', 111, 'Tech', 1, '', {S3: 'Heavy Duty Sprocket'}),
    # Swap Force: swappers (top half id 2000+n, bottom half 1000+n) and the rest
    ('Boom Jet', 0, 'Air', 2, 'Swapper', {}), ('Free Ranger', 1, 'Air', 2, 'Swapper', {}),
    ('Rubble Rouser', 2, 'Earth', 2, 'Swapper', {}), ('Doom Stone', 3, 'Earth', 2, 'Swapper', {}),
    ('Blast Zone', 4, 'Fire', 2, 'Swapper', {}), ('Fire Kraken', 5, 'Fire', 2, 'Swapper', {}),
    ('Stink Bomb', 6, 'Life', 2, 'Swapper', {}), ('Grilla Drilla', 7, 'Life', 2, 'Swapper', {}),
    ('Hoot Loop', 8, 'Magic', 2, 'Swapper', {}), ('Trap Shadow', 9, 'Magic', 2, 'Swapper', {}),
    ('Magna Charge', 10, 'Tech', 2, 'Swapper', {}), ('Spy Rise', 11, 'Tech', 2, 'Swapper', {}),
    ('Night Shift', 12, 'Undead', 2, 'Swapper', {}), ('Rattle Shake', 13, 'Undead', 2, 'Swapper', {}),
    ('Freeze Blade', 14, 'Water', 2, 'Swapper', {}), ('Wash Buckler', 15, 'Water', 2, 'Swapper', {}),
    ('Scratch', 3000, 'Air', 2, '', {}), ('Pop Thorn', 3001, 'Air', 2, '', {}),
    ('Slobber Tooth', 3002, 'Earth', 2, '', {}), ('Scorp', 3003, 'Earth', 2, '', {}),
    ('Fryno', 3004, 'Fire', 2, '', {S4: 'Hog Wild Fryno'}), ('Smolderdash', 3005, 'Fire', 2, '', {}),
    ('Bumble Blast', 3006, 'Life', 2, '', {}), ('Zoo Lou', 3007, 'Life', 2, '', {}),
    ('Dune Bug', 3008, 'Magic', 2, '', {}), ('Star Strike', 3009, 'Magic', 2, '', {}),
    ('Countdown', 3010, 'Tech', 2, '', {}), ('Wind-Up', 3011, 'Tech', 2, '', {}),
    ('Roller Brawl', 3012, 'Undead', 2, '', {}), ('Grim Creeper', 3013, 'Undead', 2, '', {}),
    ('Rip Tide', 3014, 'Water', 2, '', {}), ('Punk Shock', 3015, 'Water', 2, '', {}),
    # Trap Team
    ('Gusto', 450, 'Air', 3, 'Trap Master', {}), ('Thunderbolt', 451, 'Air', 3, 'Trap Master', {}),
    ('Fling Kong', 452, 'Air', 3, '', {}), ('Blades', 453, 'Air', 3, '', {}),
    ('Wallop', 454, 'Earth', 3, 'Trap Master', {}), ('Head Rush', 455, 'Earth', 3, 'Trap Master', {}),
    ('Fist Bump', 456, 'Earth', 3, '', {}), ('Rocky Roll', 457, 'Earth', 3, '', {}),
    ('Wildfire', 458, 'Fire', 3, 'Trap Master', {}), ('Ka-Boom', 459, 'Fire', 3, 'Trap Master', {}),
    ('Trail Blazer', 460, 'Fire', 3, '', {}), ('Torch', 461, 'Fire', 3, '', {}),
    ('Snap Shot', 462, 'Water', 3, 'Trap Master', {}), ('Lob-Star', 463, 'Water', 3, 'Trap Master', {}),
    ('Flip Wreck', 464, 'Water', 3, '', {}), ('Echo', 465, 'Water', 3, '', {}),
    ('Blastermind', 466, 'Magic', 3, 'Trap Master', {}), ('Enigma', 467, 'Magic', 3, 'Trap Master', {}),
    ('Déjà Vu', 468, 'Magic', 3, '', {}), ('Cobra Cadabra', 469, 'Magic', 3, '', {}),
    ('Jawbreaker', 470, 'Tech', 3, 'Trap Master', {}), ('Gearshift', 471, 'Tech', 3, 'Trap Master', {}),
    ('Chopper', 472, 'Tech', 3, '', {}), ('Tread Head', 473, 'Tech', 3, '', {}),
    ('Bushwhack', 474, 'Life', 3, 'Trap Master', {}), ('Tuff Luck', 475, 'Life', 3, 'Trap Master', {}),
    ('Food Fight', 476, 'Life', 3, '', {}), ('High Five', 477, 'Life', 3, '', {}),
    ('Krypt King', 478, 'Undead', 3, 'Trap Master', {}), ('Short Cut', 479, 'Undead', 3, 'Trap Master', {}),
    ('Bat Spin', 480, 'Undead', 3, '', {}), ('Funny Bone', 481, 'Undead', 3, '', {}),
    ('Knight Light', 482, 'Light', 3, 'Trap Master', {}), ('Spotlight', 483, 'Light', 3, '', {}),
    ('Knight Mare', 484, 'Dark', 3, 'Trap Master', {}), ('Blackout', 485, 'Dark', 3, '', {}),
    ('Bop', 502, 'Earth', 3, 'Mini', {}), ('Spry', 503, 'Magic', 3, 'Mini', {}),
    ('Hijinx', 504, 'Undead', 3, 'Mini', {}), ('Terrabite', 505, 'Earth', 3, 'Mini', {}),
    ('Breeze', 506, 'Air', 3, 'Mini', {}), ('Weeruptor', 507, 'Fire', 3, 'Mini', {}),
    ('Pet-Vac', 508, 'Air', 3, 'Mini', {}), ('Small Fry', 509, 'Fire', 3, 'Mini', {}),
    ('Drobit', 510, 'Tech', 3, 'Mini', {}), ('Gill Runt', 514, 'Water', 3, 'Mini', {}),
    ('Trigger Snappy', 519, 'Tech', 3, 'Mini', {}), ('Whisper Elf', 526, 'Life', 3, 'Mini', {}),
    ('Barkley', 540, 'Life', 3, 'Mini', {}), ('Thumpling', 541, 'Water', 3, 'Mini', {}),
    ('Mini-Jini', 542, 'Magic', 3, 'Mini', {}), ('Eye-Small', 543, 'Undead', 3, 'Mini', {}),
    # SuperChargers
    ('Spitfire', 3412, 'Fire', 4, 'SuperCharger', {}), ('Stormblade', 3406, 'Air', 4, 'SuperCharger', {}),
    ('Fiesta', 3400, 'Undead', 4, 'SuperCharger', {}), ('High Volt', 3401, 'Tech', 4, 'SuperCharger', {}),
    ('Splat', 3402, 'Magic', 4, 'SuperCharger', {}), ('Smash Hit', 3411, 'Earth', 4, 'SuperCharger', {}),
    ('Thrillipede', 3428, 'Life', 4, 'SuperCharger', {}), ('Dive-Clops', 3425, 'Water', 4, 'SuperCharger', {}),
    ('Nightfall', 3427, 'Dark', 4, 'SuperCharger', {}), ('Astroblast', 3426, 'Light', 4, 'SuperCharger', {}),
    ('Hurricane Jet-Vac', 3413, 'Air', 4, 'SuperCharger', {}),
    ('Double Dare Trigger Happy', 3414, 'Tech', 4, 'SuperCharger', {}),
    ('Super Shot Stealth Elf', 3415, 'Life', 4, 'SuperCharger', {}),
    ('Shark Shooter Terrafin', 3416, 'Earth', 4, 'SuperCharger', {}),
    ('Bone Bash Roller Brawl', 3417, 'Undead', 4, 'SuperCharger', {}),
    ('Big Bubble Pop Fizz', 3420, 'Magic', 4, 'SuperCharger', {}),
    ('Lava Lance Eruptor', 3421, 'Fire', 4, 'SuperCharger', {}),
    ('Deep Dive Gill Grunt', 3422, 'Water', 4, 'SuperCharger', {}),
    ('Turbo Charge Donkey Kong', 3423, 'Life', 4, 'SuperCharger', {}),
    ('Hammer Slam Bowser', 3424, 'Fire', 4, 'SuperCharger', {}),
    # Imaginators: the Senseis, each the master of a Battle Class (the class shows on their card)
    ('King Pen', 601, 'Water', 5, 'Sensei', {}), ('Tri-Tip', 602, 'Earth', 5, 'Sensei', {}),
    ('Chopscotch', 603, 'Undead', 5, 'Sensei', {}), ('Boom Bloom', 604, 'Life', 5, 'Sensei', {}),
    ('Pit Boss', 605, 'Undead', 5, 'Sensei', {}), ('Barbella', 606, 'Earth', 5, 'Sensei', {}),
    ('Air Strike', 607, 'Air', 5, 'Sensei', {}), ('Ember', 608, 'Fire', 5, 'Sensei', {}),
    ('Ambush', 609, 'Life', 5, 'Sensei', {}), ('Dr. Krankcase', 610, 'Tech', 5, 'Sensei', {}),
    ('Hood Sickle', 611, 'Dark', 5, 'Sensei', {}), ('Tae Kwon Crow', 612, 'Fire', 5, 'Sensei', {}),
    ('Golden Queen', 613, 'Earth', 5, 'Sensei', {}), ('Wolfgang', 614, 'Undead', 5, 'Sensei', {}),
    ('Pain-Yatta', 615, 'Magic', 5, 'Sensei', {}), ('Mysticat', 616, 'Magic', 5, 'Sensei', {}),
    ('Starcast', 617, 'Dark', 5, 'Sensei', {}), ('Buckshot', 618, 'Magic', 5, 'Sensei', {}),
    ('Aurora', 619, 'Light', 5, 'Sensei', {}), ('Flare Wolf', 620, 'Fire', 5, 'Sensei', {}),
    ('Chompy Mage', 621, 'Life', 5, 'Sensei', {}), ('Bad Juju', 622, 'Air', 5, 'Sensei', {}),
    ('Grave Clobber', 623, 'Water', 5, 'Sensei', {}), ('Blaster-Tron', 624, 'Light', 5, 'Sensei', {}),
    ('Ro-Bow', 625, 'Tech', 5, 'Sensei', {}), ('Chain Reaction', 626, 'Tech', 5, 'Sensei', {}),
    ('Kaos', 627, 'Kaos', 5, 'Sensei', {}), ('Wild Storm', 628, 'Air', 5, 'Sensei', {}),
    ('Tidepool', 629, 'Water', 5, 'Sensei', {}), ('Crash Bandicoot', 630, 'Life', 5, 'Sensei', {}),
    ('Dr. Neo Cortex', 631, 'Tech', 5, 'Sensei', {}),
]

# Traps: one of each element (the shape doesn't matter, only the element of the villains it can hold)
BATTLE_CLASS = {'King Pen': 'Brawler', 'Tri-Tip': 'Smasher', 'Chopscotch': 'Smasher', 'Boom Bloom': 'Ninja',
                'Pit Boss': 'Sorcerer', 'Barbella': 'Sentinel', 'Air Strike': 'Brawler', 'Ember': 'Sentinel', 'Ambush': 'Knight',
                'Dr. Krankcase': 'Quickshot', 'Hood Sickle': 'Sentinel', 'Tae Kwon Crow': 'Ninja', 'Golden Queen': 'Sorcerer',
                'Wolfgang': 'Bowslinger', 'Pain-Yatta': 'Smasher', 'Mysticat': 'Sorcerer', 'Starcast': 'Ninja',
                'Buckshot': 'Bowslinger', 'Aurora': 'Swashbuckler', 'Flare Wolf': 'Bazooker', 'Chompy Mage': 'Bazooker',
                'Bad Juju': 'Swashbuckler', 'Grave Clobber': 'Brawler', 'Blaster-Tron': 'Knight', 'Ro-Bow': 'Bowslinger',
                'Chain Reaction': 'Swashbuckler', 'Kaos': 'Kaos', 'Wild Storm': 'Knight', 'Tidepool': 'Quickshot',
                'Crash Bandicoot': 'Brawler', 'Dr. Neo Cortex': 'Sorcerer'}
VILLAIN_SENSEIS = {'Dr. Krankcase', 'Hood Sickle', 'Tae Kwon Crow', 'Golden Queen', 'Wolfgang', 'Pain-Yatta', 'Chompy Mage',
                   'Bad Juju', 'Grave Clobber', 'Blaster-Tron', 'Kaos'}     # old villains, back as Senseis
CLASSES = ['Knight', 'Bowslinger', 'Quickshot', 'Ninja', 'Brawler', 'Smasher', 'Sorcerer', 'Swashbuckler', 'Sentinel',
           'Bazooker', 'Kaos']                                         # Battle Classes, by the number a crystal stores (1-11)

# Creation Crystals: element, toy id, variant (one shape of each; the game only cares about the element)
CRYSTALS = [('Magic', 680, 21000), ('Water', 681, 21012), ('Air', 682, 20999), ('Undead', 683, 21001),
            ('Tech', 684, 21005), ('Fire', 685, 21007), ('Earth', 686, 21011), ('Life', 687, 21008),
            ('Dark', 688, 20998), ('Light', 689, 21003)]

# DLC packs and the other toys each game came with (not Skylanders): name, toy id, variant, what it is
ADV, ITEM, BATTLE = 'Adventure Pack', 'Magic Item', 'Battle Piece'
PACKS = {
    'ssa': [("Dragon's Peak", 300, 0, ADV), ('Empire of Ice', 301, 0, ADV), ('Pirate Seas', 302, 0, ADV),
            ('Darklight Crypt', 303, 0, ADV), ('Volcanic Vault', 304, 0, ADV),
            ('Anvil Rain', 200, 0, ITEM), ('Hidden Treasure', 201, 0, ITEM), ('Healing Elixir', 202, 0, ITEM),
            ('Ghost Pirate Swords', 203, 0, ITEM), ('Time Twister Hourglass', 204, 0, ITEM), ('Sky-Iron Shield', 205, 0, ITEM),
            ('Winged Boots', 206, 0, ITEM), ('Sparx the Dragonfly', 207, 0, ITEM)],
    'giants': [('Dragonfire Cannon', 208, 0x1206, BATTLE), ('Scorpion Striker Catapult', 209, 0x1206, BATTLE)],
    'sf': [('Sheep Wreck Island', 3300, 0x2000, ADV), ('Tower of Time', 3301, 0x2000, ADV),
           ('Fiery Forge', 3302, 0x2206, BATTLE), ('Arkeyan Crossbow', 3303, 0x2206, BATTLE),
           ('Battle Hammer', 3200, 0x2000, ITEM), ('Sky Diamond', 3201, 0x2000, ITEM), ('Platinum Sheep', 3202, 0x2000, ITEM),
           ('Groove Machine', 3203, 0x2000, ITEM), ('UFO Hat', 3204, 0x2000, ITEM)],
    'tt': [('Mirror of Mystery', 305, 0x3000, ADV), ('Nightmare Express', 306, 0x3000, ADV),
           ('Sunscraper Spire', 307, 0x3206, ADV), ('Midnight Museum', 308, 0x3206, ADV),
           ('Hand of Fate', 230, 0x3000, ITEM), ('Piggy Bank', 231, 0x3000, ITEM), ('Rocket Ram', 232, 0x3000, ITEM),
           ('Tiki Speaky', 233, 0x3000, ITEM)],
    'sc': [('Sky Trophy', 3500, 0x4000, 'Racing Pack'), ('Land Trophy', 3501, 0x4000, 'Racing Pack'),
           ('Sea Trophy', 3502, 0x4000, 'Racing Pack'), ('Kaos Trophy', 3503, 0x4000, 'Racing Pack')],
    'si': [('Gryphon Park Observatory', 310, 0x5000, ADV), ('Enchanted Elven Forest', 311, 0x5000, ADV),
           ('Bronze Imaginite Chest', 235, 0x5001, 'Imaginite Chest'), ('Silver Imaginite Chest', 235, 0x5002, 'Imaginite Chest'),
           ('Gold Imaginite Chest', 235, 0x5003, 'Imaginite Chest')],
}

TRAPS = [('Magic', 210, 0x3002), ('Water', 211, 0x3001), ('Air', 212, 0x3003), ('Undead', 213, 0x3004),
         ('Tech', 214, 0x3000), ('Fire', 215, 0x3005), ('Earth', 216, 0x3000), ('Life', 217, 0x3003),
         ('Dark', 218, 0x3000), ('Light', 219, 0x3000), ('Kaos', 220, 0x301E)]

# SuperChargers vehicles: name, toy id, element, land / sky / sea
VEHICLES = [
    ('Hot Streak', 3224, 'Fire', 'Land'), ('Burn-Cycle', 3223, 'Fire', 'Land'), ('Shark Tank', 3225, 'Earth', 'Land'),
    ('Thump Truck', 3226, 'Earth', 'Land'), ('Tomb Buggy', 3221, 'Undead', 'Land'), ('Crypt Crusher', 3227, 'Undead', 'Land'),
    ('Gold Rusher', 3234, 'Tech', 'Land'), ('Shield Striker', 3235, 'Tech', 'Land'), ('Barrel Blaster', 3240, 'Life', 'Land'),
    ('Jet Stream', 3220, 'Air', 'Sky'), ('Sky Slicer', 3232, 'Air', 'Sky'), ('Stealth Stinger', 3228, 'Life', 'Sky'),
    ('Buzz Wing', 3241, 'Life', 'Sky'), ('Sun Runner', 3236, 'Light', 'Sky'), ('Clown Cruiser', 3233, 'Fire', 'Sky'),
    ('Dive Bomber', 3231, 'Water', 'Sea'), ('Reef Ripper', 3222, 'Water', 'Sea'), ('Sea Shadow', 3237, 'Dark', 'Sea'),
    ('Splatter Splasher', 3238, 'Magic', 'Sea'), ('Soda Skimmer', 3239, 'Magic', 'Sea'),
]

# Trap Team's villains, by the number a trap stores (pictures: art/villains/<number>.png)
VILLAINS = ['Chompy Mage', 'Dr. Krankcase', 'Wolfgang', 'Pepper Jack', 'Nightshade', 'Luminous', 'Golden Queen',
            'Dreamcatcher', 'The Gulper', 'Kaos', 'Cuckoo Clocker', 'Buzzer Beak', 'Shield Shredder', 'Cross Crow',
            'Bone Chompy', 'Brawl & Chain', 'Bomb Shell', 'Masker Mind', 'Chill Bill', 'Sheep Creep', 'Shrednaught',
            'Chomp Chest', 'Broccoli Guy', 'Rage Mage', 'Lob Goblin', 'Chompy', 'Fisticuffs', 'Trolling Thunder',
            'Hood Sickle', 'Bruiser Cruiser', 'Brawlrus', 'Tussle Sprout', 'Krankenstein', 'Scrap Shooter',
            'Slobber Trap', 'Grinnade', 'Bad Juju', 'Blaster-Tron', 'Tae Kwon Crow', 'Pain-Yatta', 'Smoke Scream',
            'Eye Five', 'Grave Clobber', 'Threatpack', 'Mab Lobs', 'Eye Scream']


def villain_name(n):
    return VILLAINS[n - 1] if 1 <= n <= len(VILLAINS) else ('Villain #%d' % n if n else '')


SNAP_SHOT_VARIANT = 0x3000        # Snap Shot only exists with Trap Team's year code
ON_SMALL_PORTAL = {'trap', 'vehicle'}

# Eon's Elite re-releases (the year code in the variant says which game they came out with)
ELITE = {0: 0x3810, 5: 0x3810, 9: 0x3810, 14: 0x3810, 16: 0x3810, 19: 0x3810, 26: 0x3810, 30: 0x3810,
         6: 0x4810, 15: 0x4810, 17: 0x4810, 22: 0x4810, 25: 0x4810, 31: 0x4810}
# SuperChargers that are older characters coming back
RETURNING_SC = {'Hurricane Jet-Vac': 'Jet-Vac', 'Double Dare Trigger Happy': 'Trigger Happy',
                'Super Shot Stealth Elf': 'Stealth Elf', 'Shark Shooter Terrafin': 'Terrafin',
                'Bone Bash Roller Brawl': 'Roller Brawl', 'Big Bubble Pop Fizz': 'Pop Fizz',
                'Lava Lance Eruptor': 'Eruptor', 'Deep Dive Gill Grunt': 'Gill Grunt'}


def keyify(name):
    s = ''.join(ch if ch.isalnum() else '_' for ch in name.lower().replace('é', 'e').replace('à', 'a'))
    while '__' in s:
        s = s.replace('__', '_')
    return s.strip('_')


class Entry:
    """One thing in a game's list. kind: 'char', 'swap' (a Swap Force swapper) or 'vehicle'."""
    def __init__(self, name, toy_id, variant, element, game, kind='char', role='', base=None, picture=None,
                 new=False, returning=False):
        self.name, self.id, self.variant, self.element, self.game = name, toy_id, variant, element, game
        self.kind, self.role = kind, role
        self.base = base or name                     # the character's own name
        self.key = keyify(picture or self.base)      # its picture (art/portraits/<key>.png)
        self.file_key = keyify(name)                 # its figure file (Figures/<file_key>.sky)
        self.new, self.returning = new, returning
        self.gimmick = role in GIMMICK_ROLES
        self.wow_pow = bool(variant & 0x0800) or role == 'Sensei'   # a Wow Pow (a Sensei's Sky-Chi)
        if kind == 'swap':                           # id is the top half's
            self.top_id, self.bottom_id = toy_id, toy_id - 1000
            self.top_variant = self.bottom_variant = variant
            self.top_word, self.bottom_word = name.split(' ', 1)

    @property
    def colors(self):
        return ELEMENTS[self.element]

    def label(self):
        return (self.name + ' ' + self.base + ' ' + self.sub() + ' ' + self.element).lower()

    def sub(self):
        if self.kind == 'vehicle':
            return self.role + ' vehicle'
        if self.role == 'Sensei':
            return BATTLE_CLASS.get(self.name, 'Sensei') + ' Sensei'
        return self.role or self.element

    def matches(self, group):
        """Is it in one of a tab's categories (see filters_for)?"""
        if group is None:
            return True
        if self.kind == 'pack':
            return group == 'DLC'
        if self.kind == 'vehicle':
            return group == 'Vehicles'
        return {'gimmick': self.gimmick, 'new': self.new and not self.gimmick, 'returning': self.returning,
                'core': not self.gimmick}.get(group, False)


def base_variant(year, role=''):
    """A plain figure's variant: from Swap Force on it carries its game's year (and SuperChargers a SuperCharger
    flag), as on the real toys. Spyro's Adventure and Giants figures keep 0, as EveryLander has always made them."""
    return (year << 12 | (0x100 if role == 'SuperCharger' else 0)) if year >= 2 else 0


def _build():
    out = {g.key: [] for g in GAMES}
    for name, tid, element, origin, role, reposes in CHARACTERS:
        g = BY_YEAR[origin].key
        if role == 'Swapper':
            out[g].append(Entry(name, 2000 + tid, base_variant(origin, role), element, g, 'swap', role, new=True))
            continue
        back = RETURNING_SC.get(name) or (name if name in VILLAIN_SENSEIS else None)
        out[g].append(Entry(name, tid, base_variant(origin, role), element, g, 'char', role,
                            base=back or name, picture=name, new=not back, returning=bool(back)))
        for i, v in enumerate(sorted(reposes)):      # Series 2, 3, 4: back in a later game, with a Wow Pow
            yg = BY_YEAR[v >> 12].key
            out[yg].append(Entry(reposes[v] or name, tid, v, element, yg, 'char', 'Series %d' % (i + 2), base=name, returning=True))
        if origin == 0 and tid in ELITE:
            yg = BY_YEAR[ELITE[tid] >> 12].key
            out[yg].append(Entry("Eon's Elite " + name, tid, ELITE[tid], element, yg, 'char', "Eon's Elite", base=name, returning=True))
    out['sc'] += [Entry(n, tid, base_variant(4), el, 'sc', 'vehicle', where, picture=n, new=True) for n, tid, el, where in VEHICLES]
    for g, packs in PACKS.items():
        out[g] += [Entry(n, tid, var, '', g, 'pack', what, picture=n) for n, tid, var, what in packs]
    for g in out:                                   # the game's own special ones first, then new, then returning
        out[g].sort(key=lambda e: (e.kind == 'pack', e.kind == 'vehicle', not e.gimmick, not e.new))
    return out


_LISTS = _build()


def entries_for(game):
    """A game's own Skylanders (and SuperChargers' vehicles). Traps are made in the app instead."""
    return list(_LISTS[game.key if isinstance(game, Game) else game])


SORTS = [('type', 'Type'), ('element', 'Element'), ('az', 'A-Z'), ('za', 'Z-A')]
# the order on the Giants poster, then the elements that came later
ELEMENT_ORDER = ['Magic', 'Tech', 'Fire', 'Water', 'Air', 'Earth', 'Life', 'Undead', 'Light', 'Dark', 'Kaos']


def in_order(items, how):
    """A category sorted. 'type' is how the lists already are: the special ones first."""
    if how == 'element':                     # (each element keeps its special ones first; DLC packs have none and go last)
        return sorted(items, key=lambda e: ELEMENT_ORDER.index(e.element) if e.element in ELEMENT_ORDER else 99)
    if how in ('az', 'za'):
        return sorted(items, key=lambda e: keyify(e.name), reverse=how == 'za')
    return items


def path_keys(e):
    """What has its own upgrade path: [(name it's remembered by, which half)]. A swapper's halves each have one."""
    if e.kind == 'swap':
        return [(e.file_key + '_top', 'Top half'), (e.file_key + '_bottom', 'Bottom half')]
    return [(e.file_key, '')] if e.kind == 'char' else []


def filters_for(game):
    """The category tabs above a game's list: (label, group)."""
    g = GAME[game]
    if not g.gimmick:
        return [('All', None), ('DLC Packs', 'DLC')]
    f = [('All', None), (g.gimmick, 'gimmick')]
    if g.small:
        f.append(({'trap': 'Traps', 'vehicle': 'Vehicles'}[g.small],) * 2)
    if g.crystals:
        f.append(('Creation Crystals', 'Crystals'))
    f += [('New in ' + g.name, 'new'), ('Returning Characters', 'returning'), ('All Core Skylanders', 'core'), ('DLC Packs', 'DLC')]
    es = _LISTS[g.key]                       # a category with nothing in it isn't shown (traps are made in the app)
    return [(l, k) for l, k in f if k in (None, 'Traps', 'Crystals') or any(e.matches(k) for e in es)]


ALL = {}                                     # one entry per toy id, for looking things up
for _g in GAMES:
    for _e in _LISTS[_g.key]:
        if _e.id not in ALL or _e.variant == 0:
            ALL[_e.id] = _e
        if _e.kind == 'swap':
            ALL.setdefault(_e.bottom_id, _e)
ENTRIES = entries_for('giants')
BY_ID = ALL
SWAPPERS = [e for e in _LISTS['sf'] if e.kind == 'swap']


def swap_name(top, bottom):
    """Wash Buckler's top on Blast Zone's legs is Wash Zone."""
    if bottom is None or top.name == bottom.name:
        return top.name
    return '%s %s' % (top.top_word, bottom.bottom_word)


def half_of(toy_id):
    """(swapper entry, 'top' or 'bottom') for a Swap Force half, else (None, None)."""
    for e in SWAPPERS:
        if toy_id == e.top_id:
            return e, 'top'
        if toy_id == e.bottom_id:
            return e, 'bottom'
    return None, None


def _load_names():
    names = {}
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cemu_skylander_names.txt')
    try:
        for line in open(path, encoding='utf8'):
            i, v, n = line.rstrip('\n').split(' ', 2)
            names[(int(i), int(v, 16))] = n
    except OSError:
        pass
    return names


NAMES = _load_names()
FIXES = {'Jet Vac': 'Jet-Vac', 'Eye Brawl': 'Eye-Brawl', 'Drill Seargeant': 'Drill Sergeant', 'Dino Rang': 'Dino-Rang',
         'Wham Shell': 'Wham-Shell', ' (Nintendo Only)': '', 'Candabra': 'Cadabra', 'VVind Up': 'Wind-Up',
         'Wind Up': 'Wind-Up', 'Ka Boom': 'Ka-Boom', 'Lob Star': 'Lob-Star', 'Deja Vu': 'Déjà Vu',
         'Bushwack': 'Bushwhack', 'Pet Vac': 'Pet-Vac', 'Eye Small': 'Eye-Small'}


def figure_name(toy_id, variant):
    n = NAMES.get((toy_id, variant)) or NAMES.get((toy_id, 0)) or 'Skylander #%d' % toy_id
    for a, b in FIXES.items():
        n = n.replace(a, b)
    return n


def element_of(toy_id):
    e = ALL.get(toy_id)
    if e:
        return e.element
    return next((el for el, tid, var in TRAPS + CRYSTALS if tid == toy_id), None)


# Minis that were already out as Sidekicks, and the game they first came with: there they follow a Skylander around
SIDEKICKS = {505: 0, 514: 0, 519: 0, 526: 0, 540: 1, 541: 1, 542: 1, 543: 1}


def first_year(toy_id, variant=0):
    """The first game that can use a toy (0 Spyro's Adventure ... 5 Imaginators). It goes by the character, not the
    version: a Series 3 Spyro is still Spyro, so Spyro's Adventure takes it (tried in the real games)."""
    if toy_id in SIDEKICKS:
        return SIDEKICKS[toy_id]
    if is_crystal(toy_id):
        return 5
    if small_kind(toy_id):
        return {'trap': 3, 'vehicle': 4}[small_kind(toy_id)]
    e = ALL.get(toy_id)
    return GAME[e.game].year if e else variant >> 12


def is_crystal(toy_id):
    return 680 <= toy_id <= 689


def small_kind(toy_id):
    """'trap' or 'vehicle' for toys that go on the small portal."""
    if 210 <= toy_id <= 220:
        return 'trap'
    if 3220 <= toy_id <= 3241:
        return 'vehicle'
    return None


def is_character(toy_id):
    """Characters become players; magic items, adventure packs, traps, vehicles and trophies don't."""
    return not (200 <= toy_id < 400 or 3200 <= toy_id < 3400 or 3500 <= toy_id < 3600)
