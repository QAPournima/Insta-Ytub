import { FormEvent, useEffect, useMemo, useState } from "react";
import { api, latestProject, type ReviewFolder, type VideoFolder } from "../api";
import { DeleteVideoButton } from "../components/DeleteVideoButton";
import { PageHeader, StatusBadge } from "../components/PageHeader";
import { matchesQuery, SearchField } from "../components/SearchField";
import { VideoFolderCard } from "../components/VideoFolderCard";

function PlaceholderPage({
  title,
  description,
  detail,
}: {
  title: string;
  description: string;
  detail: string;
}) {
  return (
    <>
      <PageHeader title={title} description={description} actions={<StatusBadge label="Planned" />} />
      <div className="empty">{detail}</div>
    </>
  );
}

export function ResearchPage() {
  const [summary, setSummary] = useState("");
  const [facts, setFacts] = useState<string[]>([]);
  const [claims, setClaims] = useState<{ id: string; claim_text: string; status: string }[]>([]);
  const [missing, setMissing] = useState<string[]>([]);
  const [notice, setNotice] = useState("No research run yet. This page will show sourced claims, missing context, and channel-relevant angles.");

  useEffect(() => {
    latestProject()
      .then(async (project) => {
        if (!project) return;
        const [report, claimPayload] = await Promise.all([api.understanding(project.id), api.claims(project.id)]);
        if (report.status !== "succeeded") return;
        setSummary(report.summary || "");
        setFacts(report.key_facts || []);
        setMissing(report.missing_context || []);
        setClaims(claimPayload.claims || []);
        setNotice("");
      })
      .catch((err: Error) => setNotice(err.message));
  }, []);

  return (
    <>
      <PageHeader
        title="Research and Ideas"
        description="Claims stay tied to sources. Unsupported statements remain unverified."
        actions={<StatusBadge label={claims.length ? "Sourced from input" : "No research run"} tone={claims.length ? "empty" : "planned"} />}
      />
      {notice ? <div className="empty">{notice}</div> : null}
      {summary ? (
        <div className="grid cols-2">
          <section className="card stack">
            <h2>Understanding</h2>
            <p>{summary}</p>
            {facts.map((fact) => (
              <p className="muted" key={fact}>{fact}</p>
            ))}
          </section>
          <section className="card stack">
            <h2>Claims</h2>
            {claims.map((claim) => (
              <p key={claim.id}><StatusBadge label={claim.status} /> {claim.claim_text}</p>
            ))}
            {missing.length ? <p className="muted">Missing context: {missing.join(" ")}</p> : <p className="muted">No missing context was recorded for this source.</p>}
          </section>
        </div>
      ) : null}
    </>
  );
}

export function StoryPage() {
  const [brief, setBrief] = useState<{ subject?: string; audience?: string; angle?: string; format?: string; takeaway?: string } | null>(null);
  const [script, setScript] = useState("");
  const [notice, setNotice] = useState("No story brief yet. Storytelling will use the destination channel profile rather than one global voice.");

  useEffect(() => {
    latestProject()
      .then(async (project) => {
        if (!project) return;
        const [story, scriptPayload] = await Promise.all([api.storyBrief(project.id), api.script(project.id)]);
        if (story.status !== "succeeded") return;
        setBrief(story);
        setScript(scriptPayload.body || "");
        setNotice("");
      })
      .catch((err: Error) => setNotice(err.message));
  }, []);

  return (
    <>
      <PageHeader
        title="Story and Script Studio"
        description="Each selected channel can receive a different hook, tone, duration, and structure."
        actions={<StatusBadge label={brief ? "Story draft" : "No story brief"} tone={brief ? "empty" : "planned"} />}
      />
      {notice ? <div className="empty">{notice}</div> : null}
      {brief ? (
        <div className="grid cols-2">
          <section className="card stack">
            <h2>{brief.subject}</h2>
            <p className="muted">Audience: {brief.audience}</p>
            <p>Angle: {brief.angle}</p>
            <p>Format: {brief.format}</p>
            <p>Takeaway: {brief.takeaway}</p>
          </section>
          <section className="card stack">
            <h2>Script</h2>
            <p>{script}</p>
          </section>
        </div>
      ) : null}
    </>
  );
}

