import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router-dom";
import { z } from "zod";
import { Button, Card, CardHeader, EmptyState, ErrorBox, Field, Input, PageHeader, Select, Spinner } from "@/components/ui";
import { api, useApiMutation, useChannels, useProjects, useSettings } from "@/lib/api";
import { toast } from "@/lib/toast";

const schema = z.object({
  name: z.string().trim().min(1, "Name is required").max(200),
  channel_id: z.string().min(1, "Choose a channel"),
  aspect_ratio: z.enum(["9:16", "16:9", "1:1"]),
});
type FormValues = z.infer<typeof schema>;

export function ProjectsPage() {
  const projects = useProjects();
  const channels = useChannels();
  const settings = useSettings();
  const navigate = useNavigate();
  const [creating, setCreating] = useState(false);
  const del = useApiMutation((id: string) => api.deleteProject(id), [["projects"]]);
  const create = useApiMutation((v: FormValues) => api.createProject({ ...v, fps: Number(settings.data?.default_fps ?? 30) }), [["projects"]]);
  const { register, handleSubmit, formState: { errors } } = useForm<FormValues>({
    resolver: zodResolver(schema),
    values: { name: "", channel_id: "", aspect_ratio: (settings.data?.default_aspect_ratio as FormValues["aspect_ratio"]) ?? "9:16" },
  });

  const channelName = (id: string) => channels.data?.find((c) => c.id === id)?.name ?? "—";
  const onSubmit = handleSubmit((v) =>
    create.mutate(v, {
      onSuccess: (p) => { toast.success("Project created"); navigate(`/projects/${p.id}`); },
      onError: (e) => toast.error(e.message),
    }),
  );

  return (
    <>
      <PageHeader title="Projects" actions={<Button onClick={() => setCreating((c) => !c)}>New project</Button>} />
      {creating && (
        <Card className="mb-4 max-w-xl">
          <CardHeader title="New project" />
          {channels.data?.length === 0 ? (
            <div className="p-4"><EmptyState title="Create a channel first" action={<Link to="/channels"><Button>Go to channels</Button></Link>} /></div>
          ) : (
            <form onSubmit={onSubmit} className="space-y-3 p-4">
              <Field label="Project name" htmlFor="pr-name" error={errors.name?.message}><Input id="pr-name" {...register("name")} /></Field>
              <Field label="Channel" htmlFor="pr-ch" error={errors.channel_id?.message}>
                <Select id="pr-ch" {...register("channel_id")}>
                  <option value="">Select a channel…</option>
                  {channels.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </Select>
              </Field>
              <Field label="Aspect ratio" htmlFor="pr-ar">
                <Select id="pr-ar" {...register("aspect_ratio")}>
                  <option value="9:16">9:16 portrait</option>
                  <option value="16:9">16:9 landscape</option>
                  <option value="1:1">1:1 square</option>
                </Select>
              </Field>
              <Button type="submit" loading={create.isPending}>Create project</Button>
            </form>
          )}
        </Card>
      )}
      {projects.isLoading && <Spinner />}
      {projects.error && <ErrorBox error={projects.error} />}
      {projects.data?.length === 0 && !creating && <EmptyState title="No projects yet" hint="Projects hold scenes, media and render settings." action={<Button onClick={() => setCreating(true)}>Create a project</Button>} />}
      <div className="space-y-2">
        {projects.data?.map((p) => (
          <Card key={p.id} className="flex items-center justify-between p-4">
            <Link to={`/projects/${p.id}`} className="flex-1">
              <div className="font-semibold">{p.name}</div>
              <div className="text-muted">{channelName(p.channel_id)} · {p.aspect_ratio} · {p.width}×{p.height} · {p.fps} fps</div>
            </Link>
            <Button
              size="sm"
              variant="danger"
              onClick={() => {
                if (window.confirm(`Delete project "${p.name}" and all its media? This cannot be undone.`))
                  del.mutate(p.id, { onSuccess: () => toast.success("Project deleted"), onError: (e) => toast.error(e.message) });
              }}
            >
              Delete
            </Button>
          </Card>
        ))}
      </div>
    </>
  );
}
