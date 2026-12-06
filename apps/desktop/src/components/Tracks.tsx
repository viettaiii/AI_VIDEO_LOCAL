import { zodResolver } from "@hookform/resolvers/zod";
import { Plus, Trash2 } from "lucide-react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { Button, Card, CardHeader, Field, Input, Select } from "@/components/ui";
import { api, useApiMutation } from "@/lib/api";
import { toast } from "@/lib/toast";
import type { Overlay, ProjectDetail, SoundEffect } from "@/lib/types";

const num = (label: string) => z.number({ error: `${label} must be a number` });

export const overlaySchema = z
  .object({
    asset_id: z.string().min(1, "Choose an image"),
    x: num("X").int("X must be an integer"),
    y: num("Y").int("Y must be an integer"),
    width: num("Width").int().min(1, "Min 1").max(7680, "Max 7680"),
    height: num("Height").int().min(1, "Min 1").max(7680, "Max 7680"),
    start_seconds: num("Start").min(0, "Min 0"),
    end_seconds: num("End"),
    opacity: num("Opacity").min(0, "Min 0").max(1, "Max 1"),
  })
  .refine((v) => v.end_seconds > v.start_seconds, { path: ["end_seconds"], message: "End must be after start" });
type OverlayForm = z.infer<typeof overlaySchema>;

export const sfxSchema = z.object({
  asset_id: z.string().min(1, "Choose an audio file"),
  start_seconds: num("Start").min(0, "Min 0"),
  duration_seconds: z.union([z.nan(), num("Duration").positive("Must be > 0")]),
  volume: num("Volume").min(0, "Min 0").max(4, "Max 4"),
});
type SfxForm = z.infer<typeof sfxSchema>;

function OverlayRow({ project, overlay }: { project: ProjectDetail; overlay: Overlay }) {
  const images = project.assets.filter((a) => a.kind === "image");
  const inv = [["project", project.id]];
  const { register, handleSubmit, formState: { errors, isDirty } } = useForm<OverlayForm>({ resolver: zodResolver(overlaySchema), values: overlay });
  const save = useApiMutation((v: OverlayForm) => api.updateOverlay(project.id, overlay.id, v), inv);
  const del = useApiMutation(() => api.deleteOverlay(project.id, overlay.id), inv);
  const n = (k: keyof OverlayForm) => register(k, { valueAsNumber: true });
  const id = overlay.id;
  return (
    <form
      className="grid grid-cols-4 gap-2 border-b border-line p-3"
      aria-label="Overlay"
      onSubmit={handleSubmit((v) => save.mutate(v, { onSuccess: () => toast.success("Overlay saved"), onError: (e) => toast.error(e.message) }))}
    >
      <div className="col-span-3"><Field label="Image" htmlFor={`ov-a-${id}`} error={errors.asset_id?.message}>
        <Select id={`ov-a-${id}`} {...register("asset_id")}>{images.map((a) => <option key={a.id} value={a.id}>{a.original_name}</option>)}</Select>
      </Field></div>
      <div className="flex items-end justify-end"><Button type="button" size="icon" variant="ghost" aria-label="Delete overlay" onClick={() => { if (window.confirm("Delete this overlay?")) del.mutate(undefined, { onError: (e) => toast.error(e.message) }); }}><Trash2 className="h-4 w-4" /></Button></div>
      <Field label="X" htmlFor={`ov-x-${id}`} error={errors.x?.message}><Input id={`ov-x-${id}`} type="number" {...n("x")} /></Field>
      <Field label="Y" htmlFor={`ov-y-${id}`} error={errors.y?.message}><Input id={`ov-y-${id}`} type="number" {...n("y")} /></Field>
      <Field label="Width" htmlFor={`ov-w-${id}`} error={errors.width?.message}><Input id={`ov-w-${id}`} type="number" {...n("width")} /></Field>
      <Field label="Height" htmlFor={`ov-h-${id}`} error={errors.height?.message}><Input id={`ov-h-${id}`} type="number" {...n("height")} /></Field>
      <Field label="Start (s)" htmlFor={`ov-s-${id}`} error={errors.start_seconds?.message}><Input id={`ov-s-${id}`} type="number" step="0.1" {...n("start_seconds")} /></Field>
      <Field label="End (s)" htmlFor={`ov-e-${id}`} error={errors.end_seconds?.message}><Input id={`ov-e-${id}`} type="number" step="0.1" {...n("end_seconds")} /></Field>
      <Field label="Opacity" htmlFor={`ov-o-${id}`} error={errors.opacity?.message}><Input id={`ov-o-${id}`} type="number" step="0.05" {...n("opacity")} /></Field>
      <div className="flex items-end"><Button type="submit" size="sm" disabled={!isDirty} loading={save.isPending}>Save overlay</Button></div>
    </form>
  );
}

