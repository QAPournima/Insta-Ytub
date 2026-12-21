import { FormEvent, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, type Channel, type ChannelVideo } from "../api";
import { PageHeader, StatusBadge } from "../components/PageHeader";

function topicsText(channel: Channel) {
  return (channel.profile?.topics || []).join(", ");
}

export function ChannelsPage() {
  const [channels, setChannels] = useState<Channel[]>([]);
  const [videos, setVideos] = useState<ChannelVideo[]>([]);
  const [notice, setNotice] = useState("");
  const [savingId, setSavingId] = useState<string | null>(null);
  const [monitoringId, setMonitoringId] = useState<string | null>(null);
  const [drafts, setDrafts] = useState<Record<string, { niche: string; topics: string }>>({});

  async function loadChannels() {
    const data = await api.channels();
    setChannels(data.channels);
    setDrafts(
      Object.fromEntries(
        data.channels.map((channel) => [
          channel.id,
          {
            niche: channel.niche || "",
            topics: topicsText(channel),
          },
        ]),
      ),
    );
  }

  async function loadVideos() {
    const overview = await api.analyticsOverview();
    setVideos(overview.videos || []);
  }

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("connected") === "youtube") {
      setNotice("YouTube channel connected. Tokens stay on the server and are never shown here.");
    }
    Promise.all([loadChannels(), loadVideos()]).catch((err: Error) => setNotice(err.message));
  }, []);

  async function connect(platform: "youtube" | "instagram") {
    try {
      const started = await api.startOauth(platform);
      window.location.href = started.authorize_url;
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Connection is not available yet.");
    }
  }

  function isDirty(channel: Channel) {
    const draft = drafts[channel.id];
    if (!draft) return false;
    return draft.niche.trim() !== (channel.niche || "") || draft.topics.trim() !== topicsText(channel);
  }

  async function saveNiche(event: FormEvent, channel: Channel) {
    event.preventDefault();
    const niche = (drafts[channel.id]?.niche || "").trim();
    if (!niche) {
      setNotice("Enter a niche before saving.");
      return;
    }
    const topics = (drafts[channel.id]?.topics || "")
      .split(",")
      .map((topic) => topic.trim())
      .filter(Boolean);
    setSavingId(channel.id);
    try {
      await api.saveChannelProfile(channel.id, { niche, topics });
      await loadChannels();
      setNotice(`Saved niche for ${channel.title}.`);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Could not save the channel niche.");
    } finally {
      setSavingId(null);
    }
  }

  async function monitorChannel(channel: Channel) {
    setMonitoringId(channel.id);
    try {
      const result = await api.monitorChannel(channel.id);
      setVideos(result.videos || []);
      setNotice(`Monitored ${result.captured} official videos from ${channel.title}.`);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Could not monitor this channel's videos.");
    } finally {
      setMonitoringId(null);
    }
  }

  const views = videos.reduce((sum, video) => sum + (video.views || 0), 0);
  const likes = videos.reduce((sum, video) => sum + (video.likes || 0), 0);
  const comments = videos.reduce((sum, video) => sum + (video.comments || 0), 0);

  return (
    <>
      <PageHeader
        title="Connected Channels"
        description="Manage multiple YouTube channels and Instagram Business or Creator accounts. One Google login can expose more than one YouTube channel."
        actions={<StatusBadge label={`${channels.length} connected`} tone={channels.length ? "empty" : "planned"} />}
      />
      <div className="row" style={{ marginBottom: 16 }}>
        <button className="btn" onClick={() => connect("youtube")}>Connect YouTube</button>
        <button className="btn secondary" onClick={() => connect("instagram")}>Connect Instagram</button>
        <Link className="btn secondary" to="/monitoring">Open Channel Monitoring</Link>
      </div>
      {notice ? <p className="muted">{notice}</p> : null}
      {channels.length === 0 ? (
        <div className="empty">
          No channels connected yet. Save the Google OAuth app in Platform Settings, then use Connect YouTube. You can still create, review, and approve videos before a channel is added. Tokens will never be shown in this UI.
        </div>
      ) : (
        <div className="grid cols-2">
          {channels.map((channel) => {
            const dirty = isDirty(channel);
            const saved = Boolean(channel.niche) && !dirty;
            return (
              <section className="card stack" key={channel.id}>
                <h2>{channel.title}</h2>
                <p className="muted">{channel.platform} · {channel.niche || "Niche pending"}</p>
                <StatusBadge label={channel.connection_status} />
                <form className="stack" onSubmit={(event) => saveNiche(event, channel)}>
                  <label>
                    Niche
                    <input
                      value={drafts[channel.id]?.niche || ""}
                      onChange={(event) =>
                        setDrafts((current) => ({
                          ...current,
                          [channel.id]: { niche: event.target.value, topics: current[channel.id]?.topics || "" },
                        }))
                      }
                      placeholder="Educational explainers for this channel"
                    />
                  </label>
                  <label>
                    Topics
                    <input
                      value={drafts[channel.id]?.topics || ""}
                      onChange={(event) =>
                        setDrafts((current) => ({
                          ...current,
                          [channel.id]: { niche: current[channel.id]?.niche || "", topics: event.target.value },
                        }))
                      }
                      placeholder="Education, Tutorials"
                    />
                  </label>
                  <button className="btn" type="submit" disabled={!dirty || savingId === channel.id}>
                    {savingId === channel.id ? "Saving…" : saved ? "Niche saved" : "Save niche"}
                  </button>
                </form>
                <button
                  className="btn secondary"
                  type="button"
                  disabled={channel.connection_status !== "connected" || monitoringId === channel.id}
                  onClick={() => monitorChannel(channel)}
                >
                  {monitoringId === channel.id ? "Monitoring videos…" : "Monitor old videos"}
                </button>
              </section>
            );
          })}
        </div>
      )}
      <section className="card" style={{ marginTop: 16 }}>
        <h2>Channel Monitoring</h2>
        {videos.length === 0 ? (
          <p className="muted">No official video snapshots yet. Click Monitor old videos to load this channel's existing YouTube uploads.</p>
        ) : (
          <>
            <p className="muted">
              {videos.length} monitored videos · {views} views · {likes} likes · {comments} comments
            </p>
            <table className="table" style={{ marginTop: 12 }}>
              <thead>
                <tr>
                  <th>Video</th>
                  <th>Category</th>
                  <th>Published</th>
                  <th>Views</th>
                  <th>Likes</th>
                  <th>Comments</th>
                </tr>
              </thead>
              <tbody>
                {videos.map((video) => (
                  <tr key={video.id}>
                    <td>{video.title}</td>
                    <td>{video.content_format === "short" ? "YouTube Short" : "YouTube video"}</td>
                    <td>{video.published_at ? new Date(video.published_at).toLocaleDateString() : "—"}</td>
                    <td>{video.views ?? "—"}</td>
                    <td>{video.likes ?? "—"}</td>
                    <td>{video.comments ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        )}
      </section>
    </>
  );
}
