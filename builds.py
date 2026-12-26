"""The usual builds of every champion, per role. This is the starting point for all item suggestions.

Counted by this app in 1,799 real ranked games of Master, Grandmaster and Challenger players in EU West on patch 26.24 (16.24
in Riot's data), up to 26 December 2026. The games were read from Riot's official API. The list says what players usually build,
not what is best in your match: item_logic.py changes it for the enemies and for how your lane goes.
The more real ranked games of a champion the app has read by itself (real_games.py), the less this list counts.

Each line:  champion | role | games in this role | first item > second > third ... | boots | main rune
The first line of a role is the usual build. The others begin with another item that at least every fifth player builds first.
With fewer than 12 games in a role, the champion's games in other roles count a little as well.
Boots are left empty when players do not agree, mostly because they depend on the enemies.
Count again after a big patch.
"""

PATCH = "26.24"  # The patch of these games.

ITEMS = {
    "Abyssal Mask": 8020, "Actualizer": 2522, "Archangel's Staff": 3003, "Ardent Censer": 3504, "Axiom Arc": 6696,
    "Bandlepipes": 2524, "Banshee's Veil": 3102, "Bastionbreaker": 2520, "Black Cleaver": 3071,
    "Blackfire Torch": 2503, "Blade of The Ruined King": 3153, "Bloodletter's Curse": 8010, "Bloodthirster": 3072,
    "Chempunk Chainsword": 6609, "Cosmic Drive": 4629, "Cryptbloom": 3137, "Dawncore": 6621, "Dead Man's Plate": 3742,
    "Death's Dance": 6333, "Dusk and Dawn": 2510, "Echoes of Helia": 6620, "Eclipse": 6692, "Edge of Night": 3814,
    "Endless Hunger": 2517, "Essence Reaver": 3508, "Experimental Hexplate": 3073, "Fiendhunter Bolts": 2512,
    "Force of Nature": 4401, "Frozen Heart": 3110, "Guardian Angel": 3026, "Guinsoo's Rageblade": 3124,
    "Heartsteel": 3084, "Hexoptics C44": 2523, "Hextech Gunblade": 3146, "Hextech Rocketbelt": 3152,
    "Hollow Radiance": 6664, "Horizon Focus": 4628, "Hubris": 6697, "Hullbreaker": 3181, "Iceborn Gauntlet": 6662,
    "Immortal Shieldbow": 6673, "Imperial Mandate": 4005, "Infinity Edge": 3031, "Jak'Sho, The Protean": 6665,
    "Kaenic Rookern": 2504, "Knight's Vow": 3109, "Kraken Slayer": 6672, "Liandry's Torment": 6653, "Lich Bane": 3100,
    "Locket of the Iron Solari": 3190, "Lord Dominik's Regards": 3036, "Luden's Echo": 6655, "Malignance": 3118,
    "Manamune": 3004, "Maw of Malmortius": 3156, "Mikael's Blessing": 3222, "Moonstone Renewer": 6617,
    "Morellonomicon": 3165, "Mortal Reminder": 3033, "Nashor's Tooth": 3115, "Navori Flickerblade": 6675,
    "Overlord's Bloodmail": 2501, "Phantom Dancer": 3046, "Profane Hydra": 6698, "Protoplasm Harness": 2525,
    "Rabadon's Deathcap": 3089, "Randuin's Omen": 3143, "Rapid Firecannon": 3094, "Ravenous Hydra": 3074,
    "Redemption": 3107, "Riftmaker": 4633, "Rod of Ages": 6657, "Runaan's Hurricane": 3085,
    "Rylai's Crystal Scepter": 3116, "Serpent's Fang": 6695, "Serylda's Grudge": 6694, "Shadowflame": 4645,
    "Shurelya's Battlesong": 2065, "Spear of Shojin": 3161, "Spirit Visage": 3065, "Staff of Flowing Water": 6616,
    "Statikk Shiv": 3087, "Sterak's Gage": 3053, "Stormrazor": 3095, "Stormsurge": 4646, "Stridebreaker": 6631,
    "Sundered Sky": 6610, "Sunfire Aegis": 3068, "Terminus": 3302, "The Collector": 6676, "Thornmail": 3075,
    "Titanic Hydra": 3748, "Trinity Force": 3078, "Umbral Glaive": 3179, "Unending Despair": 2502, "Void Staff": 3135,
    "Voltaic Cyclosword": 6699, "Warmog's Armor": 3083, "Whispering Circlet": 2526, "Winter's Approach": 3119,
    "Wit's End": 3091, "Youmuu's Ghostblade": 3142, "Yun Tal Wildarrows": 3032, "Zeke's Convergence": 3050,
    "Zhonya's Hourglass": 3157,
}
BOOTS = {"Berserker's": 3006, "Gluttonous": 3008, "Swiftness": 3009, "Sorcerer's": 3020, "Ionian": 3158, "none": 0}

