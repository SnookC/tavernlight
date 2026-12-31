import { actionName } from "./resources";

const EFFECTS: Record<string, string> = {
  ill_luck: "Luck is on their side: the next attacks on them have disadvantage until their next turn.",
  blink_ready: "Half somewhere else: after this turn's attack or spell they're in the other lane.",
  inner_radiance: "Light pours from them: foes in the front line with them burn each turn.",
  large_form: "The size of an ogre: advantage on shoves and grapples.",
  revealed: "Something of the heavens shows: their proficiency bonus in extra damage once a turn.",
  abjured: "Cowering before a paladin's oath, until something hurts it: disadvantage on its attacks.",
  dazed: "Struck senseless: one attack on its next turn and nothing more.",
  empowered: "The lowest dice of the next damage spell are rolled again.",
  heightened: "The next foe to save against your magic has disadvantage.",
  intervening: "A god is listening: your next cleric spell costs no slot.",
  natures_veil: "Unseen until your next turn ends: advantage on your attacks, disadvantage against you.",
  quickened: "Your next spell is a bonus action.",
  sized_up: "A fighter missed it and learned from it: advantage on their next attack against it.",
  staggered: "Disadvantage on its next save, and no parting swings.",
  sundered: "+5 to the next attack a friend makes against it.",
  twinned: "Your next spell takes in one more target.",
  archer: "Starry form, the Archer: a bolt of starlight as a bonus action each turn.",
  chalice: "Starry form, the Chalice: healing with a slot heals someone else as well.",
  dragonstar: "Starry form, the Dragon: your hold on spells hardly ever breaks.",
  brimming: "The next damage spell does the most it can.",
  corona: "Shining like noon: foes have disadvantage on saves against your fire and radiant magic.",
  duplicity: "A perfect double stands beside you: advantage against foes in the front line.",
  flying: "In the air: no parting swings, and changing lanes is free once a turn.",
  foretold: "A Diviner has seen its next save.",
  hellbound: "The next hit sends the foe through hell.",
  knitting: "Wild magic heals 5 HP each turn.",
  majestic: "You can command a foe each turn as a bonus action, without a slot.",
  overchannel: "Your next damage spell from a slot of level 5 or lower does the most it can.",
  plant: "A potted plant until your next turn: blows do double.",
  poised: "Advantage on your next attack.",
  proof: "Half damage from everything.",
  read: "Its mind is an open book to a warlock: disadvantage against them, and they have advantage against it.",
  seastorm: "Sea wind and spray: a wave strikes a foe as a bonus action each turn.",
  taunted: "Disadvantage against anyone but the warlock who taunted it.",
  trance: "Nobody has advantage against you, and your attacks never roll under 10.",
  unbreakable: "The first foe to hit you each turn makes a Charisma save or misses.",
  unsettling: "The next save against your magic has disadvantage.",
  vanished: "Nobody can see you until your next turn, or until you attack.",
  attuned: "Fists of fire, frost and stone: your blows reach the back lane and strike with an element.",
  avenger: "Wings and dread: foes in the front line may be frightened, and you have advantage against the frightened.",
  awed: "Has faced the angel's wings.",
  bulwark: "Shielded by a wall of force, or something like it: +2 AC.",
  elder: "Regains 10 HP each turn, and foes have disadvantage on saves against your spells.",
  fended: "Disadvantage on its other attacks against whoever it just hit, this turn.",
  footwork: "Hard to pin down: extra AC until your next turn.",
  legend: "Once a turn a weapon miss hits after all.",
  nimbus: "Shining: foes in the front line burn each turn.",
  quivering: "Vibrations from a monk's fists run through it, waiting to be set loose.",
  sacred: "A blessed weapon: your Charisma bonus is added to your attack rolls.",
  shadowed: "In magical darkness only you see through: advantage on your attacks, disadvantage against you.",
  smite_guard: "The light of a smite: +2 AC until the paladin's next turn.",
  unguarded: "Struck by an Eldritch Knight: disadvantage on its next save against their spells.",
  vowed: "Under a paladin's vow: they have advantage on attacks against it.",
  wolf_rage: "Leading the pack: friends have advantage against foes in the front line.",
  zealous: "Advantage on attacks and saves until the zealot's next turn.",
  aegis: "Shield of Faith: +2 AC.",
  baned: "−1d4 to its attacks and saves.",
  banished: "Gone from this world while the spell is held.",
  barkskin: "AC of at least 17.",
  blighted: "Can't be healed until the caster's next turn ends.",
  blinking: "Half the time, somewhere else when a foe strikes.",
  blurry: "Attacks against you have disadvantage.",
  challenged: "Goaded, or bound to a duel: disadvantage against anyone but its challenger.",
  commanded: "Grovels and loses its next turn.",
  corroding: "Acid goes on burning on its next turn.",
  cursed: "Disadvantage on its attacks.",
  dancing: "Dancing: disadvantage on its attacks, and attacks against it have advantage. It saves again each turn.",
  death_ward: "The first blow that would drop you leaves you on 1 HP. Lasts until a long rest.",
  drowsy: "Loses its turn; if it fails its next save it falls fast asleep.",
  enlarged: "Weapon hits deal 1d4 more.",
  favored: "Weapon hits deal 1d4 radiant more.",
  fire_shield: "Half damage from fire and cold, and 2d8 fire to whoever hits you up close.",
  fleeing: "Running in terror: it loses its turns until it masters its fear.",
  foresight: "Advantage on attacks and saves, and attacks against you have disadvantage.",
  frost_armor: "Whoever hits you up close takes cold damage, while the temporary HP last.",
  good_ward: "Fiends, fey, the undead and their like have disadvantage against you.",
  heroic: "Can't be frightened, and gains temporary HP each turn.",
  holy_aura: "Attacks against you have disadvantage, and your saves have advantage.",
  insulated: "Half damage from breath and spells.",
  invisible: "Unseen: advantage on your attacks, disadvantage against you. Attacking or casting at a foe ends it.",
  jolted: "No parting swings until its next turn.",
  keen: "A magic weapon: it hits more surely and harder.",
  laughing: "Helpless with laughter: it loses its turns until it saves.",
  lit: "The next attack against it has advantage.",
  maddened: "Turns on its own friends.",
  marked: "Takes extra damage from the one who marked it.",
  mirrored: "Copies of you that may take a blow in your place.",
  muddled: "−1d6 to its attacks until it saves.",
  nightmare: "Its worst fear hurts it each turn and spoils its attacks, until it saves.",
  petrifying: "Turning to stone: three failed saves and it's a statue.",
  phantom: "A nightmare claws at it each turn until it sees through it.",
  polymorphed: "In a shape that a spell has lent: the creature's armour, attacks and body, its hit points on top, and your own mind.",
  raised: "Back from the dead: −4 to checks, saves and attacks at first, one less after each long rest.",
  rattled: "−1d4 to its next save.",
  retching: "Loses its next turn.",
  sanctuary: "Foes must make a Wisdom save to attack you. Ends if you attack or cast at a foe.",
  scalded: "Its own metal burns it: disadvantage on its attacks.",
  searing: "On fire: burned each turn until it saves.",
  sheep: "A sheep, until something hurts it.",
  silenced: "Can't cast spells.",
  sluggish: "Slowed: −2 AC and one attack a turn, until it saves.",
  stoneskin: "Half damage from weapons, claws and fangs.",
  stunned_long: "Stunned: it loses its turns, and attacks against it have advantage, until it saves.",
  busy: "Has its hands full: loses its next turn.",
  swayed: "Has stopped fighting, until something hurts it.",
  swift: "Two more weapon attacks each turn.",
  unseen: "Invisible even while fighting: advantage on your attacks, disadvantage against you.",
  warded: "Foes take 1d4 off their attack rolls against you.",
  weakened: "Its blows deal 1d8 less until it saves.",
  "cackle fever": "A level of exhaustion that no sleep takes away, and helpless laughter (1d10 psychic) when a wound fails its save. Constitution save, DC 13, after each long rest: three made, and it's over.",
  "sewer plague": "Nights heal nothing and hit dice heal half. Constitution save, DC 11, each dawn: a level of exhaustion less, or one more. It ends when none is left.",
  "sight rot": "Blind until Lesser Restoration or Heal ends it, or three days of ointment made with a herbalism kit.",
  poisoned: "Disadvantage on your attacks and checks. A short rest ends it.",
  frightened: "Disadvantage on your attacks and checks. A short rest ends it.",
  raging: "+2 weapon damage and half damage from blows until the fight ends.",
  wild_shape: "In beast form: the beast's armour and attacks, your own HP, and temporary HP on top. Hands and most spells have to wait.",
  blinded: "Disadvantage on your attacks, and attacks against you have advantage.",
  prone: "On the ground: disadvantage on attacks. Up close, attacks against you have advantage; from afar, disadvantage. Standing up ends it.",
  restrained: "Disadvantage on attacks, and attacks against you have advantage.",
  stunned: "Loses its next turn, and attacks against it have advantage.",
  paralyzed: "Can't move: turns are lost until a save shakes it off. Attacks have advantage, and a hit from up close is critical.",
  reckless: "Attacked recklessly: foes have advantage against you until your next turn.",
  in_darkness: "Fighting in the dark with no light and no darkvision: disadvantage on your attacks, and foes who see in the dark have advantage. A torch or lantern in anyone's pack fixes it.",
  seared: "Seared by radiant light: a vampire can't heal on its next turn.",
  surprised: "Caught off guard: rolled initiative with disadvantage.",
  hidden: "Out of sight: foes look for someone else, and your next attack has advantage. Attacking gives you away.",
  wounded: "Badly hurt after a lost fight. A long rest clears it.",
  blessed: "+1d4 to attacks and saving throws.",
  inspired: "Bardic Inspiration: a die to add when your next roll falls short.",
  mage_armor: "defense of at least 13 + Dex.",
  shielded: "+5 defense.",
  dodging: "Attacks against you have disadvantage.",
  chilled: "Chilled by a shadow's touch: −2 to attacks until the fight ends.",
  terrified: "Terrified: disadvantage on attacks. A Wisdom save at the end of each round shakes it off.",
  ablaze: "On fire: burned again at the start of each of its turns.",
  confused: "Confused: each turn it may do nothing or swing at whoever is nearest, until a save clears its head.",
  sleeping: "Asleep or dazed: loses its turns until hurt or shaken awake. A hit from up close is critical.",
  exposed: "Outlined in light: attacks against it have advantage.",
  hindered: "Disadvantage on its next attacks.",
  hasted: "Quickened: +2 defense and one more weapon attack each turn, until the fight ends.",
  corroded: "Metal armour eaten away: −1 AC until the fight ends.",
  sapped: "Reeling from a blow: disadvantage on its next attack.",
  vexing: "You have the foe's measure: advantage on your next weapon attack.",
  slowed: "Hobbled: if its side breaks and runs, it can't get away.",
  opened: "Reeling from a crushing blow: attacks against it have advantage until its next turn ends.",
  envenomed: "Poison on the blade: the next hit deals 2d8 more, and the foe must save or be poisoned.",
  coated: "Poison on the blade: the next hit that cuts or stabs does 1d4 more.",
  oiled: "Soaked in oil: the next fire that touches it burns for 5 more.",
  resisting: "Resistance: the first harm of each round is 1d4 less.",
  shillelagh: "Shillelagh: the club or staff strikes with your casting ability, and harder.",
  swift_feet: "Expeditious Retreat: getting away needs no roll.",
  fogbound: "Fog all around: getting away needs no roll.",
  summoned: "Called here by a spell: it fights on your side, and is gone when the spell ends.",
  antivenom: "Protection from Poison: half damage from poison.",
  bonded: "Warding Bond: +1 defense and half of all damage. The caster takes the same.",
  hopeful: "Beacon of Hope: healing does all it can, and death saves have advantage.",
  life_aura: "Aura of Life: half damage from necrotic magic, and up again with 1 HP at the start of a turn.",
  elementals: "Conjure Minor Elementals: weapon hits deal at least 2d8 more.",
  enclosed: "Shut in a sphere of force: it can't act, and nothing reaches it.",
  shelled: "Antilife Shell: the living can't touch you up close.",
  globe: "Globe of Invulnerability: no caster's blast gets through.",
  mind_blank: "Mind Blank: no psychic damage.",
  deafened: "Hears nothing.",
  choking: "Sneezing and choking: it can do nothing else until it saves.",
  withered: "Withered: disadvantage on saves of Strength and Constitution.",
  metal_shell: "Metal Shell: weapons do nothing to this armor.",
  rodlight: "In the light of the rod: +1 defense and +1 to saves.",
  defending: "The Defender guards: +3 defense, and 3 less to hit and damage.",
  candlelit: "In the candle's light: advantage on attacks and saves.",
  berserk: "The cursed axe has woken: once a round they swing at whoever is nearest, friend or foe.",
  shrunken: "Half the size: weapon hits deal 1d4 less.",
  sworn: "The oathbow's sworn enemy: the archer's shots have advantage and deal 3d6 more.",
  grappled: "Held fast: it has to fight whoever holds it, and if its side breaks it is taken captive."
};

