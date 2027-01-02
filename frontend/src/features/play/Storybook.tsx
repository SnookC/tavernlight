import { useEffect, useMemo, useRef } from "react";
import { StoryParagraph } from "../../components/Written";
import type { WrittenThing } from "../../lib/papers";
import type { Turn } from "../../types";

type Page = { key: string; kind: "told" | "mine"; text: string };

function pagesOf(turns: Turn[], draft: string, asTold: (text: string) => string): Page[] {
  const pages: Page[] = [];
  for (const turn of turns) {
    if (turn.speaker === "DM") pages.push({ key: `t${turn.id}`, kind: "told", text: asTold(turn.content) });
    else if (turn.speaker === "Player") pages.push({ key: `t${turn.id}`, kind: "mine", text: turn.content });
  }
  if (draft) pages.push({ key: "draft", kind: "told", text: asTold(draft) });
  return pages;
}

/** Only the story, page after page. What the player did stands between, as a line of their own. */
export function Storybook({ title, place, when, turns, draft, waiting, asTold, papers, onOlder }: {
  title: string; place: string; when: string; turns: Turn[]; draft: string; waiting: string;
  asTold: (text: string) => string; papers?: WrittenThing[]; onOlder?: () => void;
}) {
  const pages = useMemo(() => pagesOf(turns, draft, asTold), [turns, draft, asTold]);
  const last = useRef<HTMLDivElement>(null);
  const newest = pages[pages.length - 1]?.key;
  useEffect(() => { last.current?.scrollIntoView?.({ block: "start", behavior: "smooth" }); }, [newest]);
  return <section className="storybook" aria-label="The story so far">
    <div className="storybook-page">
      <header><h2>{title}</h2><p>{[place, when].filter(Boolean).join(" · ")}</p></header>
      {onOlder && <button type="button" className="link-button" onClick={onOlder}>The pages before</button>}
      {pages.map((page, index) => <div key={page.key} ref={index === pages.length - 1 ? last : undefined} className={page.kind === "mine" ? "storybook-mine" : index === 0 ? "storybook-told first" : "storybook-told"}>
        {page.text.split(/\n{2,}/).map((part) => part.trim()).filter(Boolean).map((part, at) => page.kind === "told" && page.key !== "draft" ? <StoryParagraph key={at} text={part} papers={papers} /> : <p key={at}>{part}</p>)}</div>)}
      {waiting && <p className="storybook-waiting" role="status">{waiting}</p>}
    </div>
  </section>;
}
