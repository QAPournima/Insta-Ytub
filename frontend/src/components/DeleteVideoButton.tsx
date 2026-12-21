import { Trash2 } from "lucide-react";
import { useState } from "react";
import { api } from "../api";

export function DeleteVideoButton({
  renderId,
  onMoved,
}: {
  renderId: string;
  onMoved?: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function moveToBin() {
    setBusy(true);
    setError("");
    try {
      await api.moveToBin(renderId);
      onMoved?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not move this video to the bin.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="bin-action">
      <button className="btn danger compact" type="button" onClick={moveToBin} disabled={busy}>
        <Trash2 size={14} />
        {busy ? "Moving…" : "Move to bin"}
      </button>
      {error ? <p className="muted">{error}</p> : null}
    </div>
  );
}
