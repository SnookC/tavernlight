/** Something that stands written in the story: a letter, a sign, a page, an inscription. */
export type WrittenThing = {
  turn: number;
  kind: "letter" | "card" | "page" | "sign" | "stone" | "map";
  title: string;
  text: string;
  signed: string;
  raw: string;
  where: string;
};

export type Piece = { said: string; paper?: undefined } | { said?: undefined; paper: WrittenThing };

/** A paragraph with what's written in it taken out of the line and laid on the table, wherever the sentence ends with it. */
export function laidOut(paragraph: string, papers: WrittenThing[] | undefined): Piece[] {
  const pieces: Piece[] = [];
  let rest = paragraph;
  for (const paper of inOrder(paragraph, papers)) {
    const at = rest.indexOf(paper.raw);
    if (at < 1) continue;
    const after = rest.slice(at + paper.raw.length).replace(/^[”"]/, "");
    // “To the twelve who stayed”, and below it, smaller: that sentence isn't over, so it stays in one piece.
    if (/^\s*[,;:—–-]|^\s+[a-z]/.test(after)) continue;
    const before = rest.slice(0, at).replace(/[“"]\s*$/, "").trimEnd().replace(/[,;]$/, "");
    if (before) pieces.push({ said: /[:.!?”"]$/.test(before) ? before : `${before}:` });
    pieces.push({ paper });
    rest = after.replace(/^\s*[.!?](?=\s|$)/, "").trim();
  }
  if (rest) pieces.push({ said: rest });
  return pieces;
}

function inOrder(paragraph: string, papers: WrittenThing[] | undefined): WrittenThing[] {
  return (papers ?? []).filter((one) => one.raw && paragraph.includes(one.raw))
    .sort((one, other) => paragraph.indexOf(one.raw) - paragraph.indexOf(other.raw));
}
