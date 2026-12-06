import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowDown, ArrowUp, Plus, Trash2, Upload } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate, useParams } from "react-router-dom";
import { z } from "zod";
import { TracksPanel } from "@/components/Tracks";
import { VideoPreview } from "@/components/VideoPreview";
import { Badge, Button, Card, CardHeader, EmptyState, ErrorBox, Field, Input, Select, Spinner, Textarea } from "@/components/ui";
import { api, useApiMutation, useProject, useTasks } from "@/lib/api";
import { toast } from "@/lib/toast";
import { isActive, type Asset, type ProjectDetail, type Scene } from "@/lib/types";
import { cn, formatDuration } from "@/lib/utils";

const RESOLUTIONS: Record<string, [number, number]> = { "9:16": [1080, 1920], "16:9": [1920, 1080], "1:1": [1080, 1080] };

// ---------------------------------------------------------------- scene card
export const sceneSchema = z.object({
  title: z.string().max(200),
  duration_seconds: z.number({ error: "Duration must be a number" }).min(0.5, "Minimum 0.5 s").max(600, "Maximum 600 s"),
  image_asset_id: z.string(),
  voice_asset_id: z.string(),
  subtitle_text: z.string(),
});
type SceneForm = z.infer<typeof sceneSchema>;

export function SceneCard({
  scene, index, total, project, selected, onSelect,
}: {
  scene: Scene; index: number; total: number; project: ProjectDetail; selected: boolean; onSelect: () => void;
}) {
  const images = project.assets.filter((a) => a.kind === "image" || a.kind === "video");
  const audio = project.assets.filter((a) => a.kind === "audio");
  const { register, handleSubmit, getValues, setValue, formState: { errors, isDirty } } = useForm<SceneForm>({
    resolver: zodResolver(sceneSchema),
    values: {
      title: scene.title,
      duration_seconds: scene.duration_seconds,
      image_asset_id: scene.image_asset_id ?? "",
      voice_asset_id: scene.voice_asset_id ?? "",
      subtitle_text: scene.subtitle_text,
    },
  });
  const inv = [["project", project.id]];
  const save = useApiMutation((v: SceneForm) => api.updateScene(project.id, scene.id, {
    ...v, image_asset_id: v.image_asset_id || null, voice_asset_id: v.voice_asset_id || null,
  }), inv);
  const move = useApiMutation((position: number) => api.updateScene(project.id, scene.id, { position }), inv);
  const remove = useApiMutation(() => api.deleteScene(project.id, scene.id), inv);
  const review = useApiMutation((v: { status: "draft" | "approved" | "rejected"; note?: string }) => api.reviewScene(project.id, scene.id, v), inv);

  const matchVoice = () => {
    const a = audio.find((x) => x.id === getValues("voice_asset_id"));
    if (a?.duration_seconds) setValue("duration_seconds", Math.max(0.5, Math.round(a.duration_seconds * 10) / 10), { shouldDirty: true });
  };

  return (
    <Card className={cn("p-4", selected && "ring-1 ring-accent")} data-testid={`scene-${index}`}>
      <form
        onSubmit={handleSubmit((v) => save.mutate(v, { onSuccess: () => toast.success(`Scene ${index + 1} saved`), onError: (e) => toast.error(e.message) }))}
        className="space-y-3"
      >
        <div className="flex items-center gap-2">
          <button type="button" onClick={onSelect} className="rounded bg-panel2 px-2 py-1 text-xs font-semibold hover:bg-line">Scene {index + 1}</button>
          <Input aria-label={`Scene ${index + 1} title`} placeholder="Scene title" {...register("title")} />
          <Button type="button" size="icon" variant="ghost" aria-label="Move up" disabled={index === 0} onClick={() => move.mutate(index - 1)}><ArrowUp className="h-4 w-4" /></Button>
          <Button type="button" size="icon" variant="ghost" aria-label="Move down" disabled={index === total - 1} onClick={() => move.mutate(index + 1)}><ArrowDown className="h-4 w-4" /></Button>
          <Button
            type="button" size="icon" variant="ghost" aria-label="Delete scene"
            onClick={() => { if (window.confirm(`Delete scene ${index + 1}?`)) remove.mutate(undefined, { onError: (e) => toast.error(e.message) }); }}
          ><Trash2 className="h-4 w-4" /></Button>
        </div>
        <div className="grid grid-cols-3 gap-3">
          <Field label="Duration (seconds)" htmlFor={`dur-${scene.id}`} error={errors.duration_seconds?.message}>
            <Input id={`dur-${scene.id}`} type="number" step="0.1" {...register("duration_seconds", { valueAsNumber: true })} />
          </Field>
          <Field label="Image (V1)" htmlFor={`img-${scene.id}`}>
            <Select id={`img-${scene.id}`} {...register("image_asset_id")}>
              <option value="">Black frame</option>
              {images.map((a) => <option key={a.id} value={a.id}>{a.original_name}</option>)}
            </Select>
          </Field>
          <Field label="Voice (A1)" htmlFor={`voice-${scene.id}`}>
            <div className="flex gap-1">
              <Select id={`voice-${scene.id}`} {...register("voice_asset_id")}>
                <option value="">None</option>
                {audio.map((a) => <option key={a.id} value={a.id}>{a.original_name}</option>)}
              </Select>
              <Button type="button" size="sm" variant="secondary" onClick={matchVoice} title="Set duration to voice length">Match</Button>
            </div>
          </Field>
        </div>
        <Field label="Subtitle text (V3)" htmlFor={`sub-${scene.id}`}>
          <Textarea id={`sub-${scene.id}`} {...register("subtitle_text")} />
          <p className="mt-1 text-xs text-muted">Leave a blank line between dialogue lines: each becomes its own subtitle, timed by text length.</p>
        </Field>
        <div className="flex flex-wrap items-center gap-2">
          <Button type="submit" size="sm" disabled={!isDirty} loading={save.isPending}>Save scene</Button>
          <span className="text-xs text-muted" data-testid={`shot-status-${index}`}>
            Shot take {scene.revision}: <strong>{scene.review_status}</strong>{scene.review_note ? ` — ${scene.review_note}` : ""}
          </span>
          <Button type="button" size="sm" variant="secondary" disabled={!scene.image_asset_id || scene.review_status === "approved"} loading={review.isPending}
            onClick={() => review.mutate({ status: "approved" }, { onError: (e) => toast.error(e.message) })}>Approve shot</Button>
          <Button type="button" size="sm" variant="ghost" disabled={scene.review_status === "rejected"}
            onClick={() => { const note = window.prompt("Why is this shot rejected?"); if (note?.trim()) review.mutate({ status: "rejected", note }, { onError: (e) => toast.error(e.message) }); }}>Reject</Button>
        </div>
      </form>
    </Card>
  );
}

