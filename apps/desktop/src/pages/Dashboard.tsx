import { Link } from "react-router-dom";
import { Badge, Card, CardHeader, EmptyState, ErrorBox, PageHeader, Spinner } from "@/components/ui";
import { Button } from "@/components/ui";
import { useChannels, useProjects, useTasks } from "@/lib/api";
import { isActive } from "@/lib/types";

export function DashboardPage() {
  const channels = useChannels();
  const projects = useProjects();
  const tasks = useTasks();
  if (channels.isLoading || projects.isLoading) return <Spinner />;
  const err = channels.error ?? projects.error ?? tasks.error;
  if (err) return <ErrorBox error={err} />;
  const active = tasks.data?.filter(isActive).length ?? 0;
  const stats = [
    { label: "Channels", value: channels.data?.length ?? 0 },
    { label: "Projects", value: projects.data?.length ?? 0 },
    { label: "Active renders", value: active },
    { label: "Completed renders", value: tasks.data?.filter((t) => t.status === "COMPLETED").length ?? 0 },
  ];
  return (
    <>
      <PageHeader
        title="Dashboard"
        actions={
          <>
            <Link to="/channels"><Button variant="secondary">New channel</Button></Link>
            <Link to="/projects"><Button>New project</Button></Link>
          </>
        }
      />
      <div className="mb-6 grid grid-cols-4 gap-4">
        {stats.map((s) => (
          <Card key={s.label} className="p-4">
            <div className="text-2xl font-semibold">{s.value}</div>
            <div className="text-muted">{s.label}</div>
          </Card>
        ))}
      </div>
      <div className="grid grid-cols-2 gap-4">
        <Card>
          <CardHeader title="Recent projects" />
          <div className="p-2">
            {projects.data?.length ? (
              projects.data.slice(0, 6).map((p) => (
                <Link key={p.id} to={`/projects/${p.id}`} className="flex justify-between rounded px-2 py-2 hover:bg-panel2">
                  <span>{p.name}</span>
                  <span className="text-muted">{p.aspect_ratio} · {p.width}×{p.height}</span>
                </Link>
              ))
            ) : (
              <EmptyState title="No projects yet" hint="Create a channel, then a project." />
            )}
          </div>
        </Card>
        <Card>
          <CardHeader title="Recent renders" />
          <div className="p-2">
            {tasks.data?.length ? (
              tasks.data.slice(0, 6).map((t) => (
                <Link key={t.id} to={`/tasks/${t.id}`} className="flex items-center justify-between rounded px-2 py-2 hover:bg-panel2">
                  <span className="text-muted">{new Date(t.created_at).toLocaleString()}</span>
                  <Badge tone={t.status}>{t.status}</Badge>
                </Link>
              ))
            ) : (
              <EmptyState title="No renders yet" />
            )}
          </div>
        </Card>
      </div>
    </>
  );
}