COUNTED = """
Aatrox | Top | 80 | Eclipse > Sundered Sky > Death's Dance > Serylda's Grudge |  | Conqueror
Aatrox | Top | 80 | Spear of Shojin > Sundered Sky > Endless Hunger |  | Conqueror
Aatrox | Jungle | 21 | Hubris > Sundered Sky > Death's Dance > Maw of Malmortius |  | Conqueror
Ahri | Mid | 205 | Malignance > Lich Bane > Zhonya's Hourglass > Rabadon's Deathcap | Ionian | Electrocute
Ahri | Mid | 205 | Blackfire Torch > Lich Bane > Zhonya's Hourglass > Rabadon's Deathcap | Ionian | Electrocute
Akali | Mid | 104 | Hextech Gunblade > Shadowflame > Zhonya's Hourglass > Rabadon's Deathcap | Sorcerer's | Electrocute
Akali | Top | 46 | Hextech Gunblade > Shadowflame > Zhonya's Hourglass > Rabadon's Deathcap | Sorcerer's | Electrocute
Akshan | Mid | 85 | The Collector > Infinity Edge > Lord Dominik's Regards > Rapid Firecannon | Gluttonous | Press the Attack
Akshan | Mid | 85 | Kraken Slayer > The Collector > Lord Dominik's Regards > Infinity Edge | Gluttonous | Press the Attack
Alistar | Support | 193 | Zeke's Convergence > Knight's Vow > Locket of the Iron Solari | Swiftness | Aftershock
Alistar | Support | 193 | Locket of the Iron Solari > Knight's Vow > Zeke's Convergence | Swiftness | Aftershock
Ambessa | Top | 108 | Eclipse > Black Cleaver > Death's Dance > Voltaic Cyclosword |  | 
Ambessa | Jungle | 32 | Hubris > Voltaic Cyclosword > Death's Dance > Endless Hunger |  | Conqueror
Ambessa | Jungle | 32 | Profane Hydra > Death's Dance > Endless Hunger > Maw of Malmortius |  | Conqueror
Amumu | Jungle | 7 | Liandry's Torment > Sunfire Aegis > Abyssal Mask |  | Conqueror
Amumu | Support | 17 | Zeke's Convergence > Locket of the Iron Solari |  | Aftershock
Anivia | Mid | 66 | Rod of Ages > Malignance > Zhonya's Hourglass > Liandry's Torment |  | Electrocute
Anivia | Top | 24 | Rod of Ages > Malignance > Zhonya's Hourglass > Rabadon's Deathcap | Swiftness | Deathfire Touch
Annie | Mid | 52 | Malignance > Hextech Rocketbelt > Shadowflame > Zhonya's Hourglass | Sorcerer's | Electrocute
Aphelios | Bot | 77 | Stormrazor > Infinity Edge > Lord Dominik's Regards > Immortal Shieldbow | Gluttonous | Press the Attack
Aphelios | Bot | 77 | The Collector > Infinity Edge > Lord Dominik's Regards > Immortal Shieldbow | Gluttonous | Press the Attack
Ashe | Bot | 64 | Hexoptics C44 > Phantom Dancer > Infinity Edge > Lord Dominik's Regards | Berserker's | Lethal Tempo
Ashe | Support | 5 | Hexoptics C44 > Phantom Dancer > Infinity Edge > Lord Dominik's Regards | Ionian | Lethal Tempo
AurelionSol | Bot | 67 | Rylai's Crystal Scepter > Liandry's Torment > Zhonya's Hourglass > Bloodletter's Curse | Sorcerer's | Deathfire Touch
AurelionSol | Bot | 67 | Blackfire Torch > Rylai's Crystal Scepter > Liandry's Torment > Zhonya's Hourglass | Sorcerer's | Deathfire Touch
AurelionSol | Mid | 24 | Rylai's Crystal Scepter > Liandry's Torment > Zhonya's Hourglass > Bloodletter's Curse | Sorcerer's | Deathfire Touch
AurelionSol | Mid | 24 | Blackfire Torch > Rylai's Crystal Scepter > Liandry's Torment | Sorcerer's | Deathfire Touch
Aurora | Mid | 92 | Stormsurge > Shadowflame > Rabadon's Deathcap > Void Staff | Sorcerer's | Electrocute
Aurora | Top | 35 | Stormsurge > Shadowflame > Rabadon's Deathcap | Sorcerer's | Electrocute
Aurora | Top | 35 | Luden's Echo > Shadowflame > Rabadon's Deathcap | Sorcerer's | Electrocute
Azir | Mid | 45 | Nashor's Tooth > Shadowflame > Zhonya's Hourglass > Rabadon's Deathcap | Sorcerer's | Press the Attack
Azir | Top | 15 | Nashor's Tooth > Shadowflame > Rabadon's Deathcap > Zhonya's Hourglass | Sorcerer's | Press the Attack
Bard | Support | 119 | Dead Man's Plate > Liandry's Torment > Locket of the Iron Solari | Swiftness | Electrocute
Bard | Support | 119 | Locket of the Iron Solari > Dead Man's Plate > Redemption | Swiftness | Electrocute
Belveth | Jungle | 47 | Kraken Slayer > Blade of The Ruined King > Death's Dance > Terminus |  | Lethal Tempo
Blitzcrank | Support | 99 | Locket of the Iron Solari > Zeke's Convergence > Knight's Vow | Swiftness | Glacial Augment
Brand | Support | 12 | Rylai's Crystal Scepter > Liandry's Torment > Zhonya's Hourglass | Sorcerer's | Deathfire Touch
Brand | Bot | 6 | Rylai's Crystal Scepter > Liandry's Torment > Zhonya's Hourglass > Hextech Rocketbelt | Sorcerer's | Deathfire Touch
Brand | Bot | 6 | Blackfire Torch > Liandry's Torment > Rylai's Crystal Scepter > Zhonya's Hourglass | Sorcerer's | Deathfire Touch
Brand | Mid | 4 | Rylai's Crystal Scepter > Liandry's Torment > Zhonya's Hourglass | Sorcerer's | Deathfire Touch
Brand | Mid | 4 | Liandry's Torment > Rylai's Crystal Scepter > Zhonya's Hourglass | Sorcerer's | Deathfire Touch
Braum | Support | 98 | Locket of the Iron Solari > Knight's Vow > Mikael's Blessing |  | Guardian
Braum | Support | 98 | Knight's Vow > Locket of the Iron Solari > Bandlepipes |  | Guardian
Briar | Jungle | 26 | The Collector > Titanic Hydra > Death's Dance |  | Press the Attack
Briar | Jungle | 26 | Titanic Hydra > Black Cleaver > Death's Dance > Endless Hunger |  | Press the Attack
Caitlyn | Bot | 94 | Hexoptics C44 > Infinity Edge > Lord Dominik's Regards > Rapid Firecannon | Berserker's | Lethal Tempo
Camille | Top | 130 | Trinity Force > Ravenous Hydra > Death's Dance > Sterak's Gage |  | Grasp of the Undying
Camille | Support | 20 | Experimental Hexplate > Zeke's Convergence > Sterak's Gage |  | Hail of Blades
Camille | Support | 20 | Eclipse > Experimental Hexplate > Sterak's Gage |  | Hail of Blades
Cassiopeia | Mid | 46 | Rod of Ages > Archangel's Staff > Rylai's Crystal Scepter > Zhonya's Hourglass | Swiftness | Deathfire Touch
Cassiopeia | Top | 19 | Rod of Ages > Archangel's Staff > Rylai's Crystal Scepter > Liandry's Torment | Swiftness | Deathfire Touch
Cassiopeia | Bot | 10 | Archangel's Staff > Rylai's Crystal Scepter > Liandry's Torment > Bloodletter's Curse |  | Deathfire Touch
Cassiopeia | Bot | 10 | Rod of Ages > Archangel's Staff > Rylai's Crystal Scepter > Liandry's Torment |  | Deathfire Touch
Cassiopeia | Bot | 10 | Blackfire Torch > Bloodletter's Curse > Zhonya's Hourglass > Kaenic Rookern |  | Deathfire Touch
Chogath | Jungle | 58 | Hextech Rocketbelt > Dead Man's Plate > Force of Nature > Jak'Sho, The Protean | Swiftness | Hail of Blades
Chogath | Jungle | 58 | Heartsteel > Dead Man's Plate > Force of Nature > Unending Despair | Swiftness | Hail of Blades
Chogath | Top | 44 | Hextech Rocketbelt > Riftmaker > Dead Man's Plate > Force of Nature |  | Hail of Blades
Chogath | Top | 44 | Heartsteel > Unending Despair > Kaenic Rookern > Randuin's Omen |  | Hail of Blades
Corki | Bot | 237 | Essence Reaver > The Collector > Infinity Edge > Lord Dominik's Regards |  | Conqueror
Corki | Bot | 237 | Trinity Force > Manamune > Lord Dominik's Regards > Infinity Edge |  | Conqueror
Darius | Top | 105 | Youmuu's Ghostblade > Dead Man's Plate > Death's Dance > Sterak's Gage |  | Stormraider's Surge
Darius | Top | 105 | Stridebreaker > Sterak's Gage > Death's Dance > Dead Man's Plate |  | Stormraider's Surge
Darius | Jungle | 14 | Youmuu's Ghostblade > Dead Man's Plate > Death's Dance > Randuin's Omen |  | Stormraider's Surge
Diana | Jungle | 59 | Dusk and Dawn > Riftmaker > Zhonya's Hourglass > Hextech Rocketbelt |  | Conqueror
Diana | Mid | 38 | Stormsurge > Shadowflame > Zhonya's Hourglass > Rabadon's Deathcap | Sorcerer's | Electrocute
Diana | Mid | 38 | Lich Bane > Shadowflame > Zhonya's Hourglass > Rabadon's Deathcap | Sorcerer's | Electrocute
Draven | Bot | 83 | Bloodthirster > Hexoptics C44 > Infinity Edge > Lord Dominik's Regards |  | Lethal Tempo
DrMundo | Top | 64 | Warmog's Armor > Heartsteel > Spirit Visage > Titanic Hydra | Swiftness | Grasp of the Undying
DrMundo | Top | 64 | Heartsteel > Warmog's Armor > Titanic Hydra > Spirit Visage | Swiftness | Grasp of the Undying
DrMundo | Jungle | 24 | Heartsteel > Dead Man's Plate > Spirit Visage | Swiftness | Fleet Footwork
Ekko | Mid | 107 | Dusk and Dawn > Shadowflame > Rabadon's Deathcap > Void Staff | Sorcerer's | Hail of Blades
Ekko | Mid | 107 | Stormsurge > Dusk and Dawn > Rabadon's Deathcap > Void Staff | Sorcerer's | Hail of Blades
Ekko | Jungle | 103 | Nashor's Tooth > Dusk and Dawn > Rabadon's Deathcap > Zhonya's Hourglass | Sorcerer's | Dark Harvest
Ekko | Jungle | 103 | Dusk and Dawn > Shadowflame > Rabadon's Deathcap > Void Staff | Sorcerer's | Dark Harvest
Elise | Jungle | 80 | Lich Bane > Shadowflame > Rabadon's Deathcap > Zhonya's Hourglass | Sorcerer's | Stormraider's Surge
Elise | Jungle | 80 | Stormsurge > Shadowflame > Rabadon's Deathcap > Void Staff | Sorcerer's | Stormraider's Surge
Elise | Support | 31 | Stormsurge > Shadowflame > Zhonya's Hourglass | Sorcerer's | Electrocute
Evelynn | Jungle | 46 | Lich Bane > Rabadon's Deathcap > Shadowflame > Void Staff | Sorcerer's | Electrocute
Ezreal | Bot | 251 | Trinity Force > Manamune > Endless Hunger > Spear of Shojin | Ionian | Lethal Tempo
Ezreal | Mid | 52 | Hextech Gunblade > Lich Bane > Stormsurge > Rabadon's Deathcap | Sorcerer's | Electrocute
Fiddlesticks | Jungle | 38 | Hextech Rocketbelt > Shadowflame > Zhonya's Hourglass > Banshee's Veil | Sorcerer's | Electrocute
Fiddlesticks | Jungle | 38 | Malignance > Zhonya's Hourglass > Stormsurge | Sorcerer's | Electrocute
Fiddlesticks | Support | 9 | Hextech Rocketbelt > Shadowflame > Zhonya's Hourglass > Banshee's Veil |  | Arcane Comet
Fiddlesticks | Support | 9 | Dead Man's Plate > Bandlepipes |  | Arcane Comet
Fiddlesticks | Support | 9 | Imperial Mandate > Bloodletter's Curse > Abyssal Mask |  | Arcane Comet
Fiddlesticks | Top | 7 | Malignance > Zhonya's Hourglass > Rabadon's Deathcap | Sorcerer's | Arcane Comet
Fiora | Top | 89 | Ravenous Hydra > Trinity Force > Death's Dance > Endless Hunger |  | Hail of Blades
Fizz | Mid | 44 | Lich Bane > Zhonya's Hourglass > Rabadon's Deathcap > Shadowflame | Sorcerer's | Electrocute
Fizz | Jungle | 14 | Dusk and Dawn > Zhonya's Hourglass > Nashor's Tooth | Sorcerer's | Press the Attack
Galio | Mid | 71 | Hextech Rocketbelt > Imperial Mandate > Zhonya's Hourglass |  | Stormraider's Surge
Galio | Mid | 71 | Hollow Radiance > Imperial Mandate > Zhonya's Hourglass |  | Stormraider's Surge
Galio | Support | 26 | Locket of the Iron Solari > Imperial Mandate > Knight's Vow |  | Aftershock
Gangplank | Top | 72 | Essence Reaver > Immortal Shieldbow > Infinity Edge > Lord Dominik's Regards |  | Deathfire Touch
Garen | Top | 93 | Stridebreaker > Youmuu's Ghostblade > Phantom Dancer > Dead Man's Plate | Berserker's | Stormraider's Surge
Gnar | Top | 78 | Trinity Force > Black Cleaver > Sterak's Gage > Wit's End |  | Fleet Footwork
Gragas | Top | 58 | Lich Bane > Shadowflame > Rabadon's Deathcap > Zhonya's Hourglass | Ionian | Stormraider's Surge
Gragas | Top | 58 | Hextech Rocketbelt > Lich Bane > Imperial Mandate > Abyssal Mask | Ionian | Stormraider's Surge
Gragas | Mid | 20 | Lich Bane > Shadowflame | Sorcerer's | Stormraider's Surge
Gragas | Mid | 20 | Luden's Echo > Hextech Rocketbelt > Cosmic Drive | Sorcerer's | Stormraider's Surge
Gragas | Jungle | 9 | Lich Bane > Shadowflame > Rabadon's Deathcap > Zhonya's Hourglass | Sorcerer's | Stormraider's Surge
Graves | Jungle | 144 | Umbral Glaive > The Collector > Lord Dominik's Regards > Immortal Shieldbow |  | Fleet Footwork
Graves | Jungle | 144 | Youmuu's Ghostblade > The Collector > Lord Dominik's Regards > Immortal Shieldbow |  | Fleet Footwork
Gwen | Top | 68 | Dusk and Dawn > Shadowflame > Rabadon's Deathcap > Void Staff |  | Conqueror
Gwen | Jungle | 11 | Dusk and Dawn > Shadowflame > Rabadon's Deathcap > Void Staff | Sorcerer's | Conqueror
Gwen | Mid | 21 | Dusk and Dawn > Shadowflame > Rabadon's Deathcap > Void Staff | Sorcerer's | First Strike
Hecarim | Jungle | 115 | Spear of Shojin > Death's Dance > Endless Hunger > Maw of Malmortius | Ionian | Stormraider's Surge
Hecarim | Jungle | 115 | Black Cleaver > Death's Dance > Endless Hunger > Maw of Malmortius | Ionian | Stormraider's Surge
Heimerdinger | Top | 7 | Blackfire Torch > Liandry's Torment > Rabadon's Deathcap | Sorcerer's | Conqueror
Heimerdinger | Mid | 3 | Blackfire Torch > Zhonya's Hourglass > Rabadon's Deathcap |  | Conqueror
Heimerdinger | Mid | 3 | Luden's Echo > Rabadon's Deathcap |  | Conqueror
Heimerdinger | Bot | 4 | Blackfire Torch > Shadowflame > Rylai's Crystal Scepter > Zhonya's Hourglass | Sorcerer's | Conqueror
Hwei | Mid | 70 | Blackfire Torch > Shadowflame > Rabadon's Deathcap > Zhonya's Hourglass | Sorcerer's | Arcane Comet
Hwei | Bot | 34 | Blackfire Torch > Shadowflame > Rabadon's Deathcap > Cryptbloom | Ionian | Arcane Comet
Illaoi | Top | 26 | Black Cleaver > Sterak's Gage > Death's Dance |  | Grasp of the Undying
Irelia | Top | 63 | Blade of The Ruined King > Hullbreaker > Wit's End > Death's Dance |  | Conqueror
Irelia | Mid | 29 | Blade of The Ruined King > Kraken Slayer > Death's Dance > Wit's End |  | Conqueror
Ivern | Jungle | 35 | Redemption > Moonstone Renewer > Dawncore > Staff of Flowing Water | Ionian | Summon Aery
Ivern | Jungle | 35 | Echoes of Helia > Staff of Flowing Water > Moonstone Renewer | Ionian | Summon Aery
Ivern | Jungle | 35 | Moonstone Renewer > Redemption > Staff of Flowing Water | Ionian | Summon Aery
Ivern | Top | 9 | Malignance > Imperial Mandate > Zhonya's Hourglass > Nashor's Tooth | Ionian | Summon Aery
Ivern | Top | 9 | Nashor's Tooth > Malignance > Imperial Mandate | Ionian | Summon Aery
Ivern | Support | 5 | Moonstone Renewer > Ardent Censer > Redemption | Ionian | Summon Aery
Ivern | Support | 5 | Redemption > Moonstone Renewer > Dawncore > Staff of Flowing Water | Ionian | Summon Aery
Ivern | Support | 5 | Echoes of Helia > Moonstone Renewer > Ardent Censer | Ionian | Summon Aery
Janna | Support | 233 | Moonstone Renewer > Redemption > Dawncore > Shurelya's Battlesong | Swiftness | Summon Aery
JarvanIV | Jungle | 212 | Profane Hydra > Axiom Arc > Death's Dance > Endless Hunger |  | Conqueror
JarvanIV | Jungle | 212 | Black Cleaver > Death's Dance > Guardian Angel > Maw of Malmortius |  | Conqueror
JarvanIV | Jungle | 212 | Eclipse > Black Cleaver > Death's Dance > Guardian Angel |  | Conqueror
Jax | Top | 88 | Trinity Force > Sundered Sky > Zhonya's Hourglass > Death's Dance |  | Lethal Tempo
Jax | Top | 88 | Dusk and Dawn > Riftmaker > Zhonya's Hourglass |  | Lethal Tempo
Jax | Jungle | 4 | Trinity Force > Sundered Sky > Spear of Shojin > Zhonya's Hourglass |  | Lethal Tempo
Jax | Jungle | 4 | Dusk and Dawn > Zhonya's Hourglass > Hextech Gunblade > Nashor's Tooth |  | Lethal Tempo
Jayce | Top | 126 | Youmuu's Ghostblade > Manamune > Voltaic Cyclosword > Serylda's Grudge |  | Stormraider's Surge
Jayce | Top | 126 | Eclipse > Manamune > Serylda's Grudge > Edge of Night |  | Stormraider's Surge
Jayce | Jungle | 51 | Voltaic Cyclosword > Bastionbreaker > Edge of Night > Lord Dominik's Regards | Ionian | First Strike
Jayce | Mid | 23 | Youmuu's Ghostblade > Manamune > Voltaic Cyclosword > Serpent's Fang |  | Stormraider's Surge
Jayce | Mid | 23 | Voltaic Cyclosword > Manamune > Serylda's Grudge > Youmuu's Ghostblade |  | Stormraider's Surge
Jhin | Bot | 299 | Youmuu's Ghostblade > Stormrazor > Rapid Firecannon > Lord Dominik's Regards | Swiftness | Fleet Footwork
Jhin | Bot | 299 | Hubris > Phantom Dancer > Infinity Edge > Lord Dominik's Regards | Swiftness | Fleet Footwork
Jhin | Bot | 299 | The Collector > Infinity Edge > Lord Dominik's Regards > Rapid Firecannon | Swiftness | Fleet Footwork
Jinx | Bot | 109 | Hexoptics C44 > Runaan's Hurricane > Infinity Edge > Lord Dominik's Regards | Berserker's | Lethal Tempo
Jinx | Bot | 109 | Yun Tal Wildarrows > Runaan's Hurricane > Infinity Edge > Lord Dominik's Regards | Berserker's | Lethal Tempo
Kaisa | Bot | 203 | Kraken Slayer > Guinsoo's Rageblade > Terminus > Zhonya's Hourglass | Berserker's | Lethal Tempo
Kalista | Bot | 125 | Statikk Shiv > Guinsoo's Rageblade > Terminus > Jak'Sho, The Protean | Gluttonous | Lethal Tempo
Karma | Support | 166 | Echoes of Helia > Moonstone Renewer > Redemption > Shurelya's Battlesong | Ionian | Summon Aery
Karma | Support | 166 | Moonstone Renewer > Redemption > Mikael's Blessing | Ionian | Summon Aery
Karthus | Jungle | 47 | Blackfire Torch > Shadowflame > Rabadon's Deathcap > Void Staff | Sorcerer's | Deathfire Touch
Karthus | Bot | 36 | Blackfire Torch > Shadowflame > Stormsurge > Rabadon's Deathcap | Sorcerer's | Deathfire Touch
Kassadin | Mid | 90 | Malignance > Archangel's Staff > Zhonya's Hourglass > Rabadon's Deathcap | Sorcerer's | Electrocute
Kassadin | Mid | 90 | Rod of Ages > Archangel's Staff > Malignance > Zhonya's Hourglass | Sorcerer's | Electrocute
Katarina | Mid | 74 | Lich Bane > Shadowflame > Zhonya's Hourglass > Rabadon's Deathcap | Sorcerer's | Conqueror
Katarina | Mid | 74 | Kraken Slayer > Terminus > Death's Dance > Experimental Hexplate | Sorcerer's | Conqueror
Katarina | Bot | 18 | Kraken Slayer > Terminus > Death's Dance > Experimental Hexplate |  | Conqueror
Kayle | Top | 31 | Nashor's Tooth > Dusk and Dawn > Rabadon's Deathcap | Swiftness | Press the Attack
Kayle | Mid | 18 | Nashor's Tooth > Dusk and Dawn > Rabadon's Deathcap > Zhonya's Hourglass | Swiftness | Press the Attack
Kayn | Jungle | 62 | Voltaic Cyclosword > Bastionbreaker > Lord Dominik's Regards > Edge of Night | Ionian | Dark Harvest
Kayn | Jungle | 62 | Hubris > Voltaic Cyclosword > Edge of Night > Lord Dominik's Regards | Ionian | Dark Harvest
Kennen | Top | 66 | Yun Tal Wildarrows > Runaan's Hurricane > Infinity Edge > Lord Dominik's Regards |  | Lethal Tempo
Kennen | Top | 66 | Hextech Rocketbelt > Shadowflame > Rabadon's Deathcap |  | Lethal Tempo
Kennen | Bot | 37 | Yun Tal Wildarrows > Runaan's Hurricane > Infinity Edge > Lord Dominik's Regards | Gluttonous | Lethal Tempo
Kennen | Mid | 10 | Yun Tal Wildarrows > Runaan's Hurricane > Infinity Edge > Lord Dominik's Regards | Sorcerer's | Electrocute
Kennen | Mid | 10 | Hextech Rocketbelt > Shadowflame > Rabadon's Deathcap > Void Staff | Sorcerer's | Electrocute
Khazix | Jungle | 144 | Umbral Glaive > Voltaic Cyclosword > Edge of Night > Serylda's Grudge | Ionian | Stormraider's Surge
Kindred | Jungle | 46 | Trinity Force > The Collector > Lord Dominik's Regards > Infinity Edge |  | Press the Attack
Kindred | Jungle | 46 | Kraken Slayer > The Collector > Lord Dominik's Regards > Infinity Edge |  | Press the Attack
Kled | Top | 46 | Titanic Hydra > Black Cleaver > Overlord's Bloodmail |  | Conqueror
Kled | Mid | 6 | Titanic Hydra > Black Cleaver > Overlord's Bloodmail |  | Conqueror
Kled | Mid | 6 | Profane Hydra > Lord Dominik's Regards > Immortal Shieldbow > Bastionbreaker |  | Conqueror
KogMaw | Bot | 45 | Guinsoo's Rageblade > Navori Flickerblade > Terminus > Jak'Sho, The Protean |  | Lethal Tempo
KogMaw | Bot | 45 | Dusk and Dawn > Shadowflame > Rabadon's Deathcap |  | Lethal Tempo
KogMaw | Mid | 32 | Dusk and Dawn > Shadowflame > Rabadon's Deathcap > Void Staff | Sorcerer's | Stormraider's Surge
KSante | Top | 68 | Iceborn Gauntlet > Jak'Sho, The Protean > Spirit Visage > Kaenic Rookern |  | Aftershock
Leblanc | Mid | 64 | Luden's Echo > Shadowflame > Rabadon's Deathcap > Zhonya's Hourglass | Sorcerer's | Electrocute
Leblanc | Support | 17 | Luden's Echo > Zhonya's Hourglass | Sorcerer's | Electrocute
Leblanc | Support | 17 | Stormsurge > Shadowflame | Sorcerer's | Electrocute
LeeSin | Jungle | 169 | Eclipse > Black Cleaver > Death's Dance > Guardian Angel |  | Conqueror
Leona | Support | 136 | Locket of the Iron Solari > Knight's Vow > Kaenic Rookern > Thornmail |  | Aftershock
Leona | Support | 136 | Knight's Vow > Locket of the Iron Solari > Thornmail |  | Aftershock
Lillia | Jungle | 91 | Liandry's Torment > Riftmaker > Zhonya's Hourglass > Rabadon's Deathcap |  | Conqueror
Lissandra | Mid | 61 | Malignance > Shadowflame > Zhonya's Hourglass > Rabadon's Deathcap | Sorcerer's | Electrocute
Locke | Mid | 119 | Lich Bane > Shadowflame > Rabadon's Deathcap > Zhonya's Hourglass | Sorcerer's | Electrocute
Locke | Jungle | 28 | Lich Bane > Shadowflame > Zhonya's Hourglass > Rabadon's Deathcap | Sorcerer's | Dark Harvest
Lucian | Bot | 93 | Essence Reaver > Navori Flickerblade > Infinity Edge > Lord Dominik's Regards |  | Press the Attack
Lulu | Support | 224 | Ardent Censer > Mikael's Blessing > Knight's Vow > Shurelya's Battlesong | Ionian | Summon Aery
Lux | Support | 41 | Luden's Echo > Stormsurge > Zhonya's Hourglass | Sorcerer's | Arcane Comet
Lux | Support | 41 | Shurelya's Battlesong > Imperial Mandate > Horizon Focus | Sorcerer's | Arcane Comet
Lux | Support | 41 | Malignance > Stormsurge | Sorcerer's | Arcane Comet
Lux | Mid | 30 | Luden's Echo > Stormsurge > Rabadon's Deathcap | Sorcerer's | Arcane Comet
Lux | Mid | 30 | Malignance > Stormsurge > Shadowflame > Rabadon's Deathcap | Sorcerer's | Arcane Comet
Lux | Bot | 23 | Malignance > Stormsurge > Shadowflame > Rabadon's Deathcap | Sorcerer's | Arcane Comet
Lux | Bot | 23 | Luden's Echo > Stormsurge > Zhonya's Hourglass | Sorcerer's | Arcane Comet
Malphite | Top | 127 | Sunfire Aegis > Thornmail > Frozen Heart > Randuin's Omen |  | Arcane Comet
Malphite | Top | 127 | Malignance > Stormsurge > Shadowflame > Rabadon's Deathcap |  | Arcane Comet
Malphite | Jungle | 12 | Dusk and Dawn > Zeke's Convergence > Kaenic Rookern > Jak'Sho, The Protean |  | Press the Attack
Malzahar | Mid | 27 | Blackfire Torch > Liandry's Torment > Shadowflame > Rabadon's Deathcap | Sorcerer's | Deathfire Touch
Maokai | Support | 19 | Locket of the Iron Solari > Knight's Vow | Swiftness | Aftershock
Maokai | Top | 4 | Sunfire Aegis > Spirit Visage > Abyssal Mask |  | Grasp of the Undying
Maokai | Top | 4 | Unending Despair > Winter's Approach |  | Grasp of the Undying
Maokai | Jungle | 8 | Liandry's Torment > Unending Despair > Spirit Visage > Jak'Sho, The Protean | Ionian | Aftershock
Maokai | Jungle | 8 | Sunfire Aegis > Spirit Visage > Randuin's Omen > Jak'Sho, The Protean | Ionian | Aftershock
MasterYi | Jungle | 44 | Kraken Slayer > Guinsoo's Rageblade > Experimental Hexplate > Death's Dance |  | Lethal Tempo
Mel | Mid | 27 | Blackfire Torch > Shadowflame > Rabadon's Deathcap > Zhonya's Hourglass | Sorcerer's | Arcane Comet
Mel | Mid | 27 | Luden's Echo > Shadowflame > Rabadon's Deathcap > Cryptbloom | Sorcerer's | Arcane Comet
Mel | Bot | 39 | Blackfire Torch > Shadowflame > Rabadon's Deathcap > Cryptbloom | Ionian | Arcane Comet
Mel | Bot | 39 | Archangel's Staff > Cosmic Drive > Cryptbloom | Ionian | Arcane Comet
Milio | Support | 74 | Echoes of Helia > Moonstone Renewer > Knight's Vow | Ionian | Summon Aery
Milio | Support | 74 | Moonstone Renewer > Ardent Censer > Redemption | Ionian | Summon Aery
MissFortune | Bot | 59 | Bloodthirster > The Collector > Infinity Edge > Lord Dominik's Regards |  | Press the Attack
MonkeyKing | Jungle | 68 | Trinity Force > Black Cleaver > Death's Dance > Guardian Angel |  | Conqueror
MonkeyKing | Top | 6 | Trinity Force > Black Cleaver > Death's Dance > Guardian Angel |  | Conqueror
Mordekaiser | Top | 36 | Rylai's Crystal Scepter > Riftmaker |  | Conqueror
Mordekaiser | Top | 36 | Riftmaker > Dusk and Dawn |  | Conqueror
Mordekaiser | Top | 36 | Dusk and Dawn > Riftmaker |  | Conqueror
Morgana | Support | 17 | Imperial Mandate | Ionian | Arcane Comet
Morgana | Jungle | 6 | Liandry's Torment > Bloodletter's Curse > Rabadon's Deathcap > Shadowflame | Sorcerer's | Arcane Comet
Morgana | Jungle | 6 | Blackfire Torch > Liandry's Torment > Zhonya's Hourglass > Bloodletter's Curse | Sorcerer's | Arcane Comet
Naafiri | Jungle | 69 | Voltaic Cyclosword > Black Cleaver > Death's Dance > Endless Hunger |  | Conqueror
Naafiri | Mid | 8 | Voltaic Cyclosword > Black Cleaver > Death's Dance > Endless Hunger | Gluttonous | Conqueror
Nami | Support | 282 | Echoes of Helia > Moonstone Renewer > Redemption > Staff of Flowing Water | Ionian | Summon Aery
Nasus | Top | 36 | Trinity Force > Frozen Heart > Spirit Visage > Bandlepipes | Ionian | Fleet Footwork
Nasus | Mid | 8 | Trinity Force > Frozen Heart > Maw of Malmortius > Spirit Visage | Ionian | Fleet Footwork
Nasus | Mid | 8 | Iceborn Gauntlet > Randuin's Omen > Winter's Approach | Ionian | Fleet Footwork
Nautilus | Support | 227 | Locket of the Iron Solari > Knight's Vow > Protoplasm Harness |  | Aftershock
Nautilus | Support | 227 | Knight's Vow > Locket of the Iron Solari > Bandlepipes |  | Aftershock
Neeko | Support | 49 | Hextech Rocketbelt > Frozen Heart > Abyssal Mask | Ionian | Arcane Comet
Neeko | Bot | 19 | Guinsoo's Rageblade > Kraken Slayer > Terminus > Jak'Sho, The Protean | Gluttonous | Lethal Tempo
Neeko | Mid | 15 | Hextech Rocketbelt > Stormsurge > Shadowflame | Sorcerer's | Arcane Comet
Nidalee | Jungle | 90 | Lich Bane > Hextech Rocketbelt > Zhonya's Hourglass > Rabadon's Deathcap | Sorcerer's | Dark Harvest
Nilah | Bot | 22 | The Collector > Infinity Edge > Immortal Shieldbow > Lord Dominik's Regards |  | Conqueror
Nilah | Bot | 22 | Yun Tal Wildarrows > Infinity Edge |  | Conqueror
Nocturne | Jungle | 55 | Experimental Hexplate > Stridebreaker > Guardian Angel > Black Cleaver |  | Conqueror
Nunu | Jungle | 49 | Liandry's Torment > Dead Man's Plate > Kaenic Rookern > Knight's Vow |  | Stormraider's Surge
Nunu | Mid | 10 | Stormsurge > Hextech Rocketbelt > Shadowflame | Sorcerer's | Electrocute
Nunu | Mid | 10 | Hextech Rocketbelt > Randuin's Omen > Shadowflame | Sorcerer's | Electrocute
Nunu | Mid | 10 | Liandry's Torment > Dead Man's Plate > Hextech Rocketbelt > Knight's Vow | Sorcerer's | Electrocute
Olaf | Top | 83 | Ravenous Hydra > Death's Dance > Fiendhunter Bolts > Lord Dominik's Regards |  | Conqueror
Olaf | Top | 83 | Stridebreaker > Experimental Hexplate > Death's Dance > Sterak's Gage |  | Conqueror
Olaf | Top | 83 | Experimental Hexplate > Stridebreaker > Death's Dance > Sterak's Gage |  | Conqueror
Orianna | Mid | 114 | Blackfire Torch > Shadowflame > Rabadon's Deathcap > Hextech Rocketbelt | Ionian | Stormraider's Surge
Orianna | Mid | 114 | Luden's Echo > Stormsurge > Zhonya's Hourglass > Rabadon's Deathcap | Ionian | Stormraider's Surge
Ornn | Top | 119 | Sunfire Aegis > Thornmail > Kaenic Rookern > Frozen Heart |  | Grasp of the Undying
Pantheon | Top | 60 | Eclipse > Black Cleaver > Death's Dance |  | Conqueror
Pantheon | Top | 60 | Black Cleaver > Sundered Sky > Death's Dance |  | Conqueror
Pantheon | Top | 60 | Bastionbreaker > Voltaic Cyclosword > Lord Dominik's Regards > Edge of Night |  | Conqueror
Pantheon | Support | 51 | Umbral Glaive > Voltaic Cyclosword > Bastionbreaker |  | Press the Attack
Pantheon | Support | 51 | Black Cleaver > Sundered Sky > Eclipse |  | Press the Attack
Pantheon | Mid | 17 | Youmuu's Ghostblade > Voltaic Cyclosword > Edge of Night |  | Stormraider's Surge
Pantheon | Mid | 17 | Voltaic Cyclosword > Lord Dominik's Regards |  | Stormraider's Surge
Poppy | Support | 41 | Dead Man's Plate > Locket of the Iron Solari > Knight's Vow | Swiftness | Aftershock
Poppy | Support | 41 | Locket of the Iron Solari > Dead Man's Plate > Knight's Vow | Swiftness | Aftershock
Poppy | Top | 24 | Sunfire Aegis > Winter's Approach |  | Grasp of the Undying
Poppy | Top | 24 | Iceborn Gauntlet > Black Cleaver > Randuin's Omen |  | Grasp of the Undying
Poppy | Top | 24 | Sundered Sky > Winter's Approach |  | Grasp of the Undying
Pyke | Support | 117 | Umbral Glaive > Edge of Night > Youmuu's Ghostblade > Serpent's Fang | Swiftness | Hail of Blades
Qiyana | Jungle | 111 | Voltaic Cyclosword > Bastionbreaker > Lord Dominik's Regards > Edge of Night | Ionian | First Strike
Qiyana | Jungle | 111 | Umbral Glaive > Voltaic Cyclosword > Lord Dominik's Regards > Serpent's Fang | Ionian | First Strike
Qiyana | Mid | 49 | Profane Hydra > Voltaic Cyclosword > Bastionbreaker > Edge of Night | Ionian | Electrocute
Qiyana | Mid | 49 | Voltaic Cyclosword > Profane Hydra > Serpent's Fang | Ionian | Electrocute
Qiyana | Mid | 49 | Hubris > Profane Hydra > Lord Dominik's Regards > Serpent's Fang | Ionian | Electrocute
Quinn | Top | 20 | Profane Hydra > Lord Dominik's Regards > The Collector > Edge of Night | Swiftness | Electrocute
Quinn | Jungle | 18 | Umbral Glaive > Edge of Night > Lord Dominik's Regards > Infinity Edge | Swiftness | First Strike
Quinn | Mid | 6 | Profane Hydra > The Collector > Lord Dominik's Regards > Edge of Night | Swiftness | Electrocute
Rakan | Support | 117 | Zeke's Convergence > Knight's Vow > Locket of the Iron Solari | Ionian | Guardian
Rakan | Support | 117 | Locket of the Iron Solari > Knight's Vow > Zeke's Convergence | Ionian | Guardian
Rammus | Jungle | 14 | Thornmail > Protoplasm Harness > Kaenic Rookern |  | Aftershock
Rammus | Support | 19 | Thornmail > Protoplasm Harness > Kaenic Rookern |  | Aftershock
RekSai | Jungle | 66 | Titanic Hydra > Spear of Shojin > Death's Dance > Mortal Reminder |  | Conqueror
RekSai | Jungle | 66 | Stridebreaker > Spear of Shojin > Death's Dance > Guardian Angel |  | Conqueror
Rell | Support | 114 | Zeke's Convergence > Knight's Vow > Locket of the Iron Solari |  | Aftershock
Rell | Support | 114 | Locket of the Iron Solari > Knight's Vow > Protoplasm Harness |  | Aftershock
Renata | Support | 56 | Locket of the Iron Solari > Knight's Vow > Mikael's Blessing | Ionian | Guardian
Renata | Support | 56 | Knight's Vow > Locket of the Iron Solari > Redemption | Ionian | Guardian
Renekton | Top | 111 | Eclipse > Black Cleaver > Death's Dance > Sterak's Gage |  | Conqueror
Rengar | Jungle | 101 | Umbral Glaive > Profane Hydra > Lord Dominik's Regards > Edge of Night | Ionian | Conqueror
Riven | Top | 58 | Axiom Arc > Endless Hunger > Death's Dance > Lord Dominik's Regards | Ionian | Conqueror
Riven | Top | 58 | Death's Dance > Endless Hunger > Lord Dominik's Regards > Maw of Malmortius | Ionian | Conqueror
Riven | Mid | 47 | Axiom Arc > Endless Hunger > Death's Dance > Maw of Malmortius | Ionian | Conqueror
Rumble | Top | 47 | Liandry's Torment > Bloodletter's Curse > Zhonya's Hourglass > Rabadon's Deathcap |  | Deathfire Touch
Ryze | Mid | 78 | Rod of Ages > Archangel's Staff > Actualizer > Rabadon's Deathcap |  | Deathfire Touch
Ryze | Top | 17 | Rod of Ages > Archangel's Staff > Actualizer | Sorcerer's | Deathfire Touch
Samira | Bot | 31 | The Collector > Infinity Edge > Lord Dominik's Regards > Immortal Shieldbow |  | Conqueror
Sejuani | Jungle | 25 | Heartsteel > Unending Despair > Kaenic Rookern > Thornmail |  | Aftershock
Sejuani | Top | 8 | Heartsteel > Protoplasm Harness > Thornmail > Unending Despair |  | Grasp of the Undying
Senna | Support | 139 | Black Cleaver > Statikk Shiv > Rapid Firecannon > Chempunk Chainsword | Swiftness | Deathfire Touch
Seraphine | Support | 58 | Echoes of Helia > Whispering Circlet > Moonstone Renewer | Ionian | Summon Aery
Seraphine | Support | 58 | Rylai's Crystal Scepter > Imperial Mandate > Whispering Circlet | Ionian | Summon Aery
Seraphine | Bot | 19 | Archangel's Staff > Rylai's Crystal Scepter > Imperial Mandate | Ionian | Arcane Comet
Seraphine | Bot | 19 | Blackfire Torch > Archangel's Staff > Rylai's Crystal Scepter | Ionian | Arcane Comet
Sett | Top | 22 | Stridebreaker > Black Cleaver > Overlord's Bloodmail > Sterak's Gage |  | Conqueror
Shaco | Jungle | 72 | Blackfire Torch > Imperial Mandate > Liandry's Torment > Cryptbloom | Ionian | Arcane Comet
Shaco | Jungle | 72 | Umbral Glaive > Voltaic Cyclosword > Lord Dominik's Regards > Youmuu's Ghostblade | Ionian | Arcane Comet
Shaco | Support | 5 | Blackfire Torch > Imperial Mandate > Cryptbloom > Morellonomicon |  | Hail of Blades
Shaco | Support | 5 | Umbral Glaive > Voltaic Cyclosword > Lord Dominik's Regards > Youmuu's Ghostblade |  | Hail of Blades
Shen | Top | 84 | Titanic Hydra > Dusk and Dawn > Kaenic Rookern > Randuin's Omen |  | Grasp of the Undying
Shen | Support | 5 | Titanic Hydra > Dusk and Dawn > Kaenic Rookern > Randuin's Omen | Swiftness | Grasp of the Undying
Shyvana | Jungle | 34 | Trinity Force > Spear of Shojin > Death's Dance > Jak'Sho, The Protean |  | Press the Attack
Singed | Top | 37 | Liandry's Torment > Rylai's Crystal Scepter > Protoplasm Harness > Zeke's Convergence | Swiftness | Deathfire Touch
Singed | Top | 37 | Rylai's Crystal Scepter > Liandry's Torment > Dead Man's Plate > Force of Nature | Swiftness | Deathfire Touch
Singed | Mid | 13 | Rylai's Crystal Scepter > Protoplasm Harness > Liandry's Torment | Swiftness | Deathfire Touch
Sion | Jungle | 90 | Sunfire Aegis > Unending Despair > Abyssal Mask > Randuin's Omen |  | Grasp of the Undying
Sion | Top | 78 | Unending Despair > Spirit Visage > Randuin's Omen |  | Grasp of the Undying
Sion | Top | 78 | Sunfire Aegis > Unending Despair > Kaenic Rookern > Randuin's Omen |  | Grasp of the Undying
Sivir | Bot | 88 | Yun Tal Wildarrows > Infinity Edge > Navori Flickerblade > Lord Dominik's Regards | Berserker's | Lethal Tempo
Skarner | Jungle | 47 | Heartsteel > Unending Despair > Spirit Visage > Randuin's Omen |  | Grasp of the Undying
Smolder | Bot | 47 | Essence Reaver > Black Cleaver > Rapid Firecannon > Infinity Edge |  | Deathfire Touch
Sona | Support | 93 | Echoes of Helia > Whispering Circlet > Staff of Flowing Water > Moonstone Renewer | Swiftness | Summon Aery
Sona | Support | 93 | Archangel's Staff > Staff of Flowing Water > Moonstone Renewer | Swiftness | Summon Aery
Soraka | Support | 78 | Moonstone Renewer > Redemption > Dawncore | Ionian | Summon Aery
Swain | Support | 26 | Rylai's Crystal Scepter > Zhonya's Hourglass > Frozen Heart |  | Dark Harvest
Swain | Bot | 25 | Rylai's Crystal Scepter > Frozen Heart > Spirit Visage > Zhonya's Hourglass |  | Conqueror
Swain | Bot | 25 | Blackfire Torch > Liandry's Torment > Zhonya's Hourglass > Rylai's Crystal Scepter |  | Conqueror
Swain | Mid | 12 | Blackfire Torch > Rylai's Crystal Scepter > Zhonya's Hourglass |  | Summon Aery
Sylas | Jungle | 117 | Hextech Rocketbelt > Riftmaker > Zhonya's Hourglass > Rabadon's Deathcap |  | Conqueror
Sylas | Mid | 115 | Hextech Rocketbelt > Riftmaker > Zhonya's Hourglass > Bloodletter's Curse |  | Conqueror
Syndra | Mid | 147 | Blackfire Torch > Cosmic Drive > Cryptbloom > Rabadon's Deathcap | Sorcerer's | Arcane Comet
Syndra | Mid | 147 | Luden's Echo > Shadowflame > Rabadon's Deathcap > Void Staff | Sorcerer's | Arcane Comet
Syndra | Bot | 29 | Luden's Echo > Shadowflame > Rabadon's Deathcap > Void Staff | Sorcerer's | Arcane Comet
Syndra | Bot | 29 | Blackfire Torch > Cosmic Drive > Rabadon's Deathcap > Cryptbloom | Sorcerer's | Arcane Comet
TahmKench | Support | 16 | Heartsteel > Spirit Visage |  | Grasp of the Undying
TahmKench | Top | 14 | Heartsteel > Dusk and Dawn > Unending Despair | Swiftness | Grasp of the Undying
TahmKench | Bot | 7 | Heartsteel > Dusk and Dawn > Spirit Visage > Riftmaker | Swiftness | Grasp of the Undying
Taliyah | Jungle | 71 | Blackfire Torch > Shadowflame > Zhonya's Hourglass > Rabadon's Deathcap | Sorcerer's | Dark Harvest
Taliyah | Mid | 67 | Blackfire Torch > Rylai's Crystal Scepter > Zhonya's Hourglass > Cryptbloom | Ionian | Stormraider's Surge
Taliyah | Bot | 21 | Blackfire Torch > Rylai's Crystal Scepter > Shadowflame > Zhonya's Hourglass |  | Stormraider's Surge
Talon | Jungle | 149 | Hubris > Umbral Glaive > Voltaic Cyclosword > Lord Dominik's Regards |  | Fleet Footwork
Talon | Jungle | 149 | Umbral Glaive > Voltaic Cyclosword > Edge of Night > Lord Dominik's Regards |  | Fleet Footwork
Talon | Mid | 24 | Youmuu's Ghostblade > Voltaic Cyclosword > Lord Dominik's Regards > Edge of Night |  | Stormraider's Surge
Talon | Mid | 24 | Umbral Glaive > Black Cleaver > Voltaic Cyclosword |  | Stormraider's Surge
Talon | Mid | 24 | Hubris > Youmuu's Ghostblade > Umbral Glaive > Voltaic Cyclosword |  | Stormraider's Surge
Taric | Support | 26 | Locket of the Iron Solari > Knight's Vow > Winter's Approach |  | Glacial Augment
Teemo | Top | 41 | Statikk Shiv > Liandry's Torment > Malignance | Swiftness | Press the Attack
Teemo | Top | 41 | Dusk and Dawn > Liandry's Torment > Malignance | Swiftness | Press the Attack
Teemo | Jungle | 7 | Statikk Shiv > Liandry's Torment > Malignance > Shadowflame | Sorcerer's | Dark Harvest
Thresh | Support | 187 | Locket of the Iron Solari > Knight's Vow > Mikael's Blessing > Bandlepipes | Swiftness | Aftershock
Tristana | Bot | 82 | Yun Tal Wildarrows > Infinity Edge > Navori Flickerblade > Lord Dominik's Regards | Berserker's | Lethal Tempo
Tristana | Mid | 24 | Yun Tal Wildarrows > Infinity Edge > Navori Flickerblade | Berserker's | Lethal Tempo
Tristana | Mid | 24 | Hexoptics C44 > Infinity Edge > Navori Flickerblade > Maw of Malmortius | Berserker's | Lethal Tempo
Trundle | Top | 14 | Ravenous Hydra > Trinity Force > Hullbreaker |  | Lethal Tempo
Trundle | Jungle | 9 | Trinity Force > Dead Man's Plate > Spirit Visage > Thornmail |  | Lethal Tempo
Trundle | Jungle | 9 | Ravenous Hydra > Death's Dance > Trinity Force |  | Lethal Tempo
Trundle | Support | 5 | Bandlepipes > Knight's Vow > Zeke's Convergence | Swiftness | Lethal Tempo
Trundle | Support | 5 | Ravenous Hydra > Trinity Force > Hullbreaker | Swiftness | Lethal Tempo
Tryndamere | Top | 25 | Ravenous Hydra > Yun Tal Wildarrows > Infinity Edge > Lord Dominik's Regards | Berserker's | Hail of Blades
Tryndamere | Mid | 15 | Ravenous Hydra > Phantom Dancer > Infinity Edge | Berserker's | Hail of Blades
Tryndamere | Jungle | 5 | Yun Tal Wildarrows > Infinity Edge > Serylda's Grudge > Endless Hunger | Berserker's | Lethal Tempo
Tryndamere | Jungle | 5 | Ravenous Hydra > Yun Tal Wildarrows > Infinity Edge > Endless Hunger | Berserker's | Lethal Tempo
TwistedFate | Mid | 87 | Rod of Ages > Lich Bane > Rapid Firecannon > Zhonya's Hourglass | Swiftness | Arcane Comet
Twitch | Bot | 86 | The Collector > Fiendhunter Bolts > Infinity Edge > Lord Dominik's Regards | Berserker's | Lethal Tempo
Twitch | Bot | 86 | Yun Tal Wildarrows > Infinity Edge > Runaan's Hurricane > Lord Dominik's Regards | Berserker's | Lethal Tempo
Udyr | Jungle | 25 | Spear of Shojin > Death's Dance > Experimental Hexplate > Spirit Visage |  | Conqueror
Udyr | Jungle | 25 | Liandry's Torment > Dead Man's Plate > Spirit Visage |  | Conqueror
Udyr | Top | 11 | Ravenous Hydra > Hullbreaker > Randuin's Omen > Trinity Force |  | 
Urgot | Top | 51 | Black Cleaver > Sterak's Gage > Dead Man's Plate > Randuin's Omen |  | Press the Attack
Varus | Bot | 118 | Yun Tal Wildarrows > Overlord's Bloodmail > Runaan's Hurricane > Lord Dominik's Regards |  | Press the Attack
Varus | Bot | 118 | Statikk Shiv > Guinsoo's Rageblade > Terminus > Jak'Sho, The Protean |  | Press the Attack
Varus | Top | 18 | Yun Tal Wildarrows > Overlord's Bloodmail > Runaan's Hurricane |  | Press the Attack
Varus | Top | 18 | Dusk and Dawn > Zhonya's Hourglass |  | Press the Attack
Vayne | Bot | 44 | Essence Reaver > Stormrazor > Infinity Edge > Fiendhunter Bolts | Berserker's | Lethal Tempo
Vayne | Bot | 44 | Kraken Slayer > Infinity Edge > Lord Dominik's Regards > Fiendhunter Bolts | Berserker's | Lethal Tempo
Vayne | Top | 53 | Trinity Force > Stormrazor > Fiendhunter Bolts > Infinity Edge | Berserker's | Lethal Tempo
Veigar | Mid | 33 | Rod of Ages > Archangel's Staff > Rabadon's Deathcap > Cryptbloom | Sorcerer's | 
Veigar | Mid | 33 | Luden's Echo > Stormsurge > Rabadon's Deathcap > Zhonya's Hourglass | Sorcerer's | 
Veigar | Bot | 15 | Luden's Echo > Stormsurge > Rabadon's Deathcap | Sorcerer's | First Strike
Velkoz | Support | 37 | Luden's Echo > Shadowflame > Zhonya's Hourglass |  | Arcane Comet
Velkoz | Bot | 51 | Blackfire Torch > Shadowflame > Zhonya's Hourglass > Rabadon's Deathcap | Ionian | Arcane Comet
Velkoz | Bot | 51 | Luden's Echo > Shadowflame > Rabadon's Deathcap > Zhonya's Hourglass | Ionian | Arcane Comet
Velkoz | Mid | 28 | Blackfire Torch > Shadowflame > Zhonya's Hourglass > Rabadon's Deathcap |  | Arcane Comet
Velkoz | Mid | 28 | Luden's Echo > Shadowflame > Rabadon's Deathcap |  | Arcane Comet
Vex | Mid | 29 | Luden's Echo > Shadowflame > Zhonya's Hourglass > Void Staff | Sorcerer's | Electrocute
Vex | Mid | 29 | Blackfire Torch > Shadowflame > Zhonya's Hourglass > Rabadon's Deathcap | Sorcerer's | Electrocute
Vi | Jungle | 54 | Trinity Force > Black Cleaver > Death's Dance > Guardian Angel |  | Conqueror
Viego | Jungle | 124 | Kraken Slayer > The Collector > Immortal Shieldbow > Lord Dominik's Regards |  | Conqueror
Viego | Jungle | 124 | The Collector > Immortal Shieldbow > Lord Dominik's Regards > Infinity Edge |  | Conqueror
Viktor | Mid | 138 | Blackfire Torch > Lich Bane > Zhonya's Hourglass > Rabadon's Deathcap |  | Deathfire Touch
Viktor | Bot | 34 | Blackfire Torch > Lich Bane > Shadowflame > Rabadon's Deathcap | Sorcerer's | Deathfire Touch
Vladimir | Mid | 66 | Stormsurge > Rabadon's Deathcap > Void Staff > Zhonya's Hourglass | Sorcerer's | Stormraider's Surge
Vladimir | Top | 25 | Stormsurge > Rabadon's Deathcap > Void Staff > Liandry's Torment | Sorcerer's | Stormraider's Surge
Vladimir | Top | 25 | Cosmic Drive > Rabadon's Deathcap > Riftmaker | Sorcerer's | Stormraider's Surge
Vladimir | Bot | 37 | Stormsurge > Rabadon's Deathcap > Void Staff > Liandry's Torment | Sorcerer's | Stormraider's Surge
Volibear | Top | 50 | Statikk Shiv > Hextech Gunblade > Shadowflame > Zeke's Convergence |  | Lethal Tempo
Volibear | Top | 50 | Dusk and Dawn > Navori Flickerblade > Spirit Visage > Death's Dance |  | Lethal Tempo
Volibear | Jungle | 12 | Statikk Shiv |  | Lethal Tempo
Warwick | Jungle | 21 | Titanic Hydra > Overlord's Bloodmail > Experimental Hexplate |  | Lethal Tempo
Warwick | Top | 21 | Blade of The Ruined King > Death's Dance > Experimental Hexplate |  | Lethal Tempo
Xayah | Bot | 112 | Yun Tal Wildarrows > Navori Flickerblade > Lord Dominik's Regards > Infinity Edge | Berserker's | Lethal Tempo
Xerath | Mid | 52 | Luden's Echo > Shadowflame > Rabadon's Deathcap > Zhonya's Hourglass | Sorcerer's | Arcane Comet
Xerath | Support | 3 | Luden's Echo > Shadowflame > Rabadon's Deathcap > Zhonya's Hourglass | Sorcerer's | Arcane Comet
XinZhao | Jungle | 57 | Titanic Hydra > Black Cleaver > Death's Dance > Guardian Angel |  | Conqueror
XinZhao | Mid | 6 | Titanic Hydra > Black Cleaver > Death's Dance > Guardian Angel | Ionian | Conqueror
XinZhao | Mid | 6 | Hextech Gunblade > Lich Bane > Rabadon's Deathcap > Riftmaker | Ionian | Conqueror
Yasuo | Mid | 105 | Immortal Shieldbow > Infinity Edge > Death's Dance > Guardian Angel | Berserker's | Lethal Tempo
Yasuo | Mid | 105 | Stormrazor > Immortal Shieldbow > Infinity Edge | Berserker's | Lethal Tempo
Yasuo | Top | 43 | Immortal Shieldbow > Infinity Edge > Death's Dance | Berserker's | Lethal Tempo
Yasuo | Bot | 54 | Immortal Shieldbow > Infinity Edge > Death's Dance > Kaenic Rookern | Berserker's | Lethal Tempo
Yasuo | Bot | 54 | Stormrazor > Immortal Shieldbow > Death's Dance > Infinity Edge | Berserker's | Lethal Tempo
Yone | Mid | 143 | Immortal Shieldbow > Infinity Edge > Death's Dance > Guardian Angel | Berserker's | Lethal Tempo
Yone | Top | 129 | Immortal Shieldbow > Infinity Edge > Death's Dance > Lord Dominik's Regards | Berserker's | Lethal Tempo
Yone | Top | 129 | Blade of The Ruined King > Immortal Shieldbow > Infinity Edge | Berserker's | Lethal Tempo
Yorick | Top | 18 | Trinity Force > Black Cleaver |  | Conqueror
Yunara | Bot | 225 | Yun Tal Wildarrows > Runaan's Hurricane > Infinity Edge > Lord Dominik's Regards | Gluttonous | Lethal Tempo
Yuumi | Support | 71 | Ardent Censer > Knight's Vow > Moonstone Renewer | none | Summon Aery
Zaahen | Top | 76 | Trinity Force > Stridebreaker > Death's Dance > Endless Hunger |  | Conqueror
Zaahen | Top | 76 | Stridebreaker > Death's Dance > Endless Hunger |  | Conqueror
Zaahen | Jungle | 19 | Trinity Force > Death's Dance > Endless Hunger |  | Conqueror
Zac | Jungle | 65 | Sunfire Aegis > Spirit Visage > Randuin's Omen > Thornmail |  | Conqueror
Zed | Mid | 117 | Voltaic Cyclosword > Bastionbreaker > Lord Dominik's Regards > Endless Hunger | Ionian | First Strike
Zed | Jungle | 16 | Voltaic Cyclosword > Axiom Arc > Lord Dominik's Regards > Serpent's Fang | Ionian | First Strike
Zed | Top | 23 | Eclipse > Voltaic Cyclosword > Lord Dominik's Regards > Endless Hunger | Ionian | First Strike
Zed | Top | 23 | Voltaic Cyclosword > Serpent's Fang > Lord Dominik's Regards | Ionian | First Strike
Zeri | Bot | 198 | Yun Tal Wildarrows > Runaan's Hurricane > Infinity Edge > Lord Dominik's Regards | Gluttonous | Lethal Tempo
Zeri | Bot | 198 | Stormrazor > Runaan's Hurricane > Infinity Edge > Lord Dominik's Regards | Gluttonous | Lethal Tempo
Ziggs | Bot | 38 | Luden's Echo > Shadowflame > Rabadon's Deathcap > Zhonya's Hourglass | Sorcerer's | Arcane Comet
Ziggs | Mid | 7 | Luden's Echo > Shadowflame > Rabadon's Deathcap > Stormsurge | Sorcerer's | Arcane Comet
Ziggs | Mid | 7 | Blackfire Torch > Shadowflame > Rabadon's Deathcap > Morellonomicon | Sorcerer's | Arcane Comet
Zilean | Support | 58 | Shurelya's Battlesong > Bandlepipes > Imperial Mandate | Ionian | Summon Aery
Zilean | Support | 58 | Locket of the Iron Solari > Bandlepipes > Shurelya's Battlesong | Ionian | Summon Aery
Zilean | Top | 10 | Archangel's Staff > Cosmic Drive > Shurelya's Battlesong | Ionian | Summon Aery
Zilean | Top | 10 | Shurelya's Battlesong > Bandlepipes > Locket of the Iron Solari | Ionian | Summon Aery
Zoe | Mid | 51 | Luden's Echo > Lich Bane > Shadowflame > Rabadon's Deathcap | Sorcerer's | Electrocute
Zoe | Support | 29 | Imperial Mandate > Horizon Focus > Shurelya's Battlesong | Ionian | Dark Harvest
Zoe | Support | 29 | Luden's Echo | Ionian | Dark Harvest
Zyra | Jungle | 59 | Liandry's Torment > Shadowflame > Zhonya's Hourglass > Rabadon's Deathcap | Sorcerer's | Electrocute
Zyra | Support | 19 | Liandry's Torment > Rylai's Crystal Scepter | Sorcerer's | Arcane Comet
"""