// ---------------------------------------------------------------- preview
function Preview({ project, scene }: { project: ProjectDetail; scene?: Scene }) {
  const img = scene?.image_asset_id ? api.assetUrl(project.id, scene.image_asset_id) : null;
  const isVideo = project.assets.find((a) => a.id === scene?.image_asset_id)?.kind === "video";
  return (
    <div className="space-y-2">
      <div
        className="relative mx-auto w-full max-w-xs overflow-hidden rounded bg-black"
        style={{ aspectRatio: `${project.width} / ${project.height}` }}
        aria-label="Scene preview"
      >
        {img && isVideo && <video src={img} controls muted playsInline className={cn("h-full w-full", project.image_fit === "cover" ? "object-cover" : "object-contain")} />}
        {img && !isVideo && <img src={img} alt="" className={cn("h-full w-full", project.image_fit === "cover" ? "object-cover" : "object-contain")} />}
        {project.subtitles_enabled && scene?.subtitle_text && (
          <div className="absolute inset-x-0 bottom-[8%] px-[6%] text-center text-sm font-bold text-white [text-shadow:0_0_4px_#000]">{scene.subtitle_text}</div>
        )}
      </div>
      <p className="text-center text-xs text-muted">
        Approximate still preview of the selected scene. The exact result is produced by rendering.
      </p>
    </div>
  );
}

// ---------------------------------------------------------------- render settings
export const settingsSchema = z.object({
  aspect_ratio: z.enum(["9:16", "16:9", "1:1"]),
  width: z.number({ error: "Width required" }).int().min(160, "Min 160").max(3840, "Max 3840").refine((n) => n % 2 === 0, "Must be even"),
  height: z.number({ error: "Height required" }).int().min(160, "Min 160").max(3840, "Max 3840").refine((n) => n % 2 === 0, "Must be even"),
  fps: z.number({ error: "FPS required" }).int().min(1, "Min 1").max(60, "Max 60"),
  image_fit: z.enum(["contain", "cover"]),
  transition: z.enum(["none", "fade"]),
  transition_duration: z.number({ error: "Required" }).min(0.1, "Min 0.1").max(5, "Max 5"),
  subtitles_enabled: z.boolean(),
  music_asset_id: z.string(),
  music_volume: z.number({ error: "Required" }).min(0, "Min 0").max(2, "Max 2"),
});
type SettingsForm = z.infer<typeof settingsSchema>;

