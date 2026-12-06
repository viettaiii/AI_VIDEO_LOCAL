import { Link, useParams } from "react-router-dom";
import { Badge, Button, Card, CardHeader, ErrorBox, Select, Spinner } from "@/components/ui";
import { CopyBox } from "@/components/CopyBox";
import { toast } from "@/lib/toast";
import { studioApi, useApiMutation, useCharacters, useChecklist, useEpisode, useLocations } from "@/lib/studio-api";
import { EPISODE_STATUSES, statusLabel } from "@/lib/studio-types";
import { Fragment, useState } from "react";

function ScenePrompts({ sceneId }: { sceneId: string }) {
  const [data, setData] = useState<{ image_prompt: string; motion_prompt: string } | null>(null);
  const [shown, setShown] = useState<"image" | "motion" | null>(null);
  const [loading, setLoading] = useState(false);
  async function show(kind: "image" | "motion") {
    setShown(kind);
    if (data) return;
    setLoading(true);
    try { setData(await studioApi.scenePrompts(sceneId)); } catch (er) { toast.error(er instanceof Error ? er.message : "Failed"); setShown(null); } finally { setLoading(false); }
  }
  return (
    <div className="space-y-2 pt-1">
      <div className="flex gap-2">
        <Button size="sm" variant="secondary" loading={loading} onClick={() => show("image")}>Image prompt</Button>
        <Button size="sm" variant="secondary" loading={loading} onClick={() => show("motion")}>Motion prompt</Button>
      </div>
      {data && shown === "image" && <CopyBox text={data.image_prompt} label="Image prompt text" rows={5} />}
      {data && shown === "motion" && <CopyBox text={data.motion_prompt} label="Motion prompt text" rows={5} />}
    </div>
  );
}

const BEATS = [
  ["hook", "Hook"], ["context", "Context"], ["conflict", "Conflict"], ["escalation", "Escalation"],
  ["climax", "Climax"], ["payoff", "Payoff"], ["ending", "Ending"], ["next_tease", "Next tease"],
] as const;

export function EpisodeDetailPage() {
  const { channelId = "", episodeId = "" } = useParams();
  const ep = useEpisode(episodeId);
  const chars = useCharacters(channelId);
  const locs = useLocations(channelId);
  const checklist = useChecklist(episodeId);
  const inv = [["episode", episodeId], ["checklist", episodeId], ["episodes", channelId]];
  const [target, setTarget] = useState("");
  const [voice, setVoice] = useState<string | null>(null);
  const [voiceLoading, setVoiceLoading] = useState(false);
  async function loadVoice() {
    setVoiceLoading(true);
    try { setVoice((await studioApi.voiceScript(episodeId)).text); } catch (er) { toast.error(er instanceof Error ? er.message : "Failed"); } finally { setVoiceLoading(false); }
  }
  const status = useApiMutation((s: string) => studioApi.setStatus(episodeId, s), inv);
  const makeProject = useApiMutation(() => studioApi.createVideoProject(episodeId), inv);
  if (ep.isLoading) return <Spinner />;
  if (ep.error || !ep.data) return <ErrorBox error={ep.error ?? new Error("Episode not found")} />;
  const e = ep.data;
  const charName = (id: string | null) => chars.data?.find((c) => c.id === id)?.display_name ?? "?";
  const locName = (id: string | null) => locs.data?.find((l) => l.id === id)?.name ?? "—";
  const total = e.scenes.reduce((s, x) => s + x.duration_seconds, 0);
  return (
    <div className="space-y-4">
      <Link to={`/studio/${channelId}/episodes`} className="text-sm text-muted hover:text-fg">← Episodes</Link>
      <Card className="space-y-3 p-4">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold">#{e.number} {e.title}</h2>
            <p className="text-muted">{e.logline}</p>
            <p className="mt-1 text-xs text-muted">{e.scenes.length} scenes · {total}s · {e.platform} · {e.format}</p>
          </div>
          <div className="flex items-center gap-2">
            <Button size="sm" variant="secondary" loading={voiceLoading} onClick={loadVoice}>Voice script</Button>
            <Badge>{statusLabel(e.status)}</Badge>
          </div>
        </div>
        {voice !== null && <CopyBox text={voice} label="Voice script text" />}
        <p className="text-sm">{e.premise}</p>
        <div className="flex flex-wrap items-center gap-2">
          <Select aria-label="Change status" value={target} onChange={(ev) => setTarget(ev.target.value)} className="w-48">
            <option value="">Change status…</option>
            {EPISODE_STATUSES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
          </Select>
          <Button size="sm" variant="secondary" disabled={!target} loading={status.isPending}
            onClick={() => status.mutate(target, { onSuccess: () => setTarget(""), onError: (er) => toast.error(er.message) })}>Apply</Button>
          {e.project_id
            ? <Link to={`/projects/${e.project_id}`}><Button size="sm">Open video project</Button></Link>
            : <Button size="sm" loading={makeProject.isPending} disabled={e.scenes.length === 0}
                onClick={() => makeProject.mutate(undefined, { onError: (er) => toast.error(er.message) })}>Create video project</Button>}
        </div>
        <p className="text-xs text-muted">Status never advances on its own: you decide when a script is approved.</p>
      </Card>

      <Card>
        <CardHeader title="Story beats" />
        <dl className="grid grid-cols-[8rem_1fr] gap-x-3 gap-y-1 p-4 text-sm">
          {BEATS.map(([k, l]) => (<Fragment key={k}><dt className="text-muted">{l}</dt><dd>{e[k] || "—"}</dd></Fragment>))}
        </dl>
      </Card>

      <Card>
        <CardHeader title={`Scenes / shots (${e.scenes.length})`} />
        <div className="divide-y divide-line">
          {e.scenes.map((s, i) => (
            <div key={s.id} className="space-y-1 p-4 text-sm" data-testid={`ep-scene-${i}`}>
              <div className="font-medium">{i + 1}. {s.title} <span className="text-xs text-muted">{s.duration_seconds}s · {locName(s.location_id)}</span></div>
              <p>{s.action}</p>
              <p className="text-xs text-muted">Image: {s.storyboard}{s.shots[0]?.camera ? ` · Camera: ${s.shots[0].camera}` : ""} · Sound: {s.sound_notes}</p>
              <ul className="mt-1 space-y-0.5">
                {s.dialogue.map((d) => (
                  <li key={d.id}><strong>{charName(d.character_id)}</strong> <span className="text-xs text-muted">({d.emotion})</span>: {d.line}</li>
                ))}
              </ul>
              <ScenePrompts sceneId={s.id} />
            </div>
          ))}
        </div>
      </Card>

      <Card>
        <CardHeader title="Checklist" />
        <ul className="space-y-1 p-4 text-sm">
          {checklist.data?.map((c) => (
            <li key={c.key}>{c.done ? "✅" : "⬜"} {c.label}{c.detail ? <span className="text-xs text-muted"> — {c.detail}</span> : null}</li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
