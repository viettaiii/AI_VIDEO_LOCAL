import { Pause, Play } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button, EmptyState } from "@/components/ui";
import { formatClock } from "@/lib/utils";

/** Plays a rendered MP4 (streamed by the browser via HTTP range requests; nothing is buffered in app memory). */
export function VideoPreview({ src, aspect }: { src: string | null; aspect: string }) {
  const ref = useRef<HTMLVideoElement>(null);
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");
  const [playing, setPlaying] = useState(false);
  const [time, setTime] = useState(0);
  const [duration, setDuration] = useState(0);

  useEffect(() => {
    setState("loading");
    setPlaying(false);
    setTime(0);
    setDuration(0);
  }, [src]);

  if (!src) {
    return <EmptyState title="No rendered video yet" hint="Render the project to preview the MP4 here." />;
  }
  const toggle = () => {
    const v = ref.current;
    if (!v) return;
    if (v.paused) void v.play().catch(() => setState("error"));
    else v.pause();
  };
  return (
    <div className="space-y-2" data-testid="video-preview">
      <div className="relative mx-auto w-full max-w-xs overflow-hidden rounded bg-black" style={{ aspectRatio: aspect }}>
        <video
          key={src}
          ref={ref}
          src={src}
          preload="metadata"
          playsInline
          aria-label="Rendered video"
          className="h-full w-full"
          onLoadedMetadata={(e) => { setDuration(e.currentTarget.duration); setState("ready"); }}
          onTimeUpdate={(e) => setTime(e.currentTarget.currentTime)}
          onPlay={() => setPlaying(true)}
          onPause={() => setPlaying(false)}
          onEnded={() => setPlaying(false)}
          onError={() => setState("error")}
        />
        {state === "loading" && <div role="status" className="absolute inset-0 grid place-items-center bg-black/60 text-xs text-muted">Loading video…</div>}
        {state === "error" && <div role="alert" className="absolute inset-0 grid place-items-center bg-black/80 p-3 text-center text-xs text-danger">Cannot play this video. The file may be missing or still being written.</div>}
      </div>
      <div className="flex items-center gap-2">
        <Button type="button" size="icon" variant="secondary" aria-label={playing ? "Pause" : "Play"} disabled={state !== "ready"} onClick={toggle}>
          {playing ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
        </Button>
        <input
          type="range" aria-label="Seek" className="flex-1" min={0} max={duration || 0} step={0.05} value={time} disabled={state !== "ready"}
          onChange={(e) => { if (ref.current) ref.current.currentTime = Number(e.target.value); setTime(Number(e.target.value)); }}
        />
        <span className="w-24 text-right text-xs tabular-nums text-muted" data-testid="clock">{formatClock(time)} / {formatClock(duration)}</span>
      </div>
    </div>
  );
}
