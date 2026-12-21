const API = "";

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API}${path}`, {
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const message = body?.error?.message || `Request failed: ${response.status}`;
    throw new Error(message);
  }
  return body as T;
}

export type CreatedVideo = {
  id: string;
  project_id: string;
  title: string;
  folder_title?: string;
  part_label?: string;
  part_number?: number | null;
  part_count?: number | null;
  source_url?: string | null;
  version: number;
  status: string;
  aspect_ratio: string | null;
  duration_seconds: number | null;
  preview_url: string;
  poster_url?: string;
  deleted_at: string | null;
  purge_after: string | null;
  days_remaining: number | null;
  created_at: string | null;
};

export type VideoFolder = {
  project_id: string;
  title: string;
  source_url?: string | null;
  created_at: string | null;
  video_count: number;
  videos: CreatedVideo[];
};

export type ReviewItem = {
  id: string;
  project_id: string;
  render_id: string;
  status: string;
  title?: string;
  folder_title?: string;
  part_label?: string;
  part_number?: number | null;
  preview_url?: string;
};

export type ReviewFolder = {
  project_id: string;
  title: string;
  created_at: string | null;
  video_count: number;
  items: ReviewItem[];
};

export type ChannelVideo = {
  id: string;
  channel_id: string;
  external_content_id: string | null;
  title: string | null;
  published_at: string | null;
  duration: string | null;
  content_format?: "video" | "short" | null;
  width?: number | null;
  height?: number | null;
  views: number | null;
  likes: number | null;
  comments: number | null;
  captured_at: string | null;
  url: string | null;
  embed_url?: string | null;
  thumbnail_url?: string | null;
};

export type Channel = {
  id: string;
  platform: string;
  title: string;
  niche: string | null;
  connection_status: string;
  permission_status: string;
  profile?: {
    niche: string | null;
    topics: string[];
    tone: string | null;
    keywords: string[];
    capability_status: string;
    performance?: {
      subscriber_count?: number | null;
      channel_views?: number | null;
      video_count?: number;
      monitored_videos?: number;
      views?: number;
      likes?: number;
      comments?: number;
      top_videos?: { title: string; views: number | null; external_content_id?: string }[];
    };
  } | null;
};

export type StudioSettings = {
  llm_provider: string;
  llm_base_url: string;
  llm_model: string;
  llm_api_key_configured: boolean;
  youtube_configured: boolean;
  youtube_client_id: string | null;
  youtube_redirect_uri: string;
  instagram_configured: boolean;
};

export const api = {
  login: (password: string) => request<{ status: string }>("/api/v1/session", { method: "POST", body: JSON.stringify({ password }) }),
  health: () => request<{ status: string; postgres: string; redis: string }>("/health"),
  channels: () => request<{ channels: Channel[] }>("/api/v1/channels"),
  saveChannelProfile: (channelId: string, payload: { niche: string; topics?: string[] }) =>
    request<Channel>(`/api/v1/channels/${channelId}/profile`, { method: "PUT", body: JSON.stringify(payload) }),
  monitorChannel: (channelId: string) =>
    request<{ captured: number; videos: ChannelVideo[] }>(`/api/v1/channels/${channelId}/monitor`, { method: "POST" }),
  analyticsOverview: () =>
    request<{
      status: string;
      totals: { published_videos: number; views: number | null; likes: number | null; comments: number | null };
      videos: ChannelVideo[];
    }>("/api/v1/analytics/overview"),
  refreshAnalytics: () =>
    request<{ captured: number; totals: { views: number | null; likes: number | null; comments: number | null }; videos: ChannelVideo[] }>(
      "/api/v1/analytics/refresh",
      { method: "POST" },
    ),
  intelligence: () =>
    request<{
      channel_profiles: {
        id: string;
        title: string;
        niche: string | null;
        topics: string[];
        keywords: string[];
        performance: {
          video_count?: number;
          views?: number;
          likes?: number;
          comments?: number;
          subscriber_count?: number | null;
          top_videos?: { title: string; views: number | null }[];
          causation_notes?: string;
          unavailable_reason?: string;
        };
      }[];
      videos: ChannelVideo[];
    }>("/api/v1/intelligence/memory"),
  startOauth: (platform: "youtube" | "instagram") =>
    request<{ authorize_url: string; state: string }>(`/api/v1/channels/oauth/${platform}/start`, { method: "POST" }),
  settings: () => request<StudioSettings>("/api/v1/settings"),
  saveSettings: (payload: Record<string, string>) =>
    request<StudioSettings>("/api/v1/settings", { method: "PUT", body: JSON.stringify(payload) }),
  projects: () => request<{ projects: { id: string; title: string }[] }>("/api/v1/projects"),
  createProject: (title: string) =>
    request<{ id: string; title: string }>("/api/v1/projects", { method: "POST", body: JSON.stringify({ title }) }),
  addTextAsset: (projectId: string, text_content: string) =>
    request(`/api/v1/projects/${projectId}/assets`, {
      method: "POST",
      body: JSON.stringify({ input_type: "text", text_content }),
    }),
  addUrlAsset: (projectId: string, source_url: string) =>
    request(`/api/v1/projects/${projectId}/assets`, {
      method: "POST",
      body: JSON.stringify({ input_type: "url", source_url }),
    }),
  addFileAsset: async (projectId: string, file: File) => {
    const body = new FormData();
    body.append("file", file);
    const response = await fetch(`/api/v1/projects/${projectId}/assets`, {
      method: "POST",
      credentials: "include",
      body,
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(payload?.error?.message || `Request failed: ${response.status}`);
    }
    return payload;
  },
  startWorkflow: (projectId: string) =>
    request<{ id: string; state: string; steps: { status: string; capability_status: string; error_message?: string | null }[] }>(
      `/api/v1/projects/${projectId}/workflow-runs`,
      { method: "POST" },
    ),
  workflowRun: (runId: string) =>
    request<{ id: string; state: string; steps: { status: string; capability_status: string; error_message?: string | null }[] }>(
      `/api/v1/workflow-runs/${runId}`,
    ),
  projectRuns: (projectId: string) =>
    request<{ runs: { id: string; state: string; current_step: string | null; steps: { agent_name: string; status: string; error_message: string | null }[] }[] }>(
      `/api/v1/projects/${projectId}/workflow-runs`,
    ),
  understanding: (projectId: string) =>
    request<{
      status: string;
      capability_status: string;
      subject?: string;
      summary?: string;
      key_facts?: string[];
      missing_context?: string[];
      source_map?: { excerpt: string; input_type: string; source_url: string | null }[];
    }>(`/api/v1/projects/${projectId}/understanding`),
  claims: (projectId: string) =>
    request<{
      status: string;
      claims?: { id: string; claim_text: string; status: string; evidence_excerpt: string | null }[];
    }>(`/api/v1/projects/${projectId}/claims`),
  storyBrief: (projectId: string) =>
    request<{
      status: string;
      subject?: string;
      audience?: string;
      angle?: string;
      format?: string;
      takeaway?: string;
    }>(`/api/v1/projects/${projectId}/story-brief`),
  script: (projectId: string) =>
    request<{ status: string; body?: string; captions_draft?: string | null }>(`/api/v1/projects/${projectId}/script`),
  renders: (projectId: string) =>
    request<{
      renders: { id: string; status: string; aspect_ratio: string | null; duration_seconds: number | null }[];
    }>(`/api/v1/projects/${projectId}/renders`),
  reviewPackage: (renderId: string) =>
    request<{
      render: { id: string; status: string; preview_url: string; aspect_ratio: string | null };
      script: { body: string } | null;
      captions: { body: string | null } | null;
      qa_report: { passed: boolean; checks: Record<string, boolean> } | null;
    }>(`/api/v1/renders/${renderId}/review-package`),
  reviewDecision: (renderId: string, action: string, feedback?: string) =>
    request(`/api/v1/renders/${renderId}/review-decisions`, {
      method: "POST",
      body: JSON.stringify({ action, feedback }),
    }),
  publish: (renderId: string, channelIds?: string[]) =>
    request<{ jobs: { platform: string; status: string; platform_url: string | null; error_message?: string | null }[] }>(
      `/api/v1/renders/${renderId}/publish`,
      { method: "POST", body: JSON.stringify(channelIds ? { channel_ids: channelIds } : {}) },
    ),
  workspace: () => request<{ name: string; members: { display_name: string; role: string; email: string }[] }>("/api/v1/workspace"),
  createShorts: async (payload: {
    title: string;
    partCount?: number;
    fullVideoUrl: string;
    channelVideoId?: string;
    platforms: string[];
    file?: File | null;
  }) => {
    const body = new FormData();
    body.append("title", payload.title);
    body.append("full_video_url", payload.fullVideoUrl);
    body.append("platforms", payload.platforms.join(","));
    if (payload.partCount) body.append("part_count", String(payload.partCount));
    if (payload.channelVideoId) body.append("channel_video_id", payload.channelVideoId);
    if (payload.file) body.append("file", payload.file);
    const response = await fetch("/api/v1/shorts", { method: "POST", credentials: "include", body });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(result?.error?.message || `Request failed: ${response.status}`);
    }
    return result as {
      project_id: string;
      title: string;
      part_count: number;
      full_video_url: string;
      platforms: string[];
      clips: {
        render_id: string;
        part_label: string;
        preview_url: string;
        poster_url?: string;
        cta: string;
        duration_seconds: number;
        status: string;
      }[];
    };
  },
  invite: (email: string) =>
    request("/api/v1/workspace/invites", { method: "POST", body: JSON.stringify({ email }) }),
  reviewQueue: () => request<{ items: ReviewItem[]; folders: ReviewFolder[] }>("/api/v1/review-queue"),
  publishJobs: () => request<{ jobs: { id: string; platform: string; status: string; platform_url: string | null }[] }>("/api/v1/publish-jobs"),
  library: () => request<{ renders: CreatedVideo[]; folders: VideoFolder[] }>("/api/v1/library"),
  bin: () => request<{ retention_days: number; renders: CreatedVideo[]; folders: VideoFolder[] }>("/api/v1/bin"),
  moveToBin: (renderId: string) => request<CreatedVideo>(`/api/v1/renders/${renderId}/bin`, { method: "POST" }),
  restoreFromBin: (renderId: string) => request<CreatedVideo>(`/api/v1/renders/${renderId}/restore`, { method: "POST" }),
};

export async function latestProject() {
  const { projects } = await api.projects();
  return projects[0] ?? null;
}
