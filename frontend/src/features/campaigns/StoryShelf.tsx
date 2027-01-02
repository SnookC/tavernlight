import { useEffect, useState } from "react";
import { getJson } from "../../lib/api";
import type { ReadyStory } from "../../types";

export const loadStories = () => getJson<ReadyStory[]>("/stories");

/** The ready-made adventures, asked for once each time a shelf is opened. */
export function useStories(load: () => Promise<ReadyStory[]> = loadStories, wanted = true): ReadyStory[] | null {
  const [stories, setStories] = useState<ReadyStory[] | null>(null);
  useEffect(() => {
    if (!wanted) return;
    let here = true;
    void load().then((found) => { if (here) setStories(found); }, () => { if (here) setStories([]); });
    return () => { here = false; };
    // The loader is the same request every time.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [wanted]);
  return stories;
}

/** Every book to pick from, or only those for the mood you're in. Says what each is about and nothing it hides. */
export function StoryShelf({ stories, chosen, onChoose, playing }: {
  stories: ReadyStory[] | null;
  chosen: number | null;
  onChoose: (story: ReadyStory) => void;
  /** The one this campaign is in the middle of. */
  playing?: number | null;
}) {
  const [mood, setMood] = useState("");
  if (stories === null) return <p className="empty-note" role="status">Fetching the adventures...</p>;
  if (stories.length === 0) return <p className="empty-note" role="alert">The adventures couldn't be loaded. Close this and try again.</p>;
  const moods = [...new Set(stories.flatMap((story) => story.moods ?? []))];
  const shown = mood ? stories.filter((story) => story.moods?.includes(mood)) : stories;
  const away = stories.find((story) => story.number === chosen && !shown.includes(story));
  return (<>
    {moods.length > 1 && <div className="story-moods" role="group" aria-label="What do you feel like?">
      {["", ...moods].map((one) => <button type="button" key={one} className="secondary" aria-pressed={mood === one} onClick={() => setMood(one)}>{one || "All"}</button>)}
    </div>}
    {away && <p className="hint" role="status">Chosen so far: {away.title}.</p>}
    <fieldset className="story-shelf">
      <legend className="sr-only">Ready-made adventures</legend>
      {shown.map((story) => (
        <label key={story.number} className="story-card">
          <input type="radio" name="ready-story" checked={chosen === story.number} disabled={playing === story.number}
            onChange={() => onChoose(story)} />
          <span className="story-card-text">
            <strong>{story.title}</strong>
            <small>Best from level {story.level} · {story.kind}{playing === story.number ? " · playing now" : story.finished ? " · finished before" : ""}</small>
            <span>{story.blurb}</span>
          </span>
        </label>
      ))}
    </fieldset>
  </>);
}
