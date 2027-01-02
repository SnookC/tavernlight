import { laidOut, type WrittenThing } from "../lib/papers";

/** What's written down, shown as what it is: paper, a board, a stone. */
export function Written({ paper }: { paper: WrittenThing }) {
  return <figure className={`written written-${paper.kind}`} aria-label={`${paper.title}, word for word`}>
    <blockquote>{paper.text.split(/\n+/).map((line, index) => <p key={index}>{line}</p>)}</blockquote>
    {paper.signed && <figcaption>{paper.signed}</figcaption>}
  </figure>;
}

/** One paragraph of the story, with the letters and signs in it laid out. */
export function StoryParagraph({ text, papers }: { text: string; papers?: WrittenThing[] }) {
  const pieces = laidOut(text, papers);
  if (pieces.length === 1 && pieces[0]?.said !== undefined) return <p>{text}</p>;
  return <>{pieces.map((piece, index) => piece.paper ? <Written key={index} paper={piece.paper} /> : <p key={index}>{piece.said}</p>)}</>;
}
