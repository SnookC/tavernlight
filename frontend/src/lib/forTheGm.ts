/** A player who's new to this types "Can I turn into a bird?" where the moves go, and some sailor in the story answers.
 *  This tells a question across the table from something the hero says or does. */

const ASKS = /^(?:so,? |ok,? |okay,? |and |but |wait,? |um,? )?(?:how (?:do|does|can|would|should|many|much|long|often)|what(?:'s| is| are| does| do| can| should| could| happens| kind| level)|which|when (?:do|does|can)|why (?:do|does|can'?t|did)|can|could|may|do|does|am|is|are|should|would)\b/i;

/** Words that only the people at the table use. */
const TABLE = /\b(?:level(?:s|ing)?|level up|druid|cleric|wizard|sorcerer|warlock|paladin|barbarian|rogue|ranger|monk|bard|fighter|class|subclass|spells?|cantrips?|slots?|ritual|concentrat\w+|d(?:4|6|8|10|12|20)s?|dice|die roll|rolls?|dc|modifiers?|proficien\w+|expertise|(?:dis)?advantage|saving throws?|death saves?|hit ?(?:points?|dice|die)|hp|ac|armou?r class|xp|experience points?|milestones?|initiative|actions?|bonus actions?|reactions?|sneak attack|wild ?shape|rage|inspiration|smite|lay on hands|channel divinity|focus points?|sorcery points?|metamagic|invocations?|feats?|backgrounds?|skills?|stats?|ability scores?|strength|dexterity|constitution|wisdom|charisma|(?:short|long) rests?|attune\w*|conditions?|exhaustion|prone|grappled?|character(?: sheet)?|my hero|party sheet|journal|the rules?|this game|the game|dungeons (?:and|&) dragons|d&d|dnd|mastery|finesse|versatile)\b/i;

/** What a beginner asks without any of those words. */
const LOST = /\bwhat (?:can|should|could|do|must) i do\b(?! for\b)|\bhow do i (?:play|fight|attack|heal|rest|cast|win|start|begin|use|equip|get better|get stronger|make money|save)\b|\bwhat am i supposed to\b|\bcan i (?:turn|change|transform) into\b|\b(?:which|what) (?:is|would be|one is) (?:the )?(?:easier|easiest|better|best|safer|safest|smarter)\b|\bwhat (?:are|is) my (?:options|abilities|powers|goal)\b/i;

/** Somebody's being spoken to, or the hero is doing something. */
const TO_SOMEBODY = /["“”]|\byou(?:r|rs|'re|'ve|'ll)?\b|^(?:i|we)\b(?!'m (?:new|confused|lost|not sure))/i;

export function isForTheGm(words: string): boolean {
  const said = words.trim().replace(/[‘’]/g, "'");
  if (!said || said.length > 240 || TO_SOMEBODY.test(said)) return false;
  return said.split(/(?<=[.?!])\s+/).some((sentence) =>
    ASKS.test(sentence) && (LOST.test(sentence) || TABLE.test(sentence)));
}
