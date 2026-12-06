import { NavLink, Outlet, useParams } from "react-router-dom";
import { ErrorBox, Spinner } from "@/components/ui";
import { useChannelFull } from "@/lib/studio-api";
import { cn } from "@/lib/utils";

const tabs = [
  ["", "Overview"], ["brand", "Brand"], ["series", "Series"], ["characters", "Characters"], ["world", "World"], ["episodes", "Episodes"],
] as const;

/** Wraps every channel-studio page: channel title + tab bar. Pages read :channelId from the URL. */
export function StudioShell() {
  const { channelId = "" } = useParams();
  const ch = useChannelFull(channelId);
  if (ch.isLoading) return <Spinner />;
  if (ch.error || !ch.data) return <ErrorBox error={ch.error ?? new Error("Channel not found")} />;
  return (
    <>
      <div className="mb-4">
        <h1 className="text-xl font-semibold">{ch.data.name}</h1>
        {ch.data.tagline && <p className="text-muted">{ch.data.tagline}</p>}
      </div>
      <nav className="mb-6 flex gap-1 border-b border-line" aria-label="Channel sections">
        {tabs.map(([to, label]) => (
          <NavLink key={to} to={to === "" ? `/studio/${channelId}` : `/studio/${channelId}/${to}`} end={to === ""}
            className={({ isActive }) => cn("-mb-px border-b-2 px-3 py-2 text-sm", isActive ? "border-accent text-fg" : "border-transparent text-muted hover:text-fg")}>
            {label}
          </NavLink>
        ))}
      </nav>
      <Outlet />
    </>
  );
}
