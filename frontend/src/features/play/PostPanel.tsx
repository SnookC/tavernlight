import { Mail, MailOpen } from "lucide-react";
import { useState } from "react";
import { PanelTitle } from "../../components/PanelTitle";
import { Written } from "../../components/Written";
import type { Post, PostLetter } from "../../types";

export type PostHandlers = { send: (to: string, text: string) => Promise<void>; read: (id: number) => Promise<void> };

const RECENT = 3;
const LONGEST = 1200;

const asPaper = (one: PostLetter) => ({ turn: 0, kind: "letter" as const, title: one.title, text: one.text, signed: one.signed, raw: one.text, where: "" });

/** Write to somebody you've met. The coach takes it, and a few days later there's an answer. */
function LetterForm({ post, to, onSend, onDone, disabled }: {
  post: Post; to?: string; onSend: PostHandlers["send"]; onDone?: () => void; disabled?: boolean;
}) {
  const [who, setWho] = useState(to ?? "");
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const chosen = post.people.some((one) => one.name === who) ? who : post.people[0]?.name ?? "";
  const go = async () => {
    setBusy(true);
    setError("");
    try { await onSend(chosen, text.trim()); setText(""); onDone?.(); } catch (reason: unknown) { setError(String((reason as Error)?.message ?? reason)); }
    setBusy(false);
  };
  if (!post.people.length) return <p className="quiet">{post.on_the_way.length ? "Nobody else to write to just now." : "You can write to people you've met, once you've moved on from them."}</p>;
  return <form className="letter-form" onSubmit={(event) => { event.preventDefault(); void go(); }}>
    <label><span>To</span>
      <select value={chosen} onChange={(event) => setWho(event.target.value)}>{post.people.map((one) => <option key={one.name} value={one.name}>{one.name} ({one.attitude})</option>)}</select></label>
    <label><span>Your letter</span>
      <textarea rows={5} value={text} maxLength={LONGEST} placeholder="Ask something, tell something, or say you're sorry." onChange={(event) => setText(event.target.value)} /></label>
    <div><small>{post.why_not || `The coach takes ${post.price}. An answer takes a day or three.`}</small>
      <button type="submit" className="secondary" disabled={disabled || busy || !text.trim() || Boolean(post.why_not)}>{busy ? "Sealing it..." : "Send it"}</button></div>
    {error && <p role="alert" className="error-text">{error}</p>}
  </form>;
}

/** The post: what has come, what's on its way, and a sheet of paper. */
export function PostPanel({ post, handlers, disabled }: { post: Post | undefined; handlers: PostHandlers; disabled?: boolean }) {
  const [all, setAll] = useState(false);
  const [writing, setWriting] = useState(false);
  if (!post || !(post.letters.length || post.on_the_way.length || post.people.length)) return null;
  const shown = all ? post.letters : post.letters.slice(0, RECENT);
  return <section className="rail-panel">
    <PanelTitle id="post" icon={<Mail size={16} aria-hidden="true" />}>Your post</PanelTitle>
    {shown.length > 0 && <ul className="papers" aria-label="Letters that came">
      {shown.map((one) => <li key={one.id}>
        <strong>{one.title}{one.new && <em className="new-mark"> new</em>}</strong>
        <small>Day {one.day}{one.mine && <> · You wrote: {one.mine}</>}</small>
        <Written paper={asPaper(one)} />
      </li>)}
    </ul>}
    {!all && post.letters.length > RECENT && <button type="button" className="chronicle-more" onClick={() => setAll(true)}>Show all {post.letters.length}</button>}
    {post.on_the_way.map((one) => <p key={one.to} className="quiet">To {one.to}, since day {one.day}: “{one.text.length > 120 ? `${one.text.slice(0, 117)}...` : one.text}”</p>)}
    {writing ? <LetterForm post={post} onSend={handlers.send} onDone={() => setWriting(false)} disabled={disabled} />
      : <button type="button" className="secondary" onClick={() => setWriting(true)}>Write a letter</button>}
  </section>;
}

/** A letter that has just come. It waits, sealed, where the story is. */
export function PostCard({ post, handlers, disabled }: { post: Post | undefined; handlers: PostHandlers; disabled?: boolean }) {
  const [open, setOpen] = useState<PostLetter | null>(null);
  const [answering, setAnswering] = useState(false);
  const letter = open ?? post?.letters.filter((one) => one.new).at(-1);
  if (!post || !letter) return null;
  const putAway = () => { setOpen(null); setAnswering(false); };
  return <section className="offers-card letter-card" aria-label={letter.title}>
    <h3><MailOpen size={15} aria-hidden="true" /> {letter.title}
      <button type="button" className="link-button" aria-expanded={Boolean(open)} onClick={() => { if (open) { putAway(); return; } setOpen(letter); void handlers.read(letter.id).catch(() => undefined); }}>{open ? "Put it away" : "Open it"}</button></h3>
    {open && <>
      <Written paper={asPaper(open)} />
      {answering ? <LetterForm post={post} to={open.from} onSend={handlers.send} onDone={putAway} disabled={disabled} />
        : post.people.some((one) => one.name === open.from) && <button type="button" className="secondary" onClick={() => setAnswering(true)}>Answer it</button>}
    </>}
  </section>;
}
