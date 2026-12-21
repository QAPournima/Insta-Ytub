import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api, type Channel, type ChannelVideo } from "../api";
import { PageHeader, StatusBadge } from "../components/PageHeader";
import { matchesQuery, SearchField } from "../components/SearchField";

function embedSrc(video: ChannelVideo) {
  if (video.embed_url) return video.embed_url;
  if (video.external_content_id) return `https://www.youtube-nocookie.com/embed/${video.external_content_id}`;
  return null;
}

export function MonitoringPage() {
  const [channels, setChannels] = useState<Channel[]>([]);
  const [videos, setVideos] = useState<ChannelVideo[]>([]);
  const [selectedChannelId, setSelectedChannelId] = useState<string>("all");
  const [selectedFormat, setSelectedFormat] = useState<"all" | "video" | "short">("all");
  const [query, setQuery] = useState("");
  const [notice, setNotice] = useState("Loading official channel videos…");
  const [status, setStatus] = useState("Loading");

  async function load() {
    const [channelPayload, overview] = await Promise.all([api.channels(), api.analyticsOverview()]);
    setChannels(channelPayload.channels);
    setVideos(overview.videos || []);
    setStatus(overview.videos?.length ? `${overview.videos.length} monitored videos` : "No official snapshot");
    setNotice(overview.videos?.length ? "" : "Connect a channel and monitor its old videos to render official YouTube uploads here.");
  }

  useEffect(() => {
    load().catch((err: Error) => setNotice(err.message));
  }, []);

  async function refresh() {
    try {
      await api.refreshAnalytics();
      await load();
      setNotice("Official snapshots refreshed from YouTube.");
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Could not refresh official analytics.");
    }
  }

  const channelVideos = useMemo(
    () => (selectedChannelId === "all" ? videos : videos.filter((video) => video.channel_id === selectedChannelId)),
    [selectedChannelId, videos],
  );
  const visibleVideos = useMemo(
    () => channelVideos.filter((video) => {
      const formatMatch = selectedFormat === "all" || (video.content_format || "video") === selectedFormat;
      return formatMatch && matchesQuery(query, video.title);
    }),
    [channelVideos, selectedFormat, query],
  );
  const videoCount = channelVideos.filter((video) => (video.content_format || "video") === "video").length;
  const shortCount = channelVideos.filter((video) => video.content_format === "short").length;
  const views = visibleVideos.reduce((sum, video) => sum + (video.views || 0), 0);
  const likes = visibleVideos.reduce((sum, video) => sum + (video.likes || 0), 0);
  const comments = visibleVideos.reduce((sum, video) => sum + (video.comments || 0), 0);

  return (
    <>
      <PageHeader
        title="Channel Monitoring"
        description="Video-level monitoring for connected channels. Each card renders the live YouTube video with its official snapshot."
        actions={<StatusBadge label={videos.length ? `${videoCount} videos · ${shortCount} shorts` : status} tone={videos.length ? "empty" : "planned"} />}
      />
      <div className="row" style={{ marginBottom: 16 }}>
        <button className="btn" onClick={refresh}>Refresh official snapshots</button>
        <select
          value={selectedChannelId}
          onChange={(event) => setSelectedChannelId(event.target.value)}
          style={{ maxWidth: 280 }}
        >
          <option value="all">All connected channels</option>
          {channels.map((channel) => (
            <option key={channel.id} value={channel.id}>{channel.title}</option>
          ))}
        </select>
        <select
          value={selectedFormat}
          onChange={(event) => setSelectedFormat(event.target.value as "all" | "video" | "short")}
          style={{ maxWidth: 220 }}
        >
          <option value="all">All categories</option>
          <option value="video">YouTube videos</option>
          <option value="short">YouTube Shorts</option>
        </select>
        <SearchField value={query} onChange={setQuery} placeholder="Search by YouTube video name" />
      </div>
      <div className="grid cols-3">
        {[
          ["Views", views || (visibleVideos.length ? 0 : null)],
          ["Likes", likes || (visibleVideos.length ? 0 : null)],
          ["Comments", comments || (visibleVideos.length ? 0 : null)],
        ].map(([label, value]) => (
          <section className="card" key={String(label)}>
            <p className="muted">{label}</p>
            <div className="stat">{value ?? "—"}</div>
            <StatusBadge label={value == null ? "No official snapshot" : "Official YouTube snapshot"} />
          </section>
        ))}
      </div>
      {notice ? <div className="empty" style={{ marginTop: 16 }}>{notice}</div> : null}
      {visibleVideos.length ? (
        <div className="video-grid" style={{ marginTop: 16 }}>
          {visibleVideos.map((video) => {
            const src = embedSrc(video);
            const channel = channels.find((item) => item.id === video.channel_id);
            return (
              <article className="card stack video-card" key={video.id}>
                {src ? (
                  <iframe
                    className="yt-embed"
                    src={src}
                    title={video.title || "YouTube video"}
                    loading="lazy"
                    allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
                    allowFullScreen
                  />
                ) : (
                  <div className="empty">YouTube video id unavailable.</div>
                )}
                <div className="video-meta">
                  <h2>{video.title}</h2>
                  <p className="muted">
                    <span className={`badge ${video.content_format === "short" ? "short" : "video"}`}>
                      {video.content_format === "short" ? "YouTube Short" : "YouTube video"}
                    </span>
                  </p>
                  <p className="muted">{channel?.title || "Connected channel"} · {video.published_at ? new Date(video.published_at).toLocaleDateString() : "Publish date unavailable"}</p>
                  <p className="muted">
                    {video.views ?? "—"} views · {video.likes ?? "—"} likes · {video.comments ?? "—"} comments
                  </p>
                </div>
                <div className="row">
                  {video.url ? <a className="btn secondary" href={video.url} target="_blank" rel="noreferrer">Open on YouTube</a> : null}
                  {video.content_format === "short" ? (
                    <span className="muted">Already a Short</span>
                  ) : (
                    <Link className="btn" to={`/shorts?video=${video.id}`}>Create Part 1 to N</Link>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      ) : null}
    </>
  );
}
