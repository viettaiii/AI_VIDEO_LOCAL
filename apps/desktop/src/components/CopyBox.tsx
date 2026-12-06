import { useRef } from "react";
import { Button, Textarea } from "@/components/ui";
import { toast } from "@/lib/toast";

export function CopyBox({ text, label, rows = 8 }: { text: string; label: string; rows?: number }) {
  const ref = useRef<HTMLTextAreaElement>(null);
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      toast.success("Copied to clipboard");
    } catch {
      ref.current?.focus();
      ref.current?.select();
      toast.error("Could not copy automatically. Text is selected: press Cmd/Ctrl+C.");
    }
  }
  return (
    <div className="space-y-2">
      <Textarea ref={ref} readOnly aria-label={label} value={text} rows={rows} className="font-mono text-xs" />
      <Button size="sm" variant="secondary" onClick={copy}>Copy</Button>
    </div>
  );
}
