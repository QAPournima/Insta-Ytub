import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, type Channel, type ChannelVideo } from "../api";
import { PageHeader, StatusBadge } from "../components/PageHeader";

export function OverviewPage() {
  const [channels, setChannels] = useState<Channel[]>([]);
  const [videos, setVideos] = useState<ChannelVideo[]>([]);
  const [reviewCount, setReviewCount] = useState(0);
  const [publishCount, setPublishCount] = useState(0);
  const [backend, setBackend] = useState("Checking backend…");

  useEffect(() => {
    Promise.all([api.health(), api.channels(), api.analyticsOverview(), api.reviewQueue(), api.publishJobs()])
      .then(([health, channelPayload, overview, review, publishing]) => {
        setBackend(`API ${health.status}, Postgres ${health.postgres}, Redis ${health.redis}`);
        setChannels(channelPayload.channels);
        setVideos(overview.videos || []);
        setReviewCount(review.items.length);
        setPublishCount(publishing.jobs.length);
      })
      .catch((err: Error) => setBackend(err.message));
  }, []);

  return (
    <>
      <PageHeader
        title="Overview"
        description="Connected channels and the latest official content snapshots for each account."
        actions={<Link className="btn" to="/channels">Connect a channel</Link>}
      />
      <div className="grid cols-3">
        <section className="card">
          <p className="muted">Connected channels</p>
          <div className="stat">{channels.length}</div>
          <StatusBadge label={channels.length ? "Connected" : "None connected"} tone="empty" />
        </section>
        <section className="card">
          <p className="muted">Awaiting review</p>
          <div className="stat">{reviewCount}</div>
          <StatusBadge label={reviewCount ? "Needs review" : "No videos ready"} tone="empty" />
        </section>
        <section className="card">
          <p className="muted">Published jobs</p>
          <div className="stat">{publishCount}</div>
          <StatusBadge label={publishCount ? "Jobs recorded" : "No live publishes"} tone="empty" />
        </section>
      </div>

      <section style={{ marginTop: 24 }}>
        <div className="row" style={{ justifyContent: "space-between", marginBottom: 12 }}>
          <h2 style={{ margin: 0 }}>Connected channels</h2>
          <Link className="btn secondary" to="/monitoring">Open Channel Monitoring</Link>
        </div>
        {channels.length === 0 ? (
          <div className="empty">No channels connected yet. Connect YouTube to load official channel and video snapshots.</div>
        ) : (
          <div className="channel-grid">
            {channels.map((channel) => {
              const channelVideos = videos.filter((video) => video.channel_id === channel.id);
              const performance = channel.profile?.performance || {};
              const preview = channelVideos.slice(0, 3);
              return (
                <article className="card stack channel-card" key={channel.id}>
                  <div className="row" style={{ justifyContent: "space-between" }}>
                    <div>
                      <h2>{channel.title}</h2>
                      <p className="muted">{channel.platform} · {channel.niche || "Niche pending"}</p>
                    </div>
                    <StatusBadge label={channel.connection_status} />
                  </div>
                  <p className="muted">
                    {performance.subscriber_count ?? "—"} subscribers · {performance.video_count ?? channelVideos.length} videos
                  </p>
                  <p className="muted">
                    Snapshot: {performance.views ?? channelVideos.reduce((sum, video) => sum + (video.views || 0), 0)} views · {performance.likes ?? "—"} likes · {performance.comments ?? "—"} comments
                  </p>
                  <div className="thumb-row">
                    {preview.length ? preview.map((video) => (
                      <img
                        key={video.id}
                        src={video.thumbnail_url || (video.external_content_id ? `https://i.ytimg.com/vi/${video.external_content_id}/hqdefault.jpg` : "")}
                        alt={video.title || "Channel video"}
                      />
                    )) : <p className="muted">No monitored videos yet.</p>}
                  </div>
                  <Link className="btn" to="/monitoring">View videos</Link>
                </article>
              );
            })}
          </div>
        )}
      </section>

      <div className="grid cols-2" style={{ marginTop: 16 }}>
        <section className="card stack">
          <h2>Start here</h2>
          <p className="muted">Each connected channel keeps its own videos, niche, and official snapshots. Monitoring stays separate per account.</p>
          <div className="row">
            <Link className="btn" to="/channels">Open Connected Channels</Link>
            <Link className="btn secondary" to="/input">Upload source material</Link>
          </div>
        </section>
        <section className="card stack">
          <h2>Build status</h2>
          <p className="muted">{backend}. Overview shows only connected channels and official snapshots. Sample metrics are not shown.</p>
        </section>
      </div>
    </>
  );
}
