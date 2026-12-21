import { FolderOpen } from "lucide-react";
import type { ReactNode } from "react";

export function VideoFolderCard({
  title,
  count,
  children,
}: {
  title: string;
  count: number;
  children: ReactNode;
}) {
  return (
    <section className="folder-card">
      <header className="folder-head">
        <div className="folder-icon"><FolderOpen size={18} /></div>
        <div>
          <h2>{title}</h2>
          <p className="muted">{count} video{count === 1 ? "" : "s"} in this folder</p>
        </div>
      </header>
      <div className="video-grid">{children}</div>
    </section>
  );
}
