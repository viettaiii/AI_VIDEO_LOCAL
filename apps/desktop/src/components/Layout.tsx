import {
  Activity,
  Clapperboard,
  FolderKanban,
  Image,
  LayoutDashboard,
  Library,
  ListChecks,
  Mic,
  PenTool,
  Settings,
  Sparkles,
  Tv,
  Users,
  Video,
  Cpu,
} from "lucide-react";
import type { ComponentType } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useHealth } from "@/lib/api";
import { useToasts } from "@/lib/toast";
import { cn } from "@/lib/utils";

interface Item {
  to: string;
  label: string;
  icon: ComponentType<{ className?: string }>;
  planned?: boolean;
}

const sections: { title?: string; items: Item[] }[] = [
  { items: [{ to: "/", label: "Dashboard", icon: LayoutDashboard }] },
  {
    title: "Workspace",
    items: [
      { to: "/channels", label: "Channels", icon: Tv },
      { to: "/projects", label: "Projects", icon: FolderKanban },
      { to: "/studio", label: "Creative Studio", icon: PenTool },
    ],
  },
  {
    title: "Production",
    items: [
      { to: "/planned/characters", label: "Characters", icon: Users, planned: true },
      { to: "/planned/images", label: "Images", icon: Image, planned: true },
      { to: "/planned/videos", label: "Videos", icon: Video, planned: true },
      { to: "/planned/voice-audio", label: "Voice & Audio", icon: Mic, planned: true },
      { to: "/planned/timeline", label: "Timeline", icon: Clapperboard, planned: true },
    ],
  },
  { title: "Library", items: [{ to: "/planned/assets", label: "Assets", icon: Library, planned: true }] },
  {
    title: "System",
    items: [
      { to: "/planned/ai-providers", label: "AI Providers", icon: Cpu, planned: true },
      { to: "/tasks", label: "Tasks", icon: ListChecks },
      { to: "/settings", label: "Settings", icon: Settings },
    ],
  },
];

export function Layout() {
  const health = useHealth();
  const toasts = useToasts((s) => s.toasts);
  const dismiss = useToasts((s) => s.dismiss);
  const backendUp = health.data?.status === "ok";
  return (
    <div className="flex h-full">
      <nav className="flex w-56 shrink-0 flex-col gap-4 overflow-y-auto border-r border-line bg-panel p-3">
        <div className="flex items-center gap-2 px-2 py-1 font-semibold">
          <Sparkles className="h-4 w-4 text-accent" /> Local AI Content Studio
        </div>
        {sections.map((sec, i) => (
          <div key={i} className="space-y-0.5">
            {sec.title && (
              <div className="px-2 pb-1 text-[11px] font-semibold uppercase tracking-wide text-muted">{sec.title}</div>
            )}
            {sec.items.map((it) => (
              <NavLink
                key={it.to}
                to={it.to}
                end={it.to === "/"}
                className={({ isActive }) =>
                  cn(
                    "flex items-center gap-2 rounded-md px-2 py-1.5 text-sm",
                    isActive ? "bg-panel2 text-fg" : "text-muted hover:bg-panel2 hover:text-fg",
                    it.planned && "opacity-60",
                  )
                }
              >
                <it.icon className="h-4 w-4" />
                <span className="flex-1">{it.label}</span>
                {it.planned && <span className="text-[10px] uppercase text-muted">planned</span>}
              </NavLink>
            ))}
          </div>
        ))}
        <div className="mt-auto flex items-center gap-2 px-2 text-xs text-muted" data-testid="backend-status">
          <Activity className={cn("h-3 w-3", backendUp ? "text-ok" : "text-danger")} />
          {health.isLoading ? "Connecting…" : backendUp ? "Backend connected" : "Backend offline"}
        </div>
      </nav>
      <main className="flex-1 overflow-y-auto p-6">
        {!health.isLoading && !backendUp && (
          <div role="alert" className="mb-4 rounded-md border border-danger/40 bg-danger/10 p-3 text-sm text-danger">
            Cannot reach the backend. Start it with <code>npm run dev:backend</code> (see README).
          </div>
        )}
        {backendUp && !health.data?.media_tools.available && (
          <div role="alert" className="mb-4 rounded-md border border-warn/40 bg-warn/10 p-3 text-sm text-warn">
            FFmpeg/FFprobe not found — importing and rendering are disabled until installed. {health.data?.media_tools.error}
          </div>
        )}
        <Outlet />
      </main>
      <div className="fixed bottom-4 right-4 z-50 flex w-80 flex-col gap-2" aria-live="polite">
        {toasts.map((t) => (
          <button
            key={t.id}
            onClick={() => dismiss(t.id)}
            className={cn(
              "rounded-md border p-3 text-left text-sm shadow-lg",
              t.kind === "success" ? "border-ok/40 bg-panel text-ok" : "border-danger/40 bg-panel text-danger",
            )}
          >
            {t.message}
          </button>
        ))}
      </div>
    </div>
  );
}
