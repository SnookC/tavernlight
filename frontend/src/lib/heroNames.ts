/** Name ideas by ancestry for the hero form. Original, generic fantasy names. */
export const HERO_NAMES: Record<string, string[]> = {
  Human: ["Mira Voss", "Aldric Fenn", "Tessa Crane", "Corin Hale", "Isolde Marsh", "Bram Ashby", "Rowan Teague", "Elsa Dunmore", "Gareth Pike", "Nell Harrow"],
  Elf: ["Aelar Sunwhisper", "Ilyra Moonbrook", "Thalion Ashleaf", "Saelis Varren", "Erevan Nightbloom", "Lirael Thorn", "Caelynn Starwood", "Faelar Quill"],
  Dwarf: ["Thorin Ironvein", "Brunna Deepdelve", "Durgan Stonebrow", "Hilda Copperkettle", "Orsik Flintfist", "Vistra Ambershield", "Kildrak Hammerfell", "Eldeth Brightforge"],
  Halfling: ["Pip Tealeaf", "Rosie Underbough", "Milo Greenbottle", "Cora Thistledown", "Finnan Goodbarrel", "Lavinia Hilltopple", "Wendel Brushgather", "Merry Fernhollow"],
  "Half-Elf": ["Kael Brightwater", "Sera Windmere", "Tamsin Vale", "Lorien Ashcroft", "Daelen Rook", "Ysolde Fairwind", "Evander Lark", "Niamh Sorrel"],
  "Half-Orc": ["Grusk Ironhide", "Shura Bonebreaker", "Thokk Redtusk", "Vola Ashmane", "Dench Grimjaw", "Ovak Stormborn", "Yevelda Coldsteel", "Mhurren Thane"],
  Gnome: ["Fizzwick Gearsprocket", "Nissa Tumbledown", "Bimble Copperpot", "Orla Quickwhistle", "Zook Nackle", "Ellywick Spindlewit", "Wrenn Pocketgem", "Dimble Fennick"],
  Tiefling: ["Kallista Ember", "Damakos Vile", "Nemeia Ash", "Zariel Thorne", "Orianna Hollow", "Mordai Rook", "Lerissa Cinder", "Akmenos Grey"],
  Dragonborn: ["Arjhan Flamescale", "Sora Kerrhylon", "Medrash Goldhorn", "Kava Brightclaw", "Nadarr Stormwing", "Thava Emberjaw", "Rhogar Ironscale", "Biri Cloudtail"],
  Aasimar: ["Seraphine Dawnveil", "Auriel Vesper", "Cassian Brightlock", "Ilmara Halo", "Tobias Lumen", "Evanthe Morrow", "Solenne Ward", "Matthias Gray"],
  Goliath: ["Kavaki Stormshoulder", "Nalla Cragborn", "Orvek Avalanche", "Thuli Highridge", "Vaunea Cliffstep", "Ilikan Bearcarrier", "Paavu Threadsnow", "Gauthak Stonefall"],
  Orc: ["Grosha Redfang", "Urzul Farstrider", "Kethra Bonebell", "Dorgu Ashhand", "Yaska Drumheart", "Morug Tallspear", "Shelka Duskrunner", "Brakka Ironsong"]
};

export function suggestName(ancestry: string, current: string, random: () => number = Math.random): string {
  const names = HERO_NAMES[ancestry] ?? HERO_NAMES.Human!;
  const choices = names.filter((name) => name !== current);
  return choices[Math.floor(random() * choices.length)] ?? names[0]!;
}