export function ProductionPage() {
  const [folders, setFolders] = useState<VideoFolder[]>([]);
  const [query, setQuery] = useState("");
  const [notice, setNotice] = useState("No renders yet. Production status will appear here after a source is processed.");

  async function loadRenders() {
    const payload = await api.library();
    setFolders(payload.folders || []);
    setNotice(payload.folders?.length ? "" : "No renders yet. Production status will appear here after a source is processed.");
  }

  useEffect(() => {
    loadRenders().catch((err: Error) => setNotice(err.message));
  }, []);

  const visibleFolders = useMemo(
    () => folders
      .map((folder) => ({
        ...folder,
        videos: folder.videos.filter((video) => matchesQuery(query, folder.title, video.part_label, video.title, video.status)),
      }))
      .filter((folder) => matchesQuery(query, folder.title) || folder.videos.length > 0),
    [folders, query],
  );
  const renderCount = folders.reduce((sum, folder) => sum + folder.video_count, 0);

  return (
    <>
      <PageHeader
        title="Video Production"
        description="Each create request stays in its own folder so Shorts from one YouTube video are easy to find."
        actions={<StatusBadge label={renderCount ? `${folders.length} folders · ${renderCount} renders` : "No renders"} tone="empty" />}
      />
      <SearchField value={query} onChange={setQuery} placeholder="Search by video or folder name" />
      {notice ? <div className="empty">{notice}</div> : null}
      {visibleFolders.map((folder) => (
        <VideoFolderCard key={folder.project_id} title={folder.title} count={folder.videos.length}>
          {folder.videos.map((video) => (
            <article className="card stack video-card" key={video.id}>
              <video className="preview" src={video.preview_url} poster={video.poster_url} controls preload="metadata" />
              <div className="video-meta">
                <h2>{video.part_label || video.title}</h2>
                <p className="muted">{video.aspect_ratio} · {video.duration_seconds ?? "?"}s · {video.status}</p>
              </div>
              <DeleteVideoButton renderId={video.id} onMoved={() => loadRenders().catch((err: Error) => setNotice(err.message))} />
            </article>
          ))}
        </VideoFolderCard>
      ))}
    </>
  );
}

export function EditingPage() {
  return (
    <PlaceholderPage
      title="Editing Workspace"
      description="Editing starts only after the source is understood. Cuts follow story meaning, not clip length."
      detail="No edit decisions yet. Timeline, reframes, and captions will appear here."
    />
  );
}

