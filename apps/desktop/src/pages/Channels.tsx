import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { Link } from "react-router-dom";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { Button, Card, CardHeader, EmptyState, ErrorBox, Field, Input, PageHeader, Spinner, Textarea } from "@/components/ui";
import { api, useApiMutation, useChannels } from "@/lib/api";
import { toast } from "@/lib/toast";
import type { Channel } from "@/lib/types";

const schema = z.object({
  name: z.string().trim().min(1, "Name is required").max(200),
  description: z.string(),
  audience: z.string(),
  platforms: z.string(),
  content_pillars: z.string(),
  visual_style: z.string(),
  publishing_settings: z.string(),
  notes: z.string(),
});
type FormValues = z.infer<typeof schema>;

const split = (s: string) => s.split(",").map((x) => x.trim()).filter(Boolean);
const empty: FormValues = { name: "", description: "", audience: "", platforms: "", content_pillars: "", visual_style: "", publishing_settings: "", notes: "" };

function toForm(c: Channel): FormValues {
  return { ...c, platforms: c.platforms.join(", "), content_pillars: c.content_pillars.join(", ") };
}

export function ChannelForm({ channel, onDone }: { channel?: Channel; onDone: () => void }) {
  const { register, handleSubmit, formState: { errors } } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: channel ? toForm(channel) : empty,
  });
  const save = useApiMutation(
    (v: FormValues) => {
      const body = { ...v, platforms: split(v.platforms), content_pillars: split(v.content_pillars) };
      return channel ? api.updateChannel(channel.id, body) : api.createChannel(body);
    },
    [["channels"]],
  );
  const onSubmit = handleSubmit((v) =>
    save.mutate(v, {
      onSuccess: () => { toast.success(channel ? "Channel updated" : "Channel created"); onDone(); },
      onError: (e) => toast.error(e.message),
    }),
  );
  return (
    <form onSubmit={onSubmit} className="space-y-3 p-4">
      <Field label="Name" htmlFor="ch-name" error={errors.name?.message}>
        <Input id="ch-name" {...register("name")} />
      </Field>
      <Field label="Description" htmlFor="ch-desc"><Textarea id="ch-desc" {...register("description")} /></Field>
      <Field label="Audience" htmlFor="ch-aud"><Input id="ch-aud" {...register("audience")} /></Field>
      <Field label="Platforms (comma separated)" htmlFor="ch-plat"><Input id="ch-plat" {...register("platforms")} /></Field>
      <Field label="Content pillars (comma separated)" htmlFor="ch-pil"><Input id="ch-pil" {...register("content_pillars")} /></Field>
      <Field label="Visual style" htmlFor="ch-vis"><Textarea id="ch-vis" {...register("visual_style")} /></Field>
      <Field label="Publishing settings" htmlFor="ch-pub"><Textarea id="ch-pub" {...register("publishing_settings")} /></Field>
      <Field label="Channel notes / documentation" htmlFor="ch-notes"><Textarea id="ch-notes" {...register("notes")} /></Field>
      <div className="flex gap-2">
        <Button type="submit" loading={save.isPending}>{channel ? "Save channel" : "Create channel"}</Button>
        <Button type="button" variant="ghost" onClick={onDone}>Cancel</Button>
      </div>
    </form>
  );
}

export function ChannelsPage() {
  const channels = useChannels();
  const [editing, setEditing] = useState<Channel | "new" | null>(null);
  const del = useApiMutation((id: string) => api.deleteChannel(id), [["channels"]]);

  return (
    <>
      <PageHeader title="Channels" subtitle="Channel identity and style are data, not code." actions={<Button onClick={() => setEditing("new")}>New channel</Button>} />
      {channels.isLoading && <Spinner />}
      {channels.error && <ErrorBox error={channels.error} />}
      <div className="grid grid-cols-[1fr_28rem] gap-4">
        <div className="space-y-3">
          {channels.data?.length === 0 && (
            <EmptyState title="No channels yet" hint="A channel groups projects that share an audience and visual style." action={<Button onClick={() => setEditing("new")}>Create your first channel</Button>} />
          )}
          {channels.data?.map((c) => (
            <Card key={c.id} className="p-4">
              <div className="flex items-start justify-between">
                <div>
                  <h3 className="font-semibold">{c.name}</h3>
                  <p className="text-muted">{c.description || "No description"}</p>
                  {c.platforms.length > 0 && <p className="mt-1 text-xs text-muted">Platforms: {c.platforms.join(", ")}</p>}
                </div>
                <div className="flex gap-2">
                  <Link to={`/studio/${c.id}`}><Button size="sm">Open studio</Button></Link>
                  <Button size="sm" variant="secondary" onClick={() => setEditing(c)}>Edit</Button>
                  <Button
                    size="sm"
                    variant="danger"
                    onClick={() => {
                      if (window.confirm(`Delete channel "${c.name}"? This cannot be undone.`))
                        del.mutate(c.id, { onSuccess: () => toast.success("Channel deleted"), onError: (e) => toast.error(e.message) });
                    }}
                  >
                    Delete
                  </Button>
                </div>
              </div>
            </Card>
          ))}
        </div>
        {editing && (
          <Card className="self-start">
            <CardHeader title={editing === "new" ? "New channel" : `Edit ${editing.name}`} />
            <ChannelForm key={editing === "new" ? "new" : editing.id} channel={editing === "new" ? undefined : editing} onDone={() => setEditing(null)} />
          </Card>
        )}
      </div>
    </>
  );
}
