import { Button, Card, CardHeader, ErrorBox, Field, PageHeader, Select, Spinner } from "@/components/ui";
import { api, useApiMutation, useHealth, useSettings, useSystem } from "@/lib/api";
import { toast } from "@/lib/toast";

export function SettingsPage() {
  const system = useSystem();
  const health = useHealth();
  const settings = useSettings();
  const put = useApiMutation((kv: [string, string]) => api.putSetting(kv[0], kv[1]), [["settings"]]);
  if (system.isLoading || settings.isLoading) return <Spinner />;
  if (system.error) return <ErrorBox error={system.error} />;
  const s = system.data!;
  const set = (k: string, v: string) => put.mutate([k, v], { onSuccess: () => toast.success("Setting saved"), onError: (e) => toast.error(e.message) });
  return (
    <>
      <PageHeader title="Settings" />
      <div className="grid max-w-3xl gap-4">
        <Card>
          <CardHeader title="Defaults for new projects" />
          <div className="grid grid-cols-2 gap-3 p-4">
            <Field label="Default aspect ratio" htmlFor="set-ar">
              <Select id="set-ar" value={settings.data?.default_aspect_ratio ?? "9:16"} onChange={(e) => set("default_aspect_ratio", e.target.value)}>
                <option value="9:16">9:16</option><option value="16:9">16:9</option><option value="1:1">1:1</option>
              </Select>
            </Field>
            <Field label="Default FPS" htmlFor="set-fps">
              <Select id="set-fps" value={settings.data?.default_fps ?? "30"} onChange={(e) => set("default_fps", e.target.value)}>
                <option value="24">24</option><option value="30">30</option><option value="60">60</option>
              </Select>
            </Field>
          </div>
        </Card>
        <Card>
          <CardHeader title="System" />
          <dl className="grid grid-cols-[10rem_1fr] gap-2 p-4 text-sm">
            <dt className="text-muted">Backend</dt><dd>{health.data ? `v${health.data.version} (${health.data.status})` : "offline"}</dd>
            <dt className="text-muted">Workspace</dt><dd className="break-all">{s.workspace_root}</dd>
            <dt className="text-muted">Disk free</dt><dd>{s.disk_free_gb} GB of {s.disk_total_gb} GB</dd>
            <dt className="text-muted">FFmpeg</dt><dd>{s.media_tools.available ? s.media_tools.ffmpeg : <span className="text-danger">{s.media_tools.error}</span>}</dd>
            <dt className="text-muted">FFprobe</dt><dd>{s.media_tools.available ? s.media_tools.ffprobe : "—"}</dd>
          </dl>
        </Card>
        <p className="text-xs text-muted">Workspace location is set by the <code>LACS_WORKSPACE_ROOT</code> environment variable on the backend.</p>
        <div><Button variant="ghost" onClick={() => void system.refetch()}>Refresh</Button></div>
      </div>
    </>
  );
}
