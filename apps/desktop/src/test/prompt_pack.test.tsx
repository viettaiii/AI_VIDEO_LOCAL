import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { mockBackend, renderApp } from "./helpers";

const series = { id: "s1", channel_id: "ch1", slug: "s", name: "S", tagline: "", description: "", world_setting: "", target_audience: "",
  format: "short", status: "active", archived_at: null, episode_count: 0 };
const scene = { id: "sc1", episode_id: "e1", position: 1, title: "Opening", location_id: null, summary: "", action: "Walks in",
  duration_seconds: 8, storyboard: "wide", shots: [], sound_notes: "", dialogue: [] };
const episode = { id: "e1", channel_id: "ch1", series_id: "s1", number: 1, title: "Pilot", logline: "", premise: "", pillar_id: null,
  main_conflict: "", platform: "tiktok", format: "short", target_duration_seconds: 60, status: "idea", review_status: "", export_status: "",
  project_id: null, archived_at: null, created_at: "", updated_at: "", character_ids: [], location_ids: [], scene_count: 1,
  hook: "", context: "", conflict: "", escalation: "", climax: "", payoff: "", ending: "", next_tease: "", script: "",
  storyboard_notes: "", asset_requirements: "", voice_requirements: "", sound_requirements: "", scenes: [scene], status_events: [] };

const chan = { id: "ch1", name: "ỦA, HAY!", tagline: "" };

describe("prompt pack: episodes page", () => {
  const base = (c: { path: string }) => {
    if (c.path === "/api/channels/ch1") return { body: chan };
    if (c.path === "/api/channels/ch1/episodes") return { body: [] };
    if (c.path === "/api/channels/ch1/series") return { body: [series] };
    return undefined;
  };

  it("creates a prompt and shows it", async () => {
    const calls = mockBackend((c) => (c.path.endsWith("/episode-prompt") ? { body: { prompt: "PROMPT TEXT" } } : base(c)));
    renderApp("/studio/ch1/episodes");
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Topic"), "A cat");
    await user.click(screen.getByRole("button", { name: "Create prompt" }));
    expect(await screen.findByDisplayValue("PROMPT TEXT")).toBeInTheDocument();
    expect(calls.find((c) => c.path.endsWith("/episode-prompt"))?.body).toEqual({ topic: "A cat", target_seconds: 73, shot_count: 8 });
  });

  it("Check shows warnings, and the error message on 422", async () => {
    let fail = false;
    mockBackend((c) => {
      if (c.path.endsWith("/import-preview"))
        return fail ? { status: 422, body: { message: "Not valid JSON" } }
          : { body: { title: "My ep", scene_count: 3, total_seconds: 24, warnings: ["Short on shots"] } };
      return base(c);
    });
    renderApp("/studio/ch1/episodes");
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Paste the AI's JSON answer"), "x");
    await user.click(screen.getByRole("button", { name: "Check" }));
    const preview = await screen.findByTestId("import-preview");
    expect(preview).toHaveTextContent("My ep");
    expect(preview).toHaveTextContent("3 scenes");
    expect(preview).toHaveTextContent("24s");
    expect(preview).toHaveTextContent("Short on shots");
    fail = true;
    await user.click(screen.getByRole("button", { name: "Check" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Not valid JSON");
  });

  it("Import posts the text with series_id and navigates to the episode", async () => {
    const calls = mockBackend((c) => {
      if (c.path.endsWith("/episodes/import")) return { status: 201, body: { episode_id: "e1", warnings: [] } };
      if (c.path === "/api/channels/ch1") return { body: chan };
      if (c.path === "/api/episodes/e1") return { body: episode };
      if (c.path.startsWith("/api/episodes/e1/checklist")) return { body: [] };
      if (c.path.endsWith("/characters") || c.path.endsWith("/locations")) return { body: [] };
      return base(c);
    });
    renderApp("/studio/ch1/episodes");
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Paste the AI's JSON answer"), "abc");
    await waitFor(() => expect(calls.some((c) => c.path === "/api/channels/ch1/series")).toBe(true));
    await user.click(screen.getByRole("button", { name: "Import episode" }));
    await waitFor(() => expect(calls.find((c) => c.path.endsWith("/episodes/import"))?.body).toEqual({ text: "abc", series_id: "s1" }));
    expect(await screen.findByRole("heading", { name: /Pilot/ })).toBeInTheDocument();
  });
});

describe("prompt pack: episode detail", () => {
  const handler = (c: { path: string }) => {
    if (c.path === "/api/channels/ch1") return { body: chan };
    if (c.path === "/api/episodes/e1") return { body: episode };
    if (c.path === "/api/episodes/e1/checklist") return { body: [] };
    if (c.path.endsWith("/characters") || c.path.endsWith("/locations")) return { body: [] };
    if (c.path === "/api/episode-scenes/sc1/prompts") return { body: { image_prompt: "IMG P", motion_prompt: "MOT P" } };
    if (c.path === "/api/episodes/e1/voice-script") return { body: { text: "VOICE TEXT" } };
    return undefined;
  };

  it("fetches and shows a scene image prompt lazily", async () => {
    const calls = mockBackend(handler);
    renderApp("/studio/ch1/episodes/e1");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Image prompt" }));
    expect(await screen.findByDisplayValue("IMG P")).toBeInTheDocument();
    expect(calls.filter((c) => c.path.endsWith("/prompts"))).toHaveLength(1);
    await user.click(screen.getByRole("button", { name: "Motion prompt" }));
    expect(await screen.findByDisplayValue("MOT P")).toBeInTheDocument();
    expect(calls.filter((c) => c.path.endsWith("/prompts"))).toHaveLength(1);
  });

  it("shows the voice script", async () => {
    mockBackend(handler);
    renderApp("/studio/ch1/episodes/e1");
    await userEvent.click(await screen.findByRole("button", { name: "Voice script" }));
    expect(await screen.findByDisplayValue("VOICE TEXT")).toBeInTheDocument();
  });
});
