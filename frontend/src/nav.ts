import type { LucideIcon } from "lucide-react";
import {
  Activity,
  CalendarDays,
  Clapperboard,
  Film,
  FolderKanban,
  LayoutDashboard,
  Lightbulb,
  MonitorPlay,
  Radio,
  Scissors,
  Send,
  Settings,
  Sparkles,
  Trash2,
  Tv,
  Users,
  Wand2,
} from "lucide-react";

export type NavItem = {
  to: string;
  label: string;
  group: string;
  icon: LucideIcon;
};

export const NAV_ITEMS: NavItem[] = [
  { to: "/", label: "Overview", group: "Studio", icon: LayoutDashboard },
  { to: "/channels", label: "Connected Channels", group: "Studio", icon: Tv },
  { to: "/monitoring", label: "Channel Monitoring", group: "Studio", icon: Radio },
  { to: "/shorts", label: "Shorts and Reels Studio", group: "Studio", icon: Scissors },
  { to: "/input", label: "Content Input Studio", group: "Studio", icon: FolderKanban },
  { to: "/research", label: "Research and Ideas", group: "Create", icon: Lightbulb },
  { to: "/story", label: "Story and Script Studio", group: "Create", icon: Clapperboard },
  { to: "/production", label: "Video Production", group: "Create", icon: Film },
  { to: "/editing", label: "Editing Workspace", group: "Create", icon: Wand2 },
  { to: "/review", label: "Human Review Queue", group: "Publish", icon: MonitorPlay },
  { to: "/calendar", label: "Publishing Calendar", group: "Publish", icon: CalendarDays },
  { to: "/publishing", label: "Publishing Monitor", group: "Publish", icon: Send },
  { to: "/library", label: "Video Library", group: "Publish", icon: Sparkles },
  { to: "/bin", label: "Bin", group: "Publish", icon: Trash2 },
  { to: "/intelligence", label: "Content Intelligence", group: "Learn", icon: Sparkles },
  { to: "/activity", label: "Agent Activity", group: "Learn", icon: Activity },
  { to: "/settings", label: "Platform Settings", group: "Workspace", icon: Settings },
  { to: "/workspace", label: "Workspace Settings", group: "Workspace", icon: Users },
];
