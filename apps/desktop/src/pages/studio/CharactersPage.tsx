import { useRef } from "react";
import { useParams } from "react-router-dom";
import { Badge, Button, Card, EmptyState, ErrorBox, Spinner } from "@/components/ui";
import { toast } from "@/lib/toast";
import { studioApi, useApiMutation, useCharacters } from "@/lib/studio-api";
import type { Character } from "@/lib/studio-types";

function CharacterCard({ c, channelId }: { c: Character; channelId: string }) {
  const input = useRef<HTMLInputElement>(null);
  const inv = [["characters", channelId]];
  const upload = useApiMutation((f: File) => studioApi.uploadReference(c.id, f, "full_body", f.name), inv);
  const setRef = useApiMutation((v: { id: string; status: "approved" | "rejected" | "draft" }) => studioApi.updateReference(v.id, { approval_status: v.status }), inv);
  const approve = useApiMutation(() => studioApi.updateCharacter(c.id, { approval_status: "approved" }), inv);
  const onErr = { onError: (e: Error) => toast.error(e.message) };
  const hasApprovedRef = c.references.some((r) => r.approval_status === "approved");
  return (
    <Card className="space-y-3 p-4" data-testid={`character-${c.code}`}>
      <div className="flex items-center justify-between gap-2">
        <div>
          <div className="font-semibold">{c.display_name} <span className="text-xs text-muted">{c.code} · v{c.version}</span></div>
          <div className="text-xs text-muted">{c.role}</div>
        </div>
        <Badge tone={c.approval_status === "approved" ? "COMPLETED" : "default"}>{c.approval_status}</Badge>
      </div>
      <dl className="grid grid-cols-[6rem_1fr] gap-x-3 gap-y-1 text-sm">
        <dt className="text-muted">Personality</dt><dd>{c.personality}</dd>
        <dt className="text-muted">Appearance</dt><dd>{c.appearance}</dd>
        <dt className="text-muted">Outfit</dt><dd>{c.outfit}</dd>
        <dt className="text-muted">Voice</dt><dd>{c.voice_profile}</dd>
        <dt className="text-muted">Catchphrase</dt><dd>{c.catchphrases.join(" · ") || "—"} <span className="text-xs text-muted">(proposal)</span></dd>
      </dl>
      <details className="text-sm">
        <summary className="cursor-pointer text-muted">Image prompt</summary>
        <p className="mt-1 select-all rounded bg-panel2 p-2 text-xs">{c.prompt_template}</p>
        <p className="mt-1 text-xs text-muted">Negative: {c.negative_prompt}</p>
      </details>
      <div>
        <div className="mb-1 flex items-center gap-2 text-sm font-medium">
          Reference images
          <input ref={input} type="file" hidden accept=".png,.jpg,.jpeg,.webp" aria-label={`Upload reference for ${c.display_name}`}
            onChange={(e) => { const f = e.target.files?.[0]; if (f) upload.mutate(f, onErr); e.target.value = ""; }} />
          <Button size="sm" variant="secondary" loading={upload.isPending} onClick={() => input.current?.click()}>Upload image</Button>
        </div>
        {c.references.length === 0 && <p className="text-xs text-muted">No reference yet. Create it with your image tool, then upload it here.</p>}
        <div className="flex flex-wrap gap-2">
          {c.references.map((r) => (
            <div key={r.id} className="w-24 text-xs">
              <img src={studioApi.referenceUrl(r.id)} alt={r.label || r.original_name} className="h-24 w-24 rounded object-cover" />
              <div className="mt-1 flex items-center justify-between"><span>{r.approval_status}</span></div>
              {r.approval_status !== "approved"
                ? <button className="text-accent underline" onClick={() => setRef.mutate({ id: r.id, status: "approved" }, onErr)}>Approve</button>
                : <button className="text-muted underline" onClick={() => setRef.mutate({ id: r.id, status: "draft" }, onErr)}>Undo</button>}
            </div>
          ))}
        </div>
      </div>
      <Button size="sm" disabled={c.approval_status === "approved" || !hasApprovedRef} loading={approve.isPending}
        title={hasApprovedRef ? "" : "Approve at least one reference image first"}
        onClick={() => approve.mutate(undefined, onErr)}>
        Approve character
      </Button>
    </Card>
  );
}

export function CharactersPage() {
  const { channelId = "" } = useParams();
  const q = useCharacters(channelId);
  if (q.isLoading) return <Spinner />;
  if (q.error) return <ErrorBox error={q.error} />;
  if (!q.data?.length) return <EmptyState title="No characters yet" hint="Load the starter data from Creative Studio." />;
  return <div className="grid grid-cols-2 gap-4">{q.data.map((c) => <CharacterCard key={c.id} c={c} channelId={channelId} />)}</div>;
}