function SfxRow({ project, sfx }: { project: ProjectDetail; sfx: SoundEffect }) {
  const audio = project.assets.filter((a) => a.kind === "audio");
  const inv = [["project", project.id]];
  const { register, handleSubmit, formState: { errors, isDirty } } = useForm<SfxForm>({
    resolver: zodResolver(sfxSchema),
    values: { ...sfx, duration_seconds: sfx.duration_seconds ?? NaN },
  });
  const save = useApiMutation((v: SfxForm) => api.updateSfx(project.id, sfx.id, { ...v, duration_seconds: Number.isNaN(v.duration_seconds) ? undefined : v.duration_seconds }), inv);
  const del = useApiMutation(() => api.deleteSfx(project.id, sfx.id), inv);
  const n = (k: keyof SfxForm) => register(k, { valueAsNumber: true });
  const id = sfx.id;
  return (
    <form
      className="grid grid-cols-4 gap-2 border-b border-line p-3"
      aria-label="Sound effect"
      onSubmit={handleSubmit((v) => save.mutate(v, { onSuccess: () => toast.success("Sound effect saved"), onError: (e) => toast.error(e.message) }))}
    >
      <div className="col-span-3"><Field label="Audio" htmlFor={`sf-a-${id}`} error={errors.asset_id?.message}>
        <Select id={`sf-a-${id}`} {...register("asset_id")}>{audio.map((a) => <option key={a.id} value={a.id}>{a.original_name}</option>)}</Select>
      </Field></div>
      <div className="flex items-end justify-end"><Button type="button" size="icon" variant="ghost" aria-label="Delete sound effect" onClick={() => { if (window.confirm("Delete this sound effect?")) del.mutate(undefined, { onError: (e) => toast.error(e.message) }); }}><Trash2 className="h-4 w-4" /></Button></div>
      <Field label="Start (s)" htmlFor={`sf-s-${id}`} error={errors.start_seconds?.message}><Input id={`sf-s-${id}`} type="number" step="0.1" {...n("start_seconds")} /></Field>
      <Field label="Duration (s, blank = whole file)" htmlFor={`sf-d-${id}`} error={errors.duration_seconds?.message}><Input id={`sf-d-${id}`} type="number" step="0.1" {...n("duration_seconds")} /></Field>
      <Field label="Volume (0–4)" htmlFor={`sf-v-${id}`} error={errors.volume?.message}><Input id={`sf-v-${id}`} type="number" step="0.1" {...n("volume")} /></Field>
      <div className="flex items-end"><Button type="submit" size="sm" disabled={!isDirty} loading={save.isPending}>Save effect</Button></div>
    </form>
  );
}

export function TracksPanel({ project }: { project: ProjectDetail }) {
  const images = project.assets.filter((a) => a.kind === "image");
  const audio = project.assets.filter((a) => a.kind === "audio");
  const inv = [["project", project.id]];
  const addOverlay = useApiMutation(() => api.createOverlay(project.id, { asset_id: images[0].id, x: 20, y: 20, width: Math.round(project.width / 4), height: Math.round(project.width / 4), start_seconds: 0, end_seconds: 3 }), inv);
  const addSfx = useApiMutation(() => api.createSfx(project.id, { asset_id: audio[0].id, start_seconds: 0, volume: 1 }), inv);
  return (
    <>
      <Card>
        <CardHeader title={`Overlays — V2 (${project.overlays.length})`} action={
          <Button size="sm" variant="secondary" disabled={images.length === 0} title={images.length === 0 ? "Import an image first" : undefined}
            onClick={() => addOverlay.mutate(undefined, { onError: (e) => toast.error(e.message) })}><Plus className="h-4 w-4" /> Add overlay</Button>
        } />
        {project.overlays.length === 0 && <p className="p-3 text-muted">Images placed over the video at a position and time range. Pixel units use the output resolution.</p>}
        {project.overlays.map((o) => <OverlayRow key={o.id} project={project} overlay={o} />)}
      </Card>
      <Card>
        <CardHeader title={`Sound effects — A3 (${project.sound_effects.length})`} action={
          <Button size="sm" variant="secondary" disabled={audio.length === 0} title={audio.length === 0 ? "Import an audio file first" : undefined}
            onClick={() => addSfx.mutate(undefined, { onError: (e) => toast.error(e.message) })}><Plus className="h-4 w-4" /> Add effect</Button>
        } />
        {project.sound_effects.length === 0 && <p className="p-3 text-muted">Audio clips triggered at a time on the timeline. All audio is mixed and limited to avoid clipping.</p>}
        {project.sound_effects.map((e) => <SfxRow key={e.id} project={project} sfx={e} />)}
      </Card>
    </>
  );
}
