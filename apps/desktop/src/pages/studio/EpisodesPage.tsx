import { Link, useParams } from "react-router-dom";
import { Badge, Card, EmptyState, ErrorBox, Spinner } from "@/components/ui";
import { useEpisodes } from "@/lib/studio-api";
import { statusLabel } from "@/lib/studio-types";

export function EpisodesPage() {
  const { channelId = "" } = useParams();
  const q = useEpisodes(channelId);
  if (q.isLoading) return <Spinner />;
  if (q.error) return <ErrorBox error={q.error} />;
  if (!q.data?.length) return <EmptyState title="No episodes yet" hint="Load the starter data from Creative Studio." />;
  return (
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
}
