import { Download, NotebookPen, Power } from "lucide-react";
import { useEffect, useState } from "react";
import { getJson, postJson } from "../lib/api";

type Alive = { app: string; version: string; vault_dir: string | null; can_quit: boolean; update_error?: string | null };
type UpdateStatus = { current: string; latest: string; available: boolean; notes?: string; error?: string };

const LOOK_AGAIN = 10 * 60_000;

/**
 * Desktop-only controls. Keeps the local app awake while this window is open
 * (it closes itself a while after the window is closed), shows where the
 * Obsidian vault lives, and offers a Quit button.
 */
export function DesktopControls({ onNotice }: { onNotice: (message: string) => void }) {
  const [alive, setAlive] = useState<Alive | null>(null);
  const [stopped, setStopped] = useState<string | null>(null);
  const [update, setUpdate] = useState<UpdateStatus | null>(null);

  useEffect(() => {
    let cancelled = false;
    const ping = () => getJson<Alive>("/desktop/alive")
      .then((value) => {
        if (cancelled) return;
        setAlive(value);
        if (value.update_error) onNotice(value.update_error);
      })
      .catch(() => {});
    void ping();
    // Runs even when the window is minimised, unlike the health check.
    const timer = window.setInterval(ping, 60_000);
    return () => { cancelled = true; window.clearInterval(timer); };
  }, []);

  useEffect(() => {
    if (!alive?.can_quit) return;
    let cancelled = false;
    let asked = 0;
    const check = (fresh = false) => {
      asked = Date.now();
      return getJson<UpdateStatus>(`/desktop/update${fresh ? "?force=true" : ""}`)
        .then((value) => { if (!cancelled) setUpdate(value); })
        .catch(() => {});
    };
    // Coming back to the window looks again, so a new version shows without a restart.
    const back = () => { if (Date.now() - asked > LOOK_AGAIN) void check(true); };
    void check();
    const timer = window.setInterval(() => void check(), 3_600_000);
    window.addEventListener("focus", back);
    return () => { cancelled = true; window.clearInterval(timer); window.removeEventListener("focus", back); };
  }, [alive?.can_quit]);

  if (!alive) return null;

  async function showVault() {
    if (!alive?.vault_dir) return;
    try {
      await navigator.clipboard.writeText(alive.vault_dir);
      onNotice("Vault folder copied. In Obsidian choose 'Open folder as vault' and paste it.");
    } catch {
      onNotice(`Your Obsidian vault is at ${alive.vault_dir}`);
    }
  }

  async function quit() {
    if (!window.confirm("Close Tavernlight? Your game is already saved.")) return;
    try { await postJson("/desktop/shutdown"); } catch { /* it may stop before answering */ }
    setStopped("Tavernlight has stopped. You can close this window.");
    window.setTimeout(() => window.close(), 400);
  }

  async function installUpdate() {
    if (!update) return;
    const notes = update.notes ? `\n\n${update.notes}` : "";
    if (!window.confirm(`Update Tavernlight from ${update.current} to ${update.latest}?${notes}\n\n`
      + "Tavernlight will close, update, and reopen by itself in about a minute. Your saves and vault are kept.")) return;
    try {
      await postJson("/desktop/update");
      setStopped(`Updating to ${update.latest}. Tavernlight will reopen by itself in about a minute.`);
      window.setTimeout(() => window.close(), 4000);
    } catch (error) {
      onNotice(error instanceof Error ? error.message : String(error));
    }
  }

  if (stopped) {
    return <div className="desktop-stopped" role="status">{stopped}</div>;
  }

  return <>
    {update?.available && <button type="button" className="update-button" onClick={() => void installUpdate()}
      title={`You have ${update.current}`}><Download size={17} /><span>Update to {update.latest}</span></button>}
    {alive.vault_dir && <button type="button" onClick={() => void showVault()} title={alive.vault_dir}>
      <NotebookPen size={17} /><span>Vault</span></button>}
    {alive.can_quit && <button type="button" className="icon-button settings-button" onClick={() => void quit()} aria-label="Quit Tavernlight" title={`Quit Tavernlight ${alive.version}`}>
      <Power size={17} /></button>}
  </>;
}
