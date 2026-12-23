import { ImagePlus, X } from "lucide-react";

/** A picture the player picks for a party member: shown on their card, changed or removed there. */
export function Portrait({ name, src, onUpload, onRemove }: {
  name: string;
  src?: string;
  onUpload?: (file: File) => Promise<void>;
  onRemove?: () => Promise<void>;
}) {
  if (!src && !onUpload) return null;
  const label = src ? `Change ${name}'s portrait` : `Add a portrait for ${name}`;
  return (
    <div className="portrait">
      {src && <img src={src} alt={name} />}
      {onUpload && <div className="portrait-actions">
        <label className="link-button">
          <ImagePlus size={14} aria-hidden="true" /> {src ? "Change" : "Add a portrait"}
          <input type="file" accept="image/png,image/jpeg,image/webp" aria-label={label} hidden
            onChange={(event) => {
              const file = event.target.files?.[0];
              event.target.value = "";
              if (file) void onUpload(file);
            }} />
        </label>
        {src && onRemove && <button type="button" className="link-button" aria-label={`Remove ${name}'s portrait`}
          onClick={() => void onRemove()}><X size={14} aria-hidden="true" /> Remove</button>}
      </div>}
    </div>
  );
}
