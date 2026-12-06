import { Link } from "react-router-dom";
import { Card, EmptyState, ErrorBox, PageHeader, Spinner } from "@/components/ui";
import { useChannels } from "@/lib/api";

/** Creative Studio entry: pick a channel. */
export function StudioHome() {
  const channels = useChannels();
  if (channels.isLoading) return <Spinner />;
  if (channels.error) return <ErrorBox error={channels.error} />;
  return (
    <>
      <PageHeader title="Creative Studio" subtitle="Choose a channel to manage its brand, characters, world and episodes." />
      {channels.data?.length === 0 && <EmptyState title="No channels yet" hint="Create a channel first." />}
      <div className="grid grid-cols-2 gap-3">
        {channels.data?.map((c) => (
          <Link key={c.id} to={`/studio/${c.id}`}>
            <Card className="p-4 hover:bg-panel2">
              <div className="font-semibold">{c.name}</div>
              <div className="text-muted">{c.description || "No description"}</div>
            </Card>
          </Link>
        ))}
      </div>
    </>
  );
}