export function ReviewPage() {
  const [folders, setFolders] = useState<ReviewFolder[]>([]);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const [script, setScript] = useState("");
  const [qaPassed, setQaPassed] = useState<boolean | null>(null);
  const [notice, setNotice] = useState("");

  async function openReview(renderId: string | null) {
    setSelected(renderId);
    if (!renderId) {
      setScript("");
      setQaPassed(null);
      return;
    }
    const pack = await api.reviewPackage(renderId);
    setScript(pack.script?.body || "");
    setQaPassed(pack.qa_report?.passed ?? null);
  }

  async function loadQueue() {
    const queue = await api.reviewQueue();
    setFolders(queue.folders || []);
    const first = queue.items[0]?.render_id ?? null;
    await openReview(first);
  }

  useEffect(() => {
    loadQueue().catch((err: Error) => setNotice(err.message));
  }, []);

  async function decide(action: string) {
    if (!selected) return;
    try {
      await api.reviewDecision(selected, action);
      setNotice(action === "approve" ? "Approved. Publish from the Publishing Monitor after a YouTube channel is connected." : `Recorded ${action}.`);
      await loadQueue();
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Review action failed.");
    }
  }

  const visibleFolders = useMemo(
    () => folders
      .map((folder) => ({
        ...folder,
        items: folder.items.filter((item) => matchesQuery(query, folder.title, item.part_label, item.title)),
      }))
      .filter((folder) => matchesQuery(query, folder.title) || folder.items.length > 0),
    [folders, query],
  );
  const itemCount = folders.reduce((sum, folder) => sum + folder.video_count, 0);

  return (
    <>
      <PageHeader
        title="Human Review Queue"
        description="Shorts from one YouTube video stay in the same folder. Approval is required before publishing."
        actions={<StatusBadge label={`${itemCount} awaiting review`} tone="empty" />}
      />
      <SearchField value={query} onChange={setQuery} placeholder="Search review folders by video name" />
      {itemCount === 0 ? (
        <div className="empty">No videos are waiting for review. When a version passes QA, it will appear here with the script, preview, and QA result.</div>
      ) : (
        <>
          {visibleFolders.map((folder) => (
            <VideoFolderCard key={folder.project_id} title={folder.title} count={folder.items.length}>
              {folder.items.map((item) => (
                <article className={`card stack video-card${selected === item.render_id ? " selected" : ""}`} key={item.id}>
                  <video className="preview" src={item.preview_url || `/api/v1/renders/${item.render_id}/file`} poster={`/api/v1/renders/${item.render_id}/poster`} controls preload="metadata" />
                  <div className="video-meta">
                    <h2>{item.part_label || item.title}</h2>
                    <p className="muted">{item.status}</p>
                  </div>
                  <button className="btn secondary compact" type="button" onClick={() => openReview(item.render_id).catch((err: Error) => setNotice(err.message))}>
                    Review this part
                  </button>
                </article>
              ))}
            </VideoFolderCard>
          ))}
          <div className="grid cols-2">
            <section className="card stack">
              <h2>Preview</h2>
              {selected ? <video className="preview" src={`/api/v1/renders/${selected}/file`} controls /> : null}
              <p className="muted">QA {qaPassed ? "passed" : "not passed"}</p>
            </section>
            <section className="card stack">
              <h2>Script</h2>
              <p>{script}</p>
              <div className="row">
                <button className="btn" type="button" onClick={() => decide("approve")}>Approve selected</button>
                <button className="btn secondary" type="button" onClick={() => decide("reject")}>Reject</button>
                <button className="btn secondary" type="button" onClick={() => decide("request_changes")}>Request changes</button>
                {selected ? <DeleteVideoButton renderId={selected} onMoved={() => loadQueue().catch((err: Error) => setNotice(err.message))} /> : null}
              </div>
            </section>
          </div>
        </>
      )}
      {notice ? <p className="muted">{notice}</p> : null}
    </>
  );
}

export function CalendarPage() {
  return (
    <PlaceholderPage
      title="Publishing Calendar"
      description="Suggested publishing times are generated per channel and can be edited before approval."
      detail="No scheduled posts. Calendar items will appear only after a destination-specific package is approved."
    />
  );
}