/** States whose plain name reads better than their key. */
const NAMES: Record<string, string> = {
  archer: "The Archer", chalice: "The Chalice", dragonstar: "The Dragon", brimming: "Brimming with power", corona: "Corona of Light", duplicity: "Two of you",
  foretold: "Foretold", hellbound: "Hurl Through Hell", knitting: "Mending", majestic: "Mantle of Majesty", overchannel: "Overchannel", plant: "A potted plant", poised: "Poised",
  proof: "Half damage", read: "Mind read", seastorm: "Wrath of the Sea", trance: "Trance of Order", unbreakable: "Unbreakable Majesty", unsettling: "Unsettling magic",
  raised: "Back from the dead", attuned: "Elemental fists", avenger: "Avenging Angel", awed: "Awed", bulwark: "Shielded", elder: "Elder Champion", fended: "Fended off", footwork: "Evasive Footwork",
  legend: "Living Legend", nimbus: "Holy Nimbus", sacred: "Sacred Weapon", shadowed: "Cloaked in darkness", smite_guard: "Smite of Protection", vowed: "Vow of Enmity", wolf_rage: "Wolf's rage", zealous: "Zeal",
  aegis: "Shield of Faith", blurry: "Blurred", corroding: "Burning with acid", good_ward: "Warded against evil", heroic: "Heroism", keen: "Magic weapon",
  jolted: "Shocked", lit: "Lit up", mirrored: "Mirror images", nightmare: "Haunted", phantom: "Haunted", searing: "On fire", sheep: "A sheep", frost_armor: "Armor of Agathys",
  metal_shell: "Metal shell", rodlight: "Rod's light", defending: "On guard", candlelit: "Candlelit", sworn: "Sworn enemy",
  sluggish: "Slowed", stunned_long: "Stunned", swift: "Swift quiver", unseen: "Invisible", insulated: "Protected from energy", favored: "Divine favor", warded: "Blade ward"
};
/** Exhaustion has levels 1 to 6, kept in the hero's resources; old saves count as level 1. */
export function exhaustionLevel(resourcesJson: string, conditionsJson: string): number {
  if (!readConditions(conditionsJson).includes("exhausted")) return 0;
  try {
    const level = Number(JSON.parse(resourcesJson || "{}")?.exhaustion);
    return Number.isFinite(level) && level >= 1 ? Math.min(6, Math.floor(level)) : 1;
  } catch {
    return 1;
  }
}

export function conditionName(condition: string, level = 0): string {
  return condition === "exhausted" ? `Exhausted ${Math.max(1, level)}` : NAMES[condition] ?? actionName(condition);
}

/** "Poisoned: Disadvantage on your attacks and checks." — or just the name for conditions with no rule. */
export function describeCondition(condition: string, level = 0): string {
  if (condition === "exhausted") {
    const steps = Math.max(1, level);
    return `${conditionName(condition, steps)}: −${steps * 2} to checks, saves and attacks. A long rest takes one level away; level 6 is death.`;
  }
  const name = conditionName(condition);
  const effect = EFFECTS[condition];
  return effect ? `${name}: ${effect}` : name;
}

export function readConditions(json: string): string[] {
  try {
    const parsed: unknown = JSON.parse(json);
    return Array.isArray(parsed) ? parsed.filter((item): item is string => typeof item === "string") : [];
  } catch {
    return [];
  }
}
