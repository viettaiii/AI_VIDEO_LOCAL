import { Link, useParams } from "react-router-dom";
import { Badge, Button, Card, CardHeader, EmptyState, ErrorBox, PageHeader, ProgressBar, Spinner } from "@/components/ui";
import { useQuery } from "@tanstack/react-query";
import { api, useApiMutation, useTask, useTasks } from "@/lib/api";
import { toast } from "@/lib/toast";
import { isActive } from "@/lib/types";

export function TasksPage() {
  const tasks = useTasks();
  return (
    <>
      <PageHeader title="Tasks" subtitle="Background render tasks" />
      {tasks.isLoading && <Spinner />}
      {tasks.error && <ErrorBox error={tasks.error} />}
      {tasks.data?.length === 0 && <EmptyState title="No tasks yet" hint="Start a render from a project." />}
      <div className="space-y-2">
        {tasks.data?.map((t) => (
          <Link key={t.id} to={`/tasks/${t.id}`}>
            <Card className="mb-2 flex items-center justify-between p-4 hover:bg-panel2">
              <div>
                <div className="font-medium">{t.task_type} · {t.id.slice(0, 8)}</div>
                <div className="text-muted">{new Date(t.created_at).toLocaleString()} · {t.current_step}</div>
              </div>
              <div className="flex items-center gap-3">{isActive(t) && <span>{Math.round(t.progress)}%</span>}<Badge tone={t.status}>{t.status}</Badge></div>
            </Card>
          </Link>
        ))}
      </div>
    </>
  );
}

function QcPanel({ taskId }: { taskId: string }) {
  const qc = useQuery({ queryKey: ["qc", taskId], queryFn: () => api.taskQc(taskId) });
  if (qc.isLoading) return <p className="text-xs text-muted">Checking the file…</p>;
  if (qc.error || !qc.data) return <ErrorBox error={qc.error ?? new Error("QC failed")} />;
  return (
    <div className="mt-2 text-sm" data-testid="qc-panel">
      <p className="font-medium">{qc.data.passed ? "✅ Quality check passed" : "⚠️ Quality check found problems"}</p>
      <ul className="mt-1 space-y-0.5">
        {qc.data.checks.map((c) => <li key={c.key}>{c.ok ? "✅" : "❌"} {c.label} <span className="text-xs text-muted">{c.detail}</span></li>)}
      </ul>
    </div>
  );
}

export function TaskDetailPage() {
  const { taskId = "" } = useParams();
  const q = useTask(taskId);
  const cancel = useApiMutation(() => api.cancelTask(taskId), [["task", taskId], ["tasks"]]);
  const t = q.data;
  if (q.isLoading) return <Spinner />;
  if (q.error || !t) return <ErrorBox error={q.error ?? new Error("Task not found")} />;
  return (
    <>
      <PageHeader
        title={`Render ${t.id.slice(0, 8)}`}
        subtitle={`Status updates every second while active`}
        actions={
          <>
            <Link to={`/projects/${t.project_id}`}><Button variant="secondary">Back to project</Button></Link>
            {isActive(t) && <Button variant="danger" loading={cancel.isPending} onClick={() => cancel.mutate(undefined, { onError: (e) => toast.error(e.message) })}>Cancel render</Button>}
          </>
        }
      />
      <Card className="max-w-2xl">
        <CardHeader title="Progress" action={<Badge tone={t.status}>{t.status}</Badge>} />
        <div className="space-y-3 p-4">
          <ProgressBar value={t.progress} />
          <div className="flex justify-between text-muted"><span>{t.current_step || "—"}</span><span>{Math.round(t.progress)}%</span></div>
          {t.message && <p>{t.message}</p>}
          {t.error && <ErrorBox error={new Error(t.error)} />}
          {t.status === "COMPLETED" && t.output_relative_path && (
            <div className="space-y-2 rounded-md border border-ok/40 bg-ok/10 p-3">
              <p className="text-ok">Export complete</p>
              <p className="break-all text-xs text-muted">Workspace file: {t.output_relative_path}</p>
              <a href={api.downloadUrl(t.id)} download><Button size="sm">Download MP4</Button></a>
              <a href={api.metadataUrl(t.id)} download className="ml-2"><Button size="sm" variant="secondary">Download metadata (JSON)</Button></a>
              <video controls src={api.downloadUrl(t.id)} className="mt-2 max-h-96 rounded" />
              <QcPanel taskId={t.id} />
            </div>
          )}
          <dl className="grid grid-cols-2 gap-1 text-xs text-muted">
            {Object.entries(t.settings_snapshot).map(([k, v]) => (<div key={k} className="contents"><dt>{k}</dt><dd>{String(v)}</dd></div>))}
          </dl>
        </div>
      </Card>
    </>
  );
}
