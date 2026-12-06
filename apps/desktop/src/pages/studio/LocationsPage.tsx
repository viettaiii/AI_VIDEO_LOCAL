import { useParams } from "react-router-dom";
import { Card, EmptyState, ErrorBox, Spinner } from "@/components/ui";
import { useLocations } from "@/lib/studio-api";

export function LocationsPage() {
  const { channelId = "" } = useParams();
  const q = useLocations(channelId);
  if (q.isLoading) return <Spinner />;
  if (q.error) return <ErrorBox error={q.error} />;
  if (!q.data?.length) return <EmptyState title="No locations yet" />;
  return (
    <div className="grid grid-cols-2 gap-3">
      {q.data.map((l) => (
        <Card key={l.id} className="p-4">
          <div className="font-semibold">{l.name} <span className="text-xs text-muted">{l.code}</span></div>
          <p className="text-sm">{l.description}</p>
          <p className="mt-1 text-xs text-muted">{l.architecture}</p>
          <p className="mt-1 text-xs text-muted">Props: {l.props.join(", ")}</p>
        </Card>
      ))}
    </div>
  );
}
