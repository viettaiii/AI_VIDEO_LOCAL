import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { Badge, Button, Card, CardHeader, EmptyState, ErrorBox, Field, Input, Spinner, Textarea } from "@/components/ui";
import { CopyBox } from "@/components/CopyBox";
import { toast } from "@/lib/toast";
import { studioApi, useEpisodes, useSeriesList, type ImportPreview } from "@/lib/studio-api";
import { statusLabel } from "@/lib/studio-types";

function PromptPackCard({ channelId }: { channelId: string }) {
  const nav = useNavigate();
  const qc = useQueryClient();
  const series = useSeriesList(channelId);
  const [topic, setTopic] = useState("");
  const [seconds, setSeconds] = useState("73");
  const [shots, setShots] = useState("8");
  const [prompt, setPrompt] = useState("");
  const [paste, setPaste] = useState("");
  const [preview, setPreview] = useState<ImportPreview | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<"" | "prompt" | "check" | "import">("");
  const msg = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong");

  async function createPrompt() {
    setBusy("prompt");
    try {
      const r = await studioApi.episodePrompt(channelId, { topic, target_seconds: Number(seconds), shot_count: Number(shots) });
      setPrompt(r.prompt);
    } catch (e) { toast.error(msg(e)); } finally { setBusy(""); }
  }
  async function check() {
    setBusy("check"); setError(""); setPreview(null);
    try { setPreview(await studioApi.importPreview(channelId, paste)); } catch (e) { setError(msg(e)); } finally { setBusy(""); }
  }
  async function doImport() {
    const seriesId = series.data?.[0]?.id;
    if (!seriesId) { setError("Create a series first."); return; }
    setBusy("import"); setError("");
    try {
      const r = await studioApi.importEpisode(channelId, paste, seriesId);
      await qc.invalidateQueries({ queryKey: ["episodes", channelId] });
      nav(`/studio/${channelId}/episodes/${r.episode_id}`);
    } catch (e) { setError(msg(e)); } finally { setBusy(""); }
  }

  return (
    <Card>
      <CardHeader title="New episode from a topic" />
      <div className="space-y-3 p-4">
        <Field label="Topic" htmlFor="pp-topic">
          <Textarea id="pp-topic" value={topic} onChange={(e) => setTopic(e.target.value)} />
        </Field>
        <div className="flex gap-3">
          <Field label="Target seconds" htmlFor="pp-seconds">
            <Input id="pp-seconds" type="number" min={20} max={180} value={seconds} onChange={(e) => setSeconds(e.target.value)} />
          </Field>
          <Field label="Shots" htmlFor="pp-shots">
            <Input id="pp-shots" type="number" min={3} max={15} value={shots} onChange={(e) => setShots(e.target.value)} />
          </Field>
        </div>
        <Button size="sm" loading={busy === "prompt"} disabled={!topic.trim()} onClick={createPrompt}>Create prompt</Button>
        {prompt && (
          <div className="space-y-1">
            <p className="text-xs text-muted">Copy this into Claude, ChatGPT or any AI, then paste its JSON answer below.</p>
            <CopyBox text={prompt} label="Generated prompt" />
          </div>
        )}
        <Field label="Paste the AI's JSON answer" htmlFor="pp-paste">
          <Textarea id="pp-paste" rows={6} value={paste} onChange={(e) => { setPaste(e.target.value); setPreview(null); setError(""); }} />
        </Field>
        <div className="flex gap-2">
          <Button size="sm" variant="secondary" loading={busy === "check"} disabled={!paste.trim()} onClick={check}>Check</Button>
          <Button size="sm" loading={busy === "import"} disabled={!paste.trim()} onClick={doImport}>Import episode</Button>
        </div>
        {error && <p role="alert" className="text-sm text-danger">{error}</p>}
        {preview && (
          <div className="space-y-1 text-sm" data-testid="import-preview">
            <div><strong>{preview.title}</strong> · {preview.scene_count} scenes · {preview.total_seconds}s</div>
            {preview.warnings.length > 0 && (
              <ul className="list-disc pl-5 text-xs text-muted">{preview.warnings.map((w) => <li key={w}>{w}</li>)}</ul>
            )}
          </div>
        )}
      </div>
    </Card>
  );
}

export function EpisodesPage() {
  const { channelId = "" } = useParams();
  const q = useEpisodes(channelId);
  let list;
  if (q.isLoading) list = <Spinner />;
  else if (q.error) list = <ErrorBox error={q.error} />;
  else if (!q.data?.length) list = <EmptyState title="No episodes yet" hint="Load the starter data from Creative Studio." />;
  else list = (
    <div className="space-y-2">
      {q.data.map((e) => (
        <Link key={e.id} to={`/studio/${channelId}/episodes/${e.id}`}>
          <Card className="flex items-center justify-between p-4 hover:bg-panel2">
            <div>
              <div className="font-semibold">#{e.number} {e.title}</div>
              <div className="text-sm text-muted">{e.logline}</div>
              <div className="text-xs text-muted">{e.scene_count} scenes · ~{e.target_duration_seconds}s · {e.platform}</div>
            </div>
            <Badge>{statusLabel(e.status)}</Badge>
          </Card>
        </Link>
      ))}
    </div>
  );
  return (
    <div className="space-y-4">
      <PromptPackCard channelId={channelId} />
      {list}
    </div>
  );
}