ROLES = ("Top", "Jungle", "Mid", "Bot", "Support")
FEW = 12  # With fewer games in a role, the other roles of the champion count as well.


def read_list(text):
    builds = {}
    for line in text.strip().splitlines():
        champion, role, games, order, boots, rune = (part.strip() for part in line.split("|"))
        builds.setdefault((champion.lower(), role), []).append({
            "items": [ITEMS[name.strip()] for name in order.split(">")], "boots": BOOTS[boots] if boots else None,
            "rune": rune or None, "role": role, "games": int(games)})
    return builds


BUILDS = read_list(COUNTED)

# All builds of a champion together, whatever the role.
BUILDS_OF = {}
for (champion_name, role_name), found_builds in BUILDS.items():
    BUILDS_OF.setdefault(champion_name, []).extend(found_builds)

# The role a champion is played in most comes first in the list.
MAIN_ROLE = {}
for (champion_name, role_name) in BUILDS:
    MAIN_ROLE.setdefault(champion_name, role_name)


def for_champion(key, role=None):
    """All known builds of a champion for this role, the usual one first.

    Without a build for this role, the build of the closest other role is used. "role" in each build says where it was counted.
    """
    key = key.lower()
    if (key, role) in BUILDS:
        return BUILDS[key, role]
    close = {"Bot": ("Mid", "Top"), "Mid": ("Top", "Bot"), "Top": ("Mid", "Jungle"), "Jungle": ("Top", "Mid"),
             "Support": ("Bot", "Mid")}.get(role, ())
    for other in (*close, MAIN_ROLE.get(key)):
        if (key, other) in BUILDS:
            return BUILDS[key, other]
    return []


def roles_of(key):
    """The roles this champion is usually played in."""
    return [role for role in ROLES if (key.lower(), role) in BUILDS]


def main_rune(key, role):
    """The main rune most players take, or None when they do not agree."""
    found = for_champion(key, role)
    return found[0]["rune"] if found else None