function RenderSettings({ project }: { project: ProjectDetail }) {
  const { register, handleSubmit, setValue, formState: { errors, isDirty } } = useForm<SettingsForm>({
    resolver: zodResolver(settingsSchema),
    values: {
      aspect_ratio: project.aspect_ratio, width: project.width, height: project.height, fps: project.fps,
      image_fit: project.image_fit, transition: project.transition, transition_duration: project.transition_duration,
      subtitles_enabled: project.subtitles_enabled, music_asset_id: project.music_asset_id ?? "", music_volume: project.music_volume,
    },
  });
  const save = useApiMutation((v: SettingsForm) => api.updateProject(project.id, { ...v, music_asset_id: v.music_asset_id || null }), [["project", project.id], ["projects"]]);
  const music = project.assets.filter((a) => a.kind === "audio");
  const num = (name: keyof SettingsForm) => register(name, { valueAsNumber: true });
  const ar = register("aspect_ratio");
  return (
    <form
      onSubmit={handleSubmit((v) => save.mutate(v, { onSuccess: () => toast.success("Settings saved"), onError: (e) => toast.error(e.message) }))}
      className="grid grid-cols-2 gap-3 p-4"
    >
      <Field label="Aspect ratio" htmlFor="rs-ar">
        <Select id="rs-ar" {...ar} onChange={(e) => { void ar.onChange(e); const [w, h] = RESOLUTIONS[e.target.value]; setValue("width", w, { shouldDirty: true }); setValue("height", h, { shouldDirty: true }); }}>
          <option value="9:16">9:16 portrait</option><option value="16:9">16:9 landscape</option><option value="1:1">1:1 square</option>
        </Select>
      </Field>
      <Field label="FPS" htmlFor="rs-fps" error={errors.fps?.message}><Input id="rs-fps" type="number" {...num("fps")} /></Field>
      <Field label="Width" htmlFor="rs-w" error={errors.width?.message}><Input id="rs-w" type="number" {...num("width")} /></Field>
      <Field label="Height" htmlFor="rs-h" error={errors.height?.message}><Input id="rs-h" type="number" {...num("height")} /></Field>
      <Field label="Image fit" htmlFor="rs-fit">
        <Select id="rs-fit" {...register("image_fit")}><option value="contain">Contain (letterbox)</option><option value="cover">Cover (crop)</option></Select>
      </Field>
      <Field label="Transition" htmlFor="rs-tr">
        <Select id="rs-tr" {...register("transition")}><option value="none">None (cut)</option><option value="fade">Cross-fade</option></Select>
      </Field>
      <Field label="Transition length (s)" htmlFor="rs-td" error={errors.transition_duration?.message}><Input id="rs-td" type="number" step="0.1" {...num("transition_duration")} /></Field>
      <Field label="Subtitles" htmlFor="rs-sub">
        <label className="flex h-9 items-center gap-2"><input id="rs-sub" type="checkbox" {...register("subtitles_enabled")} /> Burn into video</label>
      </Field>
      <Field label="Background music (A2)" htmlFor="rs-music">
        <Select id="rs-music" {...register("music_asset_id")}><option value="">None</option>{music.map((a) => <option key={a.id} value={a.id}>{a.original_name}</option>)}</Select>
      </Field>
      <Field label="Music volume (0–2)" htmlFor="rs-vol" error={errors.music_volume?.message}><Input id="rs-vol" type="number" step="0.05" {...num("music_volume")} /></Field>
      <div className="col-span-2"><Button type="submit" disabled={!isDirty} loading={save.isPending}>Save settings</Button></div>
    </form>
  );
}

function PresetBar({ project }: { project: ProjectDetail }) {
  const apply = useApiMutation((preset: string) => api.applyPreset(project.id, preset), [["project", project.id], ["projects"]]);
  const go = (preset: string) => apply.mutate(preset, { onSuccess: () => toast.success("Preset applied"), onError: (e) => toast.error(e.message) });
  return (
    <div className="flex flex-wrap gap-2 px-4 pt-4">
      <Button size="sm" variant="secondary" onClick={() => go("vertical_short")}>Vertical short preset (1080×1920, 30 fps)</Button>
      <Button size="sm" variant="secondary" onClick={() => go("horizontal")}>Horizontal preset (1920×1080)</Button>
    </div>
  );
}

