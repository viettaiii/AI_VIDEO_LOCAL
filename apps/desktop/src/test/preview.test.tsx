import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { VideoPreview } from "@/components/VideoPreview";
import { overlaySchema, sfxSchema } from "@/components/Tracks";
import { formatClock } from "@/lib/utils";
import { mockBackend, project, renderApp } from "./helpers";

afterEach(() => vi.unstubAllGlobals());

describe("VideoPreview", () => {
  it("shows an empty state without a render", () => {
    render(<VideoPreview src={null} aspect="9 / 16" />);
    expect(screen.getByText("No rendered video yet")).toBeInTheDocument();
  });

  it("loads, plays/pauses, shows the clock and reports errors", async () => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play").mockImplementation(function (this: HTMLMediaElement) {
      this.dispatchEvent(new Event("play"));
      return Promise.resolve();
    });
    const pause = vi.spyOn(HTMLMediaElement.prototype, "pause").mockImplementation(function (this: HTMLMediaElement) {
      this.dispatchEvent(new Event("pause"));
    });
    render(<VideoPreview src="http://x/a.mp4" aspect="9 / 16" />);
    expect(screen.getByRole("status")).toHaveTextContent("Loading video");
    const video = screen.getByLabelText("Rendered video") as HTMLVideoElement;
    Object.defineProperty(video, "duration", { value: 4.5, configurable: true });
    Object.defineProperty(video, "paused", { value: true, configurable: true });
    fireEvent.loadedMetadata(video);
    expect(screen.getByTestId("clock")).toHaveTextContent("0:00.0 / 0:04.5");
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Play" }));
    expect(play).toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Pause" })).toBeInTheDocument();
    Object.defineProperty(video, "currentTime", { value: 2.5, writable: true, configurable: true });
    fireEvent.timeUpdate(video);
    expect(screen.getByTestId("clock")).toHaveTextContent("0:02.5 / 0:04.5");
    Object.defineProperty(video, "paused", { value: false, configurable: true });
    await user.click(screen.getByRole("button", { name: "Pause" }));
    expect(pause).toHaveBeenCalled();
    fireEvent.error(video);
    expect(screen.getByRole("alert")).toHaveTextContent("Cannot play this video");
  });

  it("formats clock values", () => {
    expect(formatClock(75.25)).toBe("1:15.3");
    expect(formatClock(NaN)).toBe("0:00.0");
  });
});

describe("track forms", () => {
  it("validates overlay and sound-effect input", () => {
    const ok = { asset_id: "a", x: 0, y: 0, width: 10, height: 10, start_seconds: 0, end_seconds: 1, opacity: 1 };
    expect(overlaySchema.safeParse(ok).success).toBe(true);
    expect(overlaySchema.safeParse({ ...ok, end_seconds: 0 }).success).toBe(false);
    expect(overlaySchema.safeParse({ ...ok, opacity: 2 }).success).toBe(false);
    expect(overlaySchema.safeParse({ ...ok, width: 0 }).success).toBe(false);
    expect(sfxSchema.safeParse({ asset_id: "a", start_seconds: 0, duration_seconds: NaN, volume: 1 }).success).toBe(true);
    expect(sfxSchema.safeParse({ asset_id: "a", start_seconds: -1, duration_seconds: NaN, volume: 1 }).success).toBe(false);
    expect(sfxSchema.safeParse({ asset_id: "a", start_seconds: 0, duration_seconds: NaN, volume: 9 }).success).toBe(false);
  });

  it("lists overlays and effects in the editor and shows the preview of the latest render", async () => {
    mockBackend((c) => {
      if (c.path === "/api/projects/p1")
        return {
          body: {
            ...project, scenes: [],
            assets: [
              { id: "a1", kind: "image", original_name: "logo.png", size_bytes: 1, duration_seconds: null, width: 1, height: 1, created_at: "", missing: false },
              { id: "a2", kind: "audio", original_name: "ding.wav", size_bytes: 1, duration_seconds: 1, width: null, height: null, created_at: "", missing: false },
            ],
            overlays: [{ id: "o1", asset_id: "a1", x: 5, y: 6, width: 100, height: 50, start_seconds: 1, end_seconds: 2, opacity: 0.5 }],
            sound_effects: [{ id: "e1", asset_id: "a2", start_seconds: 1.5, duration_seconds: null, volume: 0.8 }],
          },
        };
      if (c.path.startsWith("/api/tasks?project_id=p1"))
        return { body: [{ id: "tt", task_type: "render", project_id: "p1", status: "COMPLETED", progress: 100, current_step: "", message: "", error: null, output_relative_path: "x", settings_snapshot: {}, created_at: "2026-01-01T00:00:00Z", started_at: null, completed_at: "2026-01-01T00:00:05Z" }] };
    });
    renderApp("/projects/p1");
    const ov = await screen.findByRole("form", { name: "Overlay" });
    expect(within(ov).getByLabelText("X")).toHaveValue(5);
    expect(within(ov).getByLabelText("Opacity")).toHaveValue(0.5);
    const sfx = screen.getByRole("form", { name: "Sound effect" });
    expect(within(sfx).getByLabelText("Volume (0–4)")).toHaveValue(0.8);
    const user = userEvent.setup();
    await user.clear(within(ov).getByLabelText("End (s)"));
    await user.type(within(ov).getByLabelText("End (s)"), "0.5");
    await user.click(within(ov).getByRole("button", { name: "Save overlay" }));
    expect(await within(ov).findByText("End must be after start")).toBeInTheDocument();
    const video = await screen.findByLabelText("Rendered video");
    expect(video).toHaveAttribute("src", expect.stringContaining("/api/tasks/tt/download"));
  });
});
