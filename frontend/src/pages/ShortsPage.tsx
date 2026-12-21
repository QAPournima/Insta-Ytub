import { FormEvent, useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, type ChannelVideo } from "../api";
import { DeleteVideoButton } from "../components/DeleteVideoButton";
import { PageHeader, StatusBadge } from "../components/PageHeader";
import { VideoFolderCard } from "../components/VideoFolderCard";

type Clip = {
  render_id: string;
  part_label: string;
  preview_url: string;
  poster_url?: string;
  cta: string;
  duration_seconds: number;
  status: string;
};

type CreateState = "idle" | "working" | "error" | "done";

function isoDurationSeconds(value: string | null | undefined): number | null {
  if (!value) return null;
  const match = value.match(/PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?/);
  if (!match) return null;
  const hours = Number(match[1] || 0);
  const minutes = Number(match[2] || 0);
  const seconds = Number(match[3] || 0);
  return hours * 3600 + minutes * 60 + seconds;
}

function suggestedParts(durationSeconds: number | null): number {
  if (!durationSeconds || durationSeconds <= 0) return 1;
  return Math.max(1, Math.ceil(durationSeconds / 59));
}

export function ShortsPage() {
  const [params] = useSearchParams();
  const [videos, setVideos] = useState<ChannelVideo[]>([]);
  const [channelVideoId, setChannelVideoId] = useState(params.get("video") || "");
  const [title, setTitle] = useState("");
  const [fullVideoUrl, setFullVideoUrl] = useState("");
  const [partCount, setPartCount] = useState(3);
  const [platforms, setPlatforms] = useState<string[]>(["youtube", "instagram"]);
  const [file, setFile] = useState<File | null>(null);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [createState, setCreateState] = useState<CreateState>("idle");
  const [clips, setClips] = useState<Clip[]>([]);

  useEffect(() => {
    api.analyticsOverview()
      .then((overview) => {
        const longVideos = (overview.videos || []).filter((video) => video.content_format !== "short");
        setVideos(longVideos);
        const selected = longVideos.find((video) => video.id === (params.get("video") || ""));
        if (selected) {
          setChannelVideoId(selected.id);
          setTitle(selected.title || "");
          setFullVideoUrl(selected.url || "");
          setPartCount(suggestedParts(isoDurationSeconds(selected.duration)));
        } else if (params.get("video")) {
          setChannelVideoId("");
          setNotice("Choose a long YouTube video. Existing YouTube Shorts are not split again.");
        }
      })
      .catch((err: Error) => setNotice(err.message));
  }, [params]);

  const selectedVideo = useMemo(
    () => videos.find((video) => video.id === channelVideoId) || null,
    [channelVideoId, videos],
  );
  const selectedDuration = isoDurationSeconds(selectedVideo?.duration);
  const minimumParts = suggestedParts(selectedDuration);
  const working = createState === "working";

  function togglePlatform(platform: string) {
    setPlatforms((current) =>
      current.includes(platform) ? current.filter((item) => item !== platform) : [...current, platform],
    );
  }

  async function createParts() {
    if (!platforms.length) {
      setError("Choose at least one platform.");
      setCreateState("error");
      return;
    }
    if (!file && !channelVideoId) {
      setError("Choose a monitored YouTube video or upload the long source file.");
      setCreateState("error");
      return;
    }
    const resolvedUrl = fullVideoUrl.trim() || selectedVideo?.url || "";
    if (!resolvedUrl) {
      setError("Add the full YouTube video link so each part can send viewers to it.");
      setCreateState("error");
      return;
    }
    setCreateState("working");
    setError("");
    setNotice("");
    setClips([]);
    try {
      const result = await api.createShorts({
        title: title || selectedVideo?.title || "Long video shorts",
        partCount,
        fullVideoUrl: resolvedUrl,
        channelVideoId: file ? undefined : channelVideoId || undefined,
        platforms,
        file,
      });
      setClips(result.clips);
      setCreateState("done");
      setNotice(`Created ${result.clips.length} parts. Review them before publishing to ${result.platforms.join(" and ")}.`);
    } catch (err) {
      setCreateState("error");
      setError(err instanceof Error ? err.message : "Could not create the shorts.");
    }
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    await createParts();
  }

  return (
    <>
      <PageHeader
        title="Shorts and Reels Studio"
        description="Turn one long YouTube video into attractive Part 1 to Part N clips for YouTube Shorts and Instagram Reels. Existing YouTube Shorts stay out of this split. Each part asks viewers to watch the full video and includes the original link."
        actions={<StatusBadge label={working ? "Creating parts" : "9:16 multi-platform"} tone="empty" />}
      />
      {selectedVideo ? (
        <section className="card source-preview" style={{ marginBottom: 16 }}>
          {selectedVideo.embed_url ? (
            <iframe
              className="yt-embed"
              src={selectedVideo.embed_url}
              title={selectedVideo.title || "Selected YouTube video"}
              allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
              allowFullScreen
            />
          ) : (
            <img
              className="yt-embed"
              src={selectedVideo.thumbnail_url || ""}
              alt={selectedVideo.title || "Selected YouTube video"}
            />
          )}
          <div className="video-meta">
            <h2>{selectedVideo.title}</h2>
            <p><span className="badge video">YouTube video</span></p>
            <p className="muted">
              {selectedDuration ? `${Math.round(selectedDuration)} seconds` : "Duration unavailable"} · {minimumParts} part{minimumParts === 1 ? "" : "s"} planned
            </p>
            {selectedVideo.url ? (
              <p className="muted">
                Full video: <a href={selectedVideo.url} target="_blank" rel="noreferrer">{selectedVideo.url}</a>
              </p>
            ) : null}
          </div>
        </section>
      ) : null}
      <form className="card stack" onSubmit={onSubmit}>
        <label>
          Monitored long YouTube video
          <select
            value={channelVideoId}
            disabled={working}
            onChange={(event) => {
              const next = videos.find((video) => video.id === event.target.value);
              setChannelVideoId(event.target.value);
              if (next) {
                setTitle(next.title || "");
                setFullVideoUrl(next.url || "");
                setPartCount(suggestedParts(isoDurationSeconds(next.duration)));
              }
            }}
          >
            <option value="">Select a channel video</option>
            {videos.map((video) => (
              <option key={video.id} value={video.id}>{video.title}</option>
            ))}
          </select>
        </label>
        <label>
          Or upload the long video file
          <input type="file" accept="video/*" disabled={working} onChange={(event) => setFile(event.target.files?.[0] || null)} />
        </label>
        <label>
          Title
          <input value={title} disabled={working} onChange={(event) => setTitle(event.target.value)} placeholder="Master the Art of Test Environment Setup" />
        </label>
        <label>
          Full YouTube video link
          <input value={fullVideoUrl} disabled={working} onChange={(event) => setFullVideoUrl(event.target.value)} placeholder="https://www.youtube.com/watch?v=" />
        </label>
        <label>
          Number of parts
          <input
            type="number"
            min={minimumParts}
            max={60}
            disabled={working}
            value={partCount}
            onChange={(event) => setPartCount(Math.max(minimumParts, Number(event.target.value) || minimumParts))}
          />
        </label>
        {selectedDuration ? (
          <p className="muted">
            This video is {Math.round(selectedDuration)} seconds. Use at least {minimumParts} part{minimumParts === 1 ? "" : "s"} so each clip stays under 59 seconds and can post as a Short or Reel.
          </p>
        ) : (
          <p className="muted">Each part stays under 59 seconds, numbered Part 1 to Part N, with the full YouTube link on screen.</p>
        )}
        <div className="row">
          <label className="row">
            <input type="checkbox" checked={platforms.includes("youtube")} disabled={working} onChange={() => togglePlatform("youtube")} />
            YouTube Shorts
          </label>
          <label className="row">
            <input type="checkbox" checked={platforms.includes("instagram")} disabled={working} onChange={() => togglePlatform("instagram")} />
            Instagram Reels
          </label>
        </div>
        <button className="btn" type="submit" disabled={working}>{working ? "Creating parts…" : "Create Part 1 to Part N"}</button>
        {notice && createState !== "error" ? <p className="muted">{notice}</p> : null}
      </form>
      {working ? (
        <section className="status-panel working">
          <h2>Creating 1 video</h2>
          <p className="muted">
            Cutting {title || selectedVideo?.title || "the selected video"} into Part 1 to Part {partCount}. This can take a few minutes.
          </p>
        </section>
      ) : null}
      {createState === "error" ? (
        <section className="status-panel error">
          <h2>Could not create the video</h2>
          <p className="muted">{error}</p>
          <button className="btn" type="button" onClick={() => createParts()}>Retry</button>
        </section>
      ) : null}
      {clips.length ? (
        <div style={{ marginTop: 16 }}>
          <VideoFolderCard title={title || selectedVideo?.title || "Created Shorts"} count={clips.length}>
            {clips.map((clip) => (
              <article className="card stack video-card" key={clip.render_id}>
                <video className="short-preview" src={clip.preview_url} poster={clip.poster_url} controls preload="metadata" />
                <div className="video-meta">
                  <h2>{clip.part_label}</h2>
                  <p className="muted">{clip.duration_seconds.toFixed(1)}s · {clip.status}</p>
                  <p className="muted">{clip.cta}</p>
                </div>
                <Link className="btn secondary" to="/review">Open review queue</Link>
                <DeleteVideoButton
                  renderId={clip.render_id}
                  onMoved={() => setClips((current) => current.filter((item) => item.render_id !== clip.render_id))}
                />
              </article>
            ))}
          </VideoFolderCard>
        </div>
      ) : null}
    </>
  );
}