function PublishInfo({ project }: { project: ProjectDetail }) {
  const { register, handleSubmit, formState: { isDirty } } = useForm<{ title: string; caption: string; tags: string }>({
    values: { title: project.publish_title, caption: project.publish_caption, tags: project.publish_hashtags.join(" ") },
  });
  const save = useApiMutation((v: { title: string; caption: string; tags: string }) => api.updateProject(project.id, {
    publish_title: v.title, publish_caption: v.caption, publish_hashtags: v.tags.split(/[\s,]+/).filter(Boolean),
  }), [["project", project.id]]);
  return (
    <form className="space-y-3 p-4" onSubmit={handleSubmit((v) => save.mutate(v, { onSuccess: () => toast.success("Publish info saved"), onError: (e) => toast.error(e.message) }))}>
      <Field label="Title" htmlFor="pub-title"><Input id="pub-title" {...register("title")} /></Field>
      <Field label="Caption" htmlFor="pub-cap"><Textarea id="pub-cap" {...register("caption")} /></Field>
      <Field label="Hashtags (space separated)" htmlFor="pub-tags"><Input id="pub-tags" placeholder="uahay xomuahay" {...register("tags")} /></Field>
      <p className="text-xs text-muted">Saved into the metadata file next to the MP4. Nothing is posted anywhere; you upload manually.</p>
      <Button type="submit" size="sm" disabled={!isDirty} loading={save.isPending}>Save publish info</Button>
    </form>
  );
}

// ---------------------------------------------------------------- assets
function AssetsPanel({ project }: { project: ProjectDetail }) {
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const qc = useApiMutation((f: File) => api.uploadAsset(project.id, f), [["project", project.id]]);
  const del = useApiMutation((a: Asset) => api.deleteAsset(project.id, a.id), [["project", project.id]]);

  const onFiles = async (files: FileList | null) => {
    if (!files) return;
    setBusy(true);
    for (const f of Array.from(files)) {
      try { await qc.mutateAsync(f); toast.success(`Imported ${f.name}`); }
      catch (e) { toast.error(`${f.name}: ${(e as Error).message}`); }
    }
    setBusy(false);
    if (input.current) input.current.value = "";
  };
  return (
    <>
      <CardHeader
        title={`Assets (${project.assets.length})`}
        action={
          <>
            <input ref={input} type="file" multiple hidden aria-label="Import media files" accept=".png,.jpg,.jpeg,.webp,.bmp,.mp4,.mov,.m4v,.webm,.mkv,.mp3,.wav,.m4a,.aac,.flac,.ogg" onChange={(e) => void onFiles(e.target.files)} />
            <Button size="sm" variant="secondary" loading={busy} onClick={() => input.current?.click()}><Upload className="h-4 w-4" /> Import</Button>
          </>
        }
      />
      <div className="max-h-72 space-y-1 overflow-y-auto p-2">
        {project.assets.length === 0 && <p className="p-3 text-muted">Import images (PNG/JPG/WebP/BMP), video clips (MP4/MOV/WebM/MKV) and audio (MP3/WAV/M4A/AAC/FLAC/OGG).</p>}
        {project.assets.map((a) => (
          <div key={a.id} className="flex items-center gap-2 rounded px-2 py-1 hover:bg-panel2">
            {a.kind === "image" ? <img src={api.assetUrl(project.id, a.id)} alt="" className="h-8 w-8 rounded object-cover" /> : <span className="grid h-8 w-8 place-items-center rounded bg-panel2 text-[10px]">{a.kind === "video" ? "▶" : "♪"}</span>}
            <div className="min-w-0 flex-1">
              <div className="truncate">{a.original_name}</div>
              <div className="text-xs text-muted">
                {a.kind !== "audio" ? `${a.width}×${a.height}${a.kind === "video" ? " · " + formatDuration(a.duration_seconds ?? 0) : ""}` : formatDuration(a.duration_seconds ?? 0)} · {(a.size_bytes / 1024).toFixed(0)} KB
              </div>
            </div>
            {a.missing && <Badge tone="FAILED">missing</Badge>}
            <Button
              size="icon" variant="ghost" aria-label={`Delete ${a.original_name}`}
              onClick={() => { if (window.confirm(`Delete asset "${a.original_name}"? The file will be removed.`)) del.mutate(a, { onSuccess: () => toast.success("Asset deleted"), onError: (e) => toast.error(e.message) }); }}
            ><Trash2 className="h-4 w-4" /></Button>
          </div>
        ))}
      </div>
    </>
  );
}

