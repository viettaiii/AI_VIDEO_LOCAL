import { useNavigate, Link } from "react-router-dom";
import { Button, Card, EmptyState, ErrorBox, PageHeader, Spinner } from "@/components/ui";
import { useChannels } from "@/lib/api";
import { toast } from "@/lib/toast";
import { studioApi, useApiMutation } from "@/lib/studio-api";

/** Creative Studio entry: pick a channel, or load the ỦA, HAY! starter data (safe to repeat). */
export function StudioHome() {
  const channels = useChannels();
  const navigate = useNavigate();
  const seed = useApiMutation(() => studioApi.seedUaHay(), [["channels"]]);
  if (channels.isLoading) return <Spinner />;
  if (channels.error) return <ErrorBox error={channels.error} />;
  return (
    <>
      <PageHeader
        title="Creative Studio"
        subtitle="Characters, world and episodes of your channel."
        actions={
          <Button loading={seed.isPending}
            onClick={() => seed.mutate(undefined, {
              onSuccess: (r) => { toast.success("ỦA, HAY! data is ready (drafts only)"); navigate(`/studio/${r.channel_id}/episodes`); },
              onError: (e) => toast.error(e.message),
            })}>
            Load ỦA, HAY! starter data
          </Button>
        }
      />
      {channels.data?.length === 0 && <EmptyState title="No channels yet" hint="Load the ỦA, HAY! starter data, or create a channel first." />}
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
