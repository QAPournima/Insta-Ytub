export type NavItem = {
  to: string;
  label: string;
  group: string;
};

export const NAV_ITEMS: NavItem[] = [
  { to: "/", label: "Overview", group: "Studio" },
  { to: "/channels", label: "Connected Channels", group: "Studio" },
  { to: "/monitoring", label: "Channel Monitoring", group: "Studio" },
  { to: "/shorts", label: "Shorts and Reels Studio", group: "Studio" },
  { to: "/input", label: "Content Input Studio", group: "Studio" },
  { to: "/research", label: "Research and Ideas", group: "Create" },
  { to: "/story", label: "Story and Script Studio", group: "Create" },
  { to: "/production", label: "Video Production", group: "Create" },
  { to: "/editing", label: "Editing Workspace", group: "Create" },
  { to: "/review", label: "Human Review Queue", group: "Publish" },
  { to: "/calendar", label: "Publishing Calendar", group: "Publish" },
  { to: "/publishing", label: "Publishing Monitor", group: "Publish" },
  { to: "/library", label: "Video Library", group: "Publish" },
  { to: "/analytics", label: "Channel Monitoring", group: "Learn" },
  { to: "/intelligence", label: "Content Intelligence", group: "Learn" },
  { to: "/activity", label: "Agent Activity", group: "Learn" },
  { to: "/settings", label: "Platform Settings", group: "Workspace" },
  { to: "/workspace", label: "Workspace Settings", group: "Workspace" },
];