// ---------------------------------------------------------------- renders
function RendersPanel({ project }: { project: ProjectDetail }) {
  const tasks = useTasks(project.id);
  const navigate = useNavigate();
  const allApproved = project.scenes.length > 0 && project.scenes.every((s) => s.review_status === "approved");
  const start = useApiMutation((requireApproved: boolean) => api.startRender(project.id, requireApproved), [["tasks"]]);
  const active = tasks.data?.some(isActive) ?? false;
  return (
    <>
      <CardHeader
        title="Renders"
        action={
          <div className="flex gap-2">
            <Button
              size="sm" variant="secondary" disabled={active || !allApproved}
              title="Only available when every shot is approved"
              onClick={() => start.mutate(true, { onSuccess: (t) => navigate(`/tasks/${t.id}`), onError: (e) => toast.error(e.message) })}
            >
              Render approved only
            </Button>
            <Button
              size="sm" disabled={active || project.scenes.length === 0}
              loading={start.isPending}
              onClick={() => start.mutate(false, { onSuccess: (t) => navigate(`/tasks/${t.id}`), onError: (e) => toast.error(e.message) })}
            >
              Render MP4
            </Button>
          </div>
        }
      />
      <div className="p-2">
        {project.scenes.length === 0 && <p className="p-3 text-muted">Add a scene to enable rendering.</p>}
        {tasks.data?.map((t) => (
          <Link key={t.id} to={`/tasks/${t.id}`} className="flex items-center justify-between rounded px-2 py-2 hover:bg-panel2">
            <span className="text-muted">{new Date(t.created_at).toLocaleString()}</span>
            <span className="flex items-center gap-2">{isActive(t) && <span>{Math.round(t.progress)}%</span>}<Badge tone={t.status}>{t.status}</Badge></span>
          </Link>
        ))}
      </div>
    </>
  );
}

// ---------------------------------------------------------------- page
export function ProjectEditorPage() {
  const { projectId = "" } = useParams();
  const q = useProject(projectId);
  const [selected, setSelected] = useState<string | null>(null);
  const addScene = useApiMutation(() => api.createScene(projectId, { duration_seconds: 3 }), [["project", projectId]]);
  const project = q.data;
  const tasks = useTasks(projectId);
  useEffect(() => { if (project && !project.scenes.some((s) => s.id === selected)) setSelected(project.scenes[0]?.id ?? null); }, [project, selected]);

  if (q.isLoading) return <Spinner />;
  if (q.error || !project) return <ErrorBox error={q.error ?? new Error("Project not found")} />;
  const total = project.scenes.reduce((a, s) => a + s.duration_seconds, 0);
  const sel = project.scenes.find((s) => s.id === selected);
  const latest = tasks.data?.find((t) => t.status === "COMPLETED");
  return (
    <>
      <div className="mb-6 flex items-start justify-between">
        <div>
          <Link to="/projects" className="text-xs text-muted hover:text-fg">← Projects</Link>
          <h1 className="text-xl font-semibold">{project.name}</h1>
          <p className="text-muted">{project.aspect_ratio} · {project.width}×{project.height} · {project.fps} fps · {project.scenes.length} scenes · ≈{formatDuration(total)} (before transition overlap)</p>
        </div>
      </div>
      <div className="grid grid-cols-[1fr_24rem] gap-4">
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold">Scenes</h2>
            <Button size="sm" loading={addScene.isPending} onClick={() => addScene.mutate(undefined, { onError: (e) => toast.error(e.message) })}><Plus className="h-4 w-4" /> Add scene</Button>
          </div>
          {project.scenes.length === 0 && <EmptyState title="No scenes yet" hint="Add a scene, assign an image and optional voice, and set its duration." />}
          {project.scenes.map((s, i) => (
            <SceneCard key={s.id} scene={s} index={i} total={project.scenes.length} project={project} selected={s.id === selected} onSelect={() => setSelected(s.id)} />
          ))}
        </div>
        <div className="space-y-4">
          <Card>
            <CardHeader title="Video preview" action={latest && <span className="text-xs text-muted">Latest render {new Date(latest.completed_at ?? latest.created_at).toLocaleTimeString()}</span>} />
            <div className="p-4"><VideoPreview src={latest ? api.downloadUrl(latest.id) : null} aspect={`${project.width} / ${project.height}`} /></div>
          </Card>
          <Card><CardHeader title="Scene still (approximate)" /><div className="p-4"><Preview project={project} scene={sel} /></div></Card>
          <Card><AssetsPanel project={project} /></Card>
          <TracksPanel project={project} />
          <Card><CardHeader title="Render settings" /><PresetBar project={project} /><RenderSettings project={project} /></Card>
          <Card><CardHeader title="Publish info" /><PublishInfo project={project} /></Card>
          <Card><RendersPanel project={project} /></Card>
        </div>
      </div>
    </>
  );
}
