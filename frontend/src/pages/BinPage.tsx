import { useEffect, useState } from "react";
import { RotateCcw, Trash2 } from "lucide-react";
import { api, type CreatedVideo } from "../api";
import { PageHeader, StatusBadge } from "../components/PageHeader";

export function BinPage() {
  const [renders, setRenders] = useState<CreatedVideo[]>([]);
  const [notice, setNotice] = useState("Loading bin…");

  async function load() {
    const payload = await api.bin();
    setRenders(payload.renders);
    setNotice(payload.renders.length ? "" : "The bin is empty. Deleted studio videos stay here for 30 days.");
  }

  useEffect(() => {
    load().catch((err: Error) => setNotice(err.message));
  }, []);

  async function restore(renderId: string) {
    try {
      await api.restoreFromBin(renderId);
      await load();
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Could not restore this video.");
    }
  }

  return (
    <>
      <PageHeader
        title="Bin"
        description="Videos created in this studio stay in the bin for 30 days. After that they are permanently deleted."
        actions={<StatusBadge label={renders.length ? `${renders.length} in bin` : "Empty"} tone="empty" />}
      />
      {notice ? <div className="empty">{notice}</div> : null}
      <div className="video-grid">
        {renders.map((render) => (
          <article className="card stack video-card" key={render.id}>
            <video className="preview" src={render.preview_url} poster={render.poster_url} controls preload="metadata" />
            <div className="video-meta">
              <h2>{render.part_label || render.title}</h2>
              <p className="muted">
                {render.days_remaining ?? 0} day{(render.days_remaining ?? 0) === 1 ? "" : "s"} left before permanent delete
              </p>
            </div>
            <button className="btn" type="button" onClick={() => restore(render.id)}>
              <RotateCcw size={16} />
              Restore
            </button>
            <p className="muted bin-note">
              <Trash2 size={14} />
              Kept for 30 days, then removed from this studio.
            </p>
          </article>
        ))}
      </div>
    </>
  );
}
