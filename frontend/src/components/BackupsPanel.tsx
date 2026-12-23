import { useEffect, useState } from "react";
import { errorMessage } from "../lib/api";

export interface Backup { name: string; size: number; modified: number }

function label(backup: Backup): string {
  const saved = /saved-(\d{4})-(\d{2})-(\d{2})-(\d{2})(\d{2})\d{2}\.db$/.exec(backup.name);
  if (saved) {
    const when = new Date(Number(saved[1]), Number(saved[2]) - 1, Number(saved[3]));
    return `${when.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" })}, ${saved[4]}:${saved[5]} (saved by you)`;
  }
  const day = /(\d{4})-(\d{2})-(\d{2})\.db$/.exec(backup.name);
  const date = day ? new Date(Number(day[1]), Number(day[2]) - 1, Number(day[3])) : new Date(backup.modified * 1000);
  const text = date.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
  return backup.name.includes("before-restore") ? `${text} (before a restore)` : text;
}

/** The daily copies of the save, and a way back to one of them. */
export function BackupsPanel({ load, onRestore, onBackUp }: {
  load: () => Promise<Backup[]>;
  onRestore: (name: string) => Promise<string>;
  onBackUp?: () => Promise<void>;
}) {
  const [saving, setSaving] = useState(false);
  const [backups, setBackups] = useState<Backup[] | null>(null);
  const [asking, setAsking] = useState<Backup | null>(null);
  const [message, setMessage] = useState("");
  async function backUpNow() {
    if (!onBackUp) return;
    setSaving(true);
    try {
      await onBackUp();
      setBackups(await load());
      setMessage("Backed up. You can come back to this moment from the list above.");
    } catch (error) {
      setMessage(errorMessage(error));
    } finally {
      setSaving(false);
    }
  }
  useEffect(() => {
    let live = true;
    load().then((items) => { if (live) setBackups(items); }).catch((error) => { if (live) { setBackups([]); setMessage(errorMessage(error)); } });
    return () => { live = false; };
  }, [load]);
  async function confirm(backup: Backup) {
    setAsking(null);
    try {
      setMessage(await onRestore(backup.name));
    } catch (error) {
      setMessage(errorMessage(error));
    }
  }
  if (backups === null) return <p className="muted">Looking for backups…</p>;
  return (
    <div className="backups-panel">
      <p className="muted">Your save is copied once a day, and the last seven days are kept. You can also keep a copy yourself, say before a risky choice (the last ten are kept).</p>
      {onBackUp && <button type="button" className="secondary" disabled={saving} onClick={() => void backUpNow()}>
        {saving ? "Backing up..." : "Back up now"}</button>}
      {backups.length === 0 && <p className="muted">No backups yet: the first backup is made the next time Tavernlight starts.</p>}
      <ul>
        {backups.map((backup) => (
          <li key={backup.name}>
            <span>{label(backup)}</span>
            <small>{Math.max(1, Math.round(backup.size / 1024))} KB</small>
            <button type="button" className="secondary" onClick={() => setAsking(backup)}>Restore</button>
          </li>
        ))}
      </ul>
      {asking && (
        <div className="backup-confirm" role="alert">
          <p>This will replace your current save with the one from {label(asking)} the next time Tavernlight starts. Your current save is kept in the backups folder first.</p>
          <button type="button" className="danger-button" onClick={() => void confirm(asking)}>Yes, restore {label(asking)}</button>
          <button type="button" className="secondary" onClick={() => setAsking(null)}>Cancel</button>
        </div>
      )}
      {message && <p className="backup-message">{message}</p>}
    </div>
  );
}
