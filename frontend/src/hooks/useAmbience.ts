import { useEffect, useRef, useState } from "react";
import { AmbiencePlayer, ambienceLayers, ambienceOn, type Scene } from "../lib/ambience";

/** Background sound that follows the scene, while the Ambience switch is on. */
export function useAmbience(scene: Scene): void {
  const [on, setOn] = useState(ambienceOn);
  const player = useRef<AmbiencePlayer | null>(null);
  const key = JSON.stringify(ambienceLayers(scene));

  useEffect(() => {
    const changed = (event: Event) => setOn(Boolean((event as CustomEvent<boolean>).detail));
    window.addEventListener("tavernlight-ambience", changed);
    return () => window.removeEventListener("tavernlight-ambience", changed);
  }, []);

  useEffect(() => {
    if (!on) {
      player.current?.stop();
      player.current = null;
      return undefined;
    }
    player.current ??= new AmbiencePlayer();
    // Browsers keep sound silent until the first click or key press.
    const wake = () => player.current?.resume();
    window.addEventListener("pointerdown", wake);
    window.addEventListener("keydown", wake);
    return () => {
      window.removeEventListener("pointerdown", wake);
      window.removeEventListener("keydown", wake);
    };
  }, [on]);

  useEffect(() => {
    if (on) player.current?.play(JSON.parse(key));
  }, [on, key]);

  useEffect(() => () => { player.current?.stop(); player.current = null; }, []);
}