export function PublishingPage() {
  const [jobs, setJobs] = useState<{ id: string; platform: string; status: string; platform_url: string | null }[]>([]);
  const [notice, setNotice] = useState("");

  async function loadJobs() {
    const payload = await api.publishJobs();
    setJobs(payload.jobs);
  }

  useEffect(() => {
    loadJobs().catch(() => setJobs([]));
  }, []);

  async function publishLatest() {
    try {
      const project = await latestProject();
      if (!project) {
        setNotice("Create and approve a video before publishing.");
        return;
      }
      const renders = await api.renders(project.id);
      const render = renders.renders[0];
      if (!render) {
        setNotice("No render is ready to publish.");
        return;
      }
      const published = await api.publish(render.id);
      const youtube = published.jobs.find((job) => job.platform === "youtube");
      setNotice(`YouTube job status: ${youtube?.status || "unknown"}${youtube?.platform_url ? ` · ${youtube.platform_url}` : ""}`);
      await loadJobs();
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Publish failed.");
    }
  }

  return (
    <>
      <PageHeader
        title="Publishing Monitor"
        description="Each channel has its own publishing job, status, retries, and confirmed URL."
        actions={<StatusBadge label={jobs.length ? `${jobs.length} jobs` : "No jobs"} tone="empty" />}
      />
      <div className="row" style={{ marginBottom: 16 }}>
        <button className="btn" type="button" onClick={publishLatest}>Publish approved render</button>
      </div>
      {notice ? <p className="muted">{notice}</p> : null}
      <table className="table">
        <thead>
          <tr>
            <th>Platform</th>
            <th>Status</th>
            <th>Published URL</th>
          </tr>
        </thead>
        <tbody>
          {jobs.length === 0 ? (
            <tr>
              <td colSpan={3} className="muted">No publishing jobs. A job is marked published only after that channel's platform confirms success.</td>
            </tr>
          ) : jobs.map((job) => (
            <tr key={job.id}>
              <td>{job.platform}</td>
              <td>{job.status}</td>
              <td>{job.platform_url || "Not published"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

export function LibraryPage() {
  const [folders, setFolders] = useState<VideoFolder[]>([]);
  const [query, setQuery] = useState("");
  const [notice, setNotice] = useState("The library is empty. Generated versions will list their destination channels here.");

  async function loadLibrary() {
    const payload = await api.library();
    setFolders(payload.folders || []);
    setNotice(payload.folders?.length ? "" : "The library is empty. Generated versions will list their destination channels here.");
  }

  useEffect(() => {
    loadLibrary().catch((err: Error) => setNotice(err.message));
  }, []);

  const visibleFolders = useMemo(
    () => folders
      .map((folder) => ({
        ...folder,
        videos: folder.videos.filter((video) => matchesQuery(query, folder.title, video.part_label, video.title, video.status)),
      }))
      .filter((folder) => matchesQuery(query, folder.title) || folder.videos.length > 0),
    [folders, query],
  );
  const videoCount = folders.reduce((sum, folder) => sum + folder.video_count, 0);

  return (
    <>
      <PageHeader
        title="Video Library"
        description="Each create request is stored as one folder. Search by the original video name to find it quickly."
        actions={<StatusBadge label={videoCount ? `${folders.length} folders · ${videoCount} videos` : "Empty"} tone="empty" />}
      />
      <SearchField value={query} onChange={setQuery} placeholder="Search library by video or folder name" />
      {notice ? <div className="empty">{notice}</div> : null}
      {visibleFolders.map((folder) => (
        <VideoFolderCard key={folder.project_id} title={folder.title} count={folder.videos.length}>
          {folder.videos.map((render) => (
            <article className="card stack video-card" key={render.id}>
              <video className="preview" src={render.preview_url} poster={render.poster_url} controls preload="metadata" />
              <div className="video-meta">
                <h2>{render.part_label || render.title}</h2>
                <p className="muted">{render.status} · version {render.version}</p>
              </div>
              <DeleteVideoButton renderId={render.id} onMoved={() => loadLibrary().catch((err: Error) => setNotice(err.message))} />
            </article>
          ))}
        </VideoFolderCard>
      ))}
    </>
  );
}

export function AnalyticsPage() {
  const [notice, setNotice] = useState("Loading official channel snapshots…");
  const [videos, setVideos] = useState<
    { id: string; title: string | null; views: number | null; likes: number | null; comments: number | null; published_at: string | null; url: string | null }[]
  >([]);
  const [totals, setTotals] = useState<{ views: number | null; likes: number | null; comments: number | null; published_videos: number }>({
    views: null,
    likes: null,
    comments: null,
    published_videos: 0,
  });
  const [status, setStatus] = useState("Not connected");

  async function load() {
    const overview = await api.analyticsOverview();
    setTotals({
      views: overview.totals.views,
      likes: overview.totals.likes,
      comments: overview.totals.comments,
      published_videos: overview.totals.published_videos,
    });
    setVideos(overview.videos || []);
    setStatus(overview.videos?.length ? `${overview.videos.length} monitored videos` : "No official snapshot");
    setNotice(overview.videos?.length ? "" : "Connect a channel and monitor its old videos to load official YouTube statistics. Sample numbers are not shown.");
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

  return (
    <>
      <PageHeader
        title="Channel Monitoring"
        description="Official YouTube statistics for existing channel videos, including uploads published before this studio."
        actions={<StatusBadge label={status} tone={videos.length ? "empty" : "planned"} />}
      />
      <div className="row" style={{ marginBottom: 16 }}>
        <button className="btn" onClick={refresh}>Refresh official snapshots</button>
      </div>
      <div className="grid cols-3">
        {[
          ["Views", totals.views],
          ["Likes", totals.likes],
          ["Comments", totals.comments],
        ].map(([label, value]) => (
          <section className="card" key={label}>
            <p className="muted">{label}</p>
            <div className="stat">{value ?? "—"}</div>
            <StatusBadge label={value == null ? "No official snapshot" : "Official YouTube snapshot"} />
          </section>
        ))}
      </div>
      {notice ? <div className="empty" style={{ marginTop: 16 }}>{notice}</div> : null}
      {videos.length ? (
        <section className="card" style={{ marginTop: 16 }}>
          <h2>Channel videos</h2>
          <p className="muted">These are existing uploads from the connected channel, including videos published before this studio.</p>
          <div className="stack" style={{ marginTop: 12 }}>
            {videos.map((video) => (
              <div className="row" key={video.id} style={{ justifyContent: "space-between" }}>
                <div>
                  <strong>{video.title}</strong>
                  <p className="muted">{video.published_at ? new Date(video.published_at).toLocaleDateString() : "Publish date unavailable"}</p>
                </div>
                <p className="muted">
                  {video.views ?? "—"} views · {video.likes ?? "—"} likes · {video.comments ?? "—"} comments
                </p>
              </div>
            ))}
          </div>
        </section>
      ) : null}
    </>
  );
}

export function IntelligencePage() {
  const [notice, setNotice] = useState("Loading channel intelligence…");
  const [profiles, setProfiles] = useState<
    {
      id: string;
      title: string;
      niche: string | null;
      topics: string[];
      performance: {
        video_count?: number;
        views?: number;
        top_videos?: { title: string; views: number | null }[];
        causation_notes?: string;
        unavailable_reason?: string;
      };
    }[]
  >([]);

  useEffect(() => {
    api
      .intelligence()
      .then((payload) => {
        setProfiles(payload.channel_profiles || []);
        setNotice(payload.channel_profiles?.length ? "" : "Connect a channel to start a separate intelligence profile.");
      })
      .catch((err: Error) => setNotice(err.message));
  }, []);

  return (
    <>
      <PageHeader
        title="Content Intelligence"
        description="Each channel keeps its own memory of creative decisions, performance, and lessons."
        actions={<StatusBadge label={profiles.length ? `${profiles.length} channel profiles` : "No channel profiles"} tone="empty" />}
      />
      {notice ? <div className="empty">{notice}</div> : null}
      <div className="grid cols-2">
        {profiles.map((profile) => (
          <section className="card stack" key={profile.id}>
            <h2>{profile.title}</h2>
            <p className="muted">{profile.niche || "Niche pending"}</p>
            <p className="muted">{(profile.topics || []).join(", ") || "Topics pending"}</p>
            <p className="muted">
              {profile.performance?.video_count ?? 0} official videos · {profile.performance?.views ?? "—"} monitored views
            </p>
            {(profile.performance?.top_videos || []).map((video) => (
              <p className="muted" key={video.title}>
                {video.title}: {video.views ?? "—"} views
              </p>
            ))}
            {profile.performance?.causation_notes ? <p className="muted">{profile.performance.causation_notes}</p> : null}
            {profile.performance?.unavailable_reason ? <p className="muted">{profile.performance.unavailable_reason}</p> : null}
          </section>
        ))}
        <section className="card">
          <h2>Learning rule</h2>
          <p className="muted">A lesson from one channel cannot rewrite another channel's strategy. Views alone are not treated as success.</p>
        </section>
      </div>
    </>
  );
}

export function ActivityPage() {
  const [state, setState] = useState("");
  const [steps, setSteps] = useState<{ agent_name: string; status: string; error_message: string | null }[]>([]);
  const [notice, setNotice] = useState("No workflow events yet. Agent status will appear here after a source is processed.");

  useEffect(() => {
    latestProject()
      .then(async (project) => {
        if (!project) return;
        const payload = await api.projectRuns(project.id);
        const run = payload.runs[0];
        if (!run) return;
        setState(run.state);
        setSteps(run.steps);
        setNotice("");
      })
      .catch((err: Error) => setNotice(err.message));
  }, []);

  return (
    <>
      <PageHeader
        title="Agent Activity"
        description="The shared production engine records each step. Channel-specific work stays tagged to its destination."
        actions={<StatusBadge label={state || "No workflow"} tone="empty" />}
      />
      {notice ? <div className="empty">{notice}</div> : null}
      {steps.map((step) => (
        <section className="card" key={step.agent_name} style={{ marginBottom: 12 }}>
          <h2>{step.agent_name}</h2>
          <p className="muted">{step.status}{step.error_message ? ` · ${step.error_message}` : ""}</p>
        </section>
      ))}
    </>
  );
}

export function SettingsPage() {
  const [settings, setSettings] = useState<Awaited<ReturnType<typeof api.settings>> | null>(null);
  const [llmProvider, setLlmProvider] = useState("openai");
  const [llmBaseUrl, setLlmBaseUrl] = useState("https://api.openai.com/v1");
  const [llmModel, setLlmModel] = useState("gpt-4o-mini");
  const [llmApiKey, setLlmApiKey] = useState("");
  const [youtubeClientId, setYoutubeClientId] = useState("");
  const [youtubeClientSecret, setYoutubeClientSecret] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    api.settings()
      .then((payload) => {
        setSettings(payload);
        setLlmProvider(payload.llm_provider);
        setLlmBaseUrl(payload.llm_base_url);
        setLlmModel(payload.llm_model);
        setYoutubeClientId(payload.youtube_client_id || "");
      })
      .catch((err: Error) => setNotice(err.message));
  }, []);

  async function saveLlm(event: FormEvent) {
    event.preventDefault();
    try {
      const payload: Record<string, string> = {
        llm_provider: llmProvider,
        llm_base_url: llmBaseUrl,
        llm_model: llmModel,
      };
      if (llmApiKey) payload.llm_api_key = llmApiKey;
      const saved = await api.saveSettings(payload);
      setSettings(saved);
      setLlmApiKey("");
      setNotice("LLM gateway saved. The API key is stored encrypted and is never shown again.");
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Could not save the LLM gateway.");
    }
  }

  async function saveYoutube(event: FormEvent) {
    event.preventDefault();
    try {
      const payload: Record<string, string> = {
        youtube_client_id: youtubeClientId,
        youtube_redirect_uri: settings?.youtube_redirect_uri || "http://127.0.0.1:5173/api/v1/channels/oauth/youtube/callback",
      };
      if (youtubeClientSecret) payload.youtube_client_secret = youtubeClientSecret;
      const saved = await api.saveSettings(payload);
      setSettings(saved);
      setYoutubeClientSecret("");
      setNotice("YouTube OAuth app saved. Connect a channel from Connected Channels.");
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Could not save YouTube OAuth settings.");
    }
  }

  return (
    <>
      <PageHeader
        title="Platform Settings"
        description="Configure the LLM gateway and Google OAuth app here. Secrets are write-only and never displayed."
      />
      {notice ? <p className="muted">{notice}</p> : null}
      <div className="grid cols-2">
        <section className="card stack">
          <h2>LLM gateway</h2>
          <StatusBadge label={settings?.llm_api_key_configured ? "Configured" : "Not configured"} tone={settings?.llm_api_key_configured ? "empty" : "planned"} />
          <p className="muted">Understanding, storytelling, and script agents call this OpenAI-compatible gateway. Production and QA stay local.</p>
          <form className="stack" onSubmit={saveLlm}>
            <input value={llmProvider} onChange={(event) => setLlmProvider(event.target.value)} placeholder="Provider" />
            <input value={llmBaseUrl} onChange={(event) => setLlmBaseUrl(event.target.value)} placeholder="Base URL" />
            <input value={llmModel} onChange={(event) => setLlmModel(event.target.value)} placeholder="Model" />
            <input type="password" value={llmApiKey} onChange={(event) => setLlmApiKey(event.target.value)} placeholder={settings?.llm_api_key_configured ? "API key saved. Enter a new key to replace it." : "API key"} />
            <button className="btn" type="submit">Save LLM gateway</button>
          </form>
        </section>
        <section className="card stack">
          <h2>YouTube OAuth app</h2>
          <StatusBadge label={settings?.youtube_configured ? "App configured" : "Not configured"} tone={settings?.youtube_configured ? "empty" : "planned"} />
          <p className="muted">Create a Google Cloud OAuth web client, enable YouTube Data API v3, and add this redirect URI:</p>
          <p>{settings?.youtube_redirect_uri || "http://127.0.0.1:5173/api/v1/channels/oauth/youtube/callback"}</p>
          <form className="stack" onSubmit={saveYoutube}>
            <input value={youtubeClientId} onChange={(event) => setYoutubeClientId(event.target.value)} placeholder="Google client ID" />
            <input type="password" value={youtubeClientSecret} onChange={(event) => setYoutubeClientSecret(event.target.value)} placeholder={settings?.youtube_configured ? "Client secret saved. Enter a new secret to replace it." : "Google client secret"} />
            <button className="btn" type="submit">Save YouTube app</button>
          </form>
        </section>
        <section className="card stack">
          <h2>Instagram</h2>
          <StatusBadge label="Not connected" />
          <p className="muted">Eligible Business and Creator accounts can be connected independently after Meta OAuth is added.</p>
        </section>
      </div>
    </>
  );
}

export function WorkspacePage() {
  const [email, setEmail] = useState("");
  const [members, setMembers] = useState("You · Owner");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    api.workspace()
      .then((workspace) => {
        setMembers(workspace.members.map((member) => `${member.display_name} · ${member.role}`).join(", "));
      })
      .catch((err: Error) => setNotice(err.message));
  }, []);

  async function onInvite(event: FormEvent) {
    event.preventDefault();
    try {
      await api.invite(email);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Invite is not available yet.");
    }
  }

  return (
    <>
      <PageHeader
        title="Workspace Settings"
        description="Start as an individual studio. Invite teammates when you want to share this workspace."
      />
      <section className="card stack">
        <h2>Members</h2>
        <p>{members}</p>
        <p className="muted">Invite teammate is wired to the backend and currently returns an honest not-implemented response.</p>
        <form className="row" onSubmit={onInvite}>
          <input value={email} onChange={(event) => setEmail(event.target.value)} placeholder="teammate@email.com" />
          <button className="btn" type="submit">Invite teammate</button>
        </form>
        {notice ? <p className="muted">{notice}</p> : null}
      </section>
    </>
  );
}
