export type Rule = { title: string; group: string; text: string };
export type Section = { title: string; points: string[] };

const plain = (words: string) => words.toLowerCase().replace(/[‘’]/g, "'").replace(/armour/g, "armor");

/** What the guide has under a word: the rules named so first, then the rules that speak of it, then the game's own ways. */
export function lookUp(sought: string, rules: Rule[], sections: Section[]): { rules: Rule[]; points: { section: string; point: string }[] } | null {
  const words = plain(sought).split(/[^a-z0-9']+/).filter((word) => word.length > 1);
  if (!words.length) return null;
  const at = (text: string, word: string) => new RegExp(`\\b${word.replace(/'/g, "'?")}`).test(text);
  const rank = (rule: Rule) => {
    const title = plain(rule.title);
    if (title.startsWith(words.join(" "))) return 0;
    if (words.every((word) => at(title, word))) return 1;
    return words.every((word) => at(`${title} ${plain(rule.text)}`, word)) ? 2 : 9;
  };
  const points = sections.flatMap((section) => section.points
    .filter((point) => words.every((word) => at(plain(point), word)))
    .map((point) => ({ section: section.title, point })));
  return {
    rules: rules.map((rule) => ({ rule, rank: rank(rule) })).filter((one) => one.rank < 9)
      .sort((a, b) => a.rank - b.rank).slice(0, 12).map((one) => one.rule),
    points: points.slice(0, 8)
  };
}
